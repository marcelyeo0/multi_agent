"""Orchestration LangGraph (P5).

planner -> worker x N (un par fichier, en parallèle via Send : ingestion + mapping + validation)
        -> consolidation -> kpi -> reporter -> judge -(rejet, 2 relances max)-> reporter
                                                     -(ok)-> restitution
Chaque étape émet ses événements dans le bus (events.py).
"""
from __future__ import annotations

import csv
import operator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from .agents import judge as judge_mod
from .agents.ingestion import read_table
from .agents.kpi import compute_kpis
from .agents.mapper import SYSTEM as MAPPER_SYSTEM, build_prompt, map_columns
from .agents.planner import plan
from .agents.reporter import fr, templates, write_reports
from .agents.validator import validate
from .events import EventBus
from .llm import LLMClient
from .profiles import PROFILES
from .render import dump_json, write_outputs
from .schema import FIELDS

MAX_RELANCES = 2


@dataclass
class Ctx:
    """Contexte d'exécution partagé par les nœuds (non sérialisé dans l'état)."""
    profile: str
    raw_dir: Path
    run_dir: Path
    run_id: str
    date_statut: date
    bus: EventBus
    llm: LLMClient
    inject: bool = True

    @property
    def projet(self) -> str:
        return PROFILES[self.profile]["projet"]

    @property
    def lots(self) -> list[tuple[str, str]]:
        return [(l["code"], l["label"]) for l in PROFILES[self.profile]["lots"]]


class State(TypedDict, total=False):
    files: list[dict]
    results: Annotated[list, operator.add]
    tasks: list[dict]
    anomalies: list[dict]
    kpis: dict
    reports: dict
    attempt: int
    feedback: list
    judge_log: Annotated[list, operator.add]
    verdict: dict
    fallback: bool
    outputs: dict


class WorkerIn(TypedDict):
    file: dict


def build_graph(ctx: Ctx):
    """Construit et compile le graphe ; les nœuds capturent le contexte."""
    bus, llm = ctx.bus, ctx.llm

    # -- planner ---------------------------------------------------------
    def planner(state: State) -> dict:
        with bus.agent("planner", "planner") as info:
            p = plan(ctx.raw_dir, ctx.profile)
            info["output"] = {"fichiers": [f["file"] for f in p["files"]], "ignores": p["ignored"],
                              "etapes": p["etapes"]}
        for f in p["files"]:
            bus.message("planner", f"ingestion:{f['id_lot']}", f"{f['file']} → lot {f['lot']}", f)
        return {"files": p["files"], "attempt": 0}

    def fan_out(state: State):
        return [Send("worker", {"file": f}) for f in state["files"]]

    # -- worker : ingestion + mapping + validation pour UN fichier ---------
    def worker(inp: WorkerIn) -> dict:
        f = inp["file"]
        code = f["id_lot"]
        node = f"ingestion:{code}"
        with bus.agent(node, "ingestion", file=f["file"]) as info:
            table = read_table(Path(f["path"]))
            info["output"] = table.summary()
        bus.emit("file_ingested", file=f["file"], id_lot=code, lot=f["lot"], sheet=table.sheet,
                 header_row=table.header_row, rows=len(table.rows))
        bus.message(node, "mapper", f"{f['file']} : onglet « {table.sheet} », en-tête l.{table.header_row}, "
                                    f"{len(table.columns)} colonnes, {len(table.rows)} lignes", table.samples())

        with bus.agent("mapper", "mapper", file=f["file"], id_lot=code) as info:
            cols = map_columns(table, llm)
            n_val = sum(c.a_valider for c in cols)
            n_map = sum(c.target is not None for c in cols)
            info["output"] = {"mapping": [vars(c) for c in cols]}
            info["prompt_excerpt"] = MAPPER_SYSTEM[:260] + " … " + build_prompt(table)[:260]
        bus.message("mapper", "validator", f"{code} : {n_map} colonnes mappées, {n_val} à valider",
                    [vars(c) for c in cols])

        with bus.agent("validator", "validator", file=f["file"], id_lot=code) as info:
            res = validate(table, cols, code, f["lot"])
            info["output"] = {"taches_valides": len(res.tasks), "anomalies": res.anomalies,
                              "avertissements": res.warnings, "conversions": res.conversions}
        bus.message("validator", "consolidation",
                    f"{code} : {len(res.tasks)} tâches valides, {len(res.anomalies)} ligne(s) aberrante(s)",
                    [t.row() for t in res.tasks])
        return {"results": [{"file": f["file"], "id_lot": code, "table": table.summary(),
                             "mapping": [vars(c) for c in cols], "tasks": [t.row() for t in res.tasks],
                             "anomalies": res.anomalies, "warnings": res.warnings}]}

    # -- consolidation -----------------------------------------------------
    def consolidation(state: State) -> dict:
        with bus.agent("consolidation", "consolidation") as info:
            tasks = sorted((t for r in state["results"] for t in r["tasks"]), key=lambda t: t["id_tache"])
            anomalies = [a for r in state["results"] for a in r["anomalies"]]
            ids = [t["id_tache"] for t in tasks]
            dup = sorted({i for i in ids if ids.count(i) > 1})
            with (ctx.run_dir / "consolidated.csv").open("w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
                w.writeheader()
                w.writerows(tasks)
            dump_json(ctx.run_dir / "mapping.json", {r["file"]: r["mapping"] for r in state["results"]})
            dump_json(ctx.run_dir / "anomalies.json", anomalies)
            info["output"] = {"taches": len(tasks), "anomalies": len(anomalies), "doublons": dup,
                              "fichiers": len(state["results"])}
        bus.message("consolidation", "kpi", f"{len(tasks)} tâches consolidées ({len(anomalies)} écartée(s))",
                    tasks)
        return {"tasks": tasks, "anomalies": anomalies}

    # -- KPI (déterministe) ------------------------------------------------
    def kpi(state: State) -> dict:
        with bus.agent("kpi", "kpi") as info:
            k = compute_kpis(state["tasks"], ctx.date_statut, ctx.lots)
            k["projet"], k["profil"] = ctx.projet, ctx.profile
            dump_json(ctx.run_dir / "kpis.json", k)
            g = k["global"]
            info["output"] = {"global": g, "lots_a_risque": k["lots_a_risque"],
                              "taches_en_retard": [t["id_tache"] for t in k["taches_en_retard"]]}
        risk = ", ".join(k["lots_a_risque"]) or "aucun"
        bus.message("kpi", "reporter", f"Avancement {fr(g['avancement_pondere_pct'])} %, SPI {fr(g['spi'], 2)}, "
                                       f"lot(s) à risque : {risk}", k)
        return {"kpis": k}

    # -- reporter ----------------------------------------------------------
    def reporter(state: State) -> dict:
        attempt = state.get("attempt", 0)
        with bus.agent("reporter", "reporter", attempt=attempt) as info:
            reports, meta = write_reports(state["kpis"], ctx.projet, llm, attempt, state.get("feedback"),
                                          inject=ctx.inject)
            info["output"] = {"sections": list(reports), "caracteres": sum(map(len, reports.values())),
                              "direction": reports.get("direction", "")[:600]}
            info["prompt_excerpt"] = meta["prompt_excerpt"]
            if "erreur_injectee" in meta:
                info["erreur_injectee"] = meta["erreur_injectee"]
        bus.message("reporter", "judge", f"3 synthèses rédigées (essai {attempt + 1})", reports)
        return {"reports": reports}

    # -- juge --------------------------------------------------------------
    def judge(state: State) -> dict:
        attempt = state.get("attempt", 0)
        labels = [t["tache"] for t in state["tasks"]]
        with bus.agent("judge", "judge", attempt=attempt) as info:
            v = judge_mod.check(state["reports"], state["kpis"], labels)
            info["output"] = {"ok": v["ok"], "chiffres_verifies": v["checked"], "erreurs": v["errors"]}
            info["status"] = "ok" if v["ok"] else "rejected"
        log = [{"attempt": attempt, "ok": v["ok"], "checked": v["checked"], "errors": len(v["errors"])}]
        if v["ok"]:
            bus.emit("judge_accept", attempt=attempt, checked=v["checked"])
            bus.message("judge", "restitution", f"{v['checked']} chiffres vérifiés, 0 erreur — validé", None)
            return {"verdict": v, "judge_log": log}
        bus.emit("judge_reject", attempt=attempt, checked=v["checked"], errors=v["errors"])
        if attempt >= MAX_RELANCES:
            # repli : gabarit déterministe (aucun chiffre ne vient du LLM)
            reports = templates(state["kpis"], ctx.projet)
            v2 = judge_mod.check(reports, state["kpis"], labels)
            bus.message("judge", "restitution", "2 relances épuisées : repli sur le gabarit déterministe", None)
            return {"verdict": v2, "judge_log": log, "reports": reports, "fallback": True}
        first = v["errors"][0]
        resume = f"{len(v['errors'])} chiffre(s) faux : « {first['valeur']} » — relance {attempt + 1}/{MAX_RELANCES}"
        bus.message("judge", "reporter", resume, v["errors"])
        return {"verdict": v, "judge_log": log, "feedback": v["errors"], "attempt": attempt + 1}

    def route(state: State) -> str:
        return "restitution" if state["verdict"]["ok"] or state.get("fallback") else "reporter"

    # -- restitution -------------------------------------------------------
    def restitution(state: State) -> dict:
        with bus.agent("restitution", "restitution") as info:
            rejects = sum(not j["ok"] for j in state["judge_log"])
            meta = {"run_id": ctx.run_id, "profile": ctx.profile, "mode": llm.mode, "projet": ctx.projet,
                    "date_statut": ctx.date_statut.isoformat(), "judge_rejects": rejects,
                    "checked": state["verdict"]["checked"]}
            paths = write_outputs(ctx.run_dir, state["reports"], meta)
            info["output"] = {"fichiers": list(paths.values()) + ["consolidated.csv", "kpis.json"]}
        return {"outputs": paths}

    g = StateGraph(State)
    for name, fn in [("planner", planner), ("worker", worker), ("consolidation", consolidation),
                     ("kpi", kpi), ("reporter", reporter), ("judge", judge), ("restitution", restitution)]:
        g.add_node(name, fn)
    g.add_edge(START, "planner")
    g.add_conditional_edges("planner", fan_out, ["worker"])
    g.add_edge("worker", "consolidation")
    g.add_edge("consolidation", "kpi")
    g.add_edge("kpi", "reporter")
    g.add_edge("reporter", "judge")
    g.add_conditional_edges("judge", route, {"reporter": "reporter", "restitution": "restitution"})
    g.add_edge("restitution", END)
    return g.compile()
