"""CLI du pipeline.

  python -m pilotage.cli run   --profile csee|michelin [--mode mock|live] [--no-inject] [--run-id ID]
  python -m pilotage.cli bench --profile csee --n 5      (P6 : 0 chiffre faux sur N runs ?)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime
from pathlib import Path

from .agents import judge as judge_mod
from .events import EventBus
from .graph import Ctx, build_graph
from .llm import LLMClient
from .metrics import ground_truth, kpi_diff, mapping_accuracy
from .render import dump_json

CSEE = Path(__file__).resolve().parents[2]
DATE_STATUT = date(2026, 12, 11)
AGENTS = ["planner", "ingestion", "mapper", "validator", "consolidation", "kpi", "reporter", "judge",
          "restitution"]


def run_pipeline(profile: str = "csee", mode: str = "", inject: bool = True, run_id: str | None = None,
                 runs_dir: Path | None = None, copy_to_viz: bool = True, date_statut: date = DATE_STATUT) -> dict:
    """Exécute un run complet et renvoie son résumé (aussi écrit dans run_summary.json)."""
    run_id = run_id or f"{datetime.now():%Y%m%d-%H%M%S}-{profile}"
    run_dir = (runs_dir or CSEE / "runs") / run_id
    bus = EventBus(run_dir, run_id, copy_to_viz=copy_to_viz)
    llm = LLMClient(mode)
    ctx = Ctx(profile=profile, raw_dir=CSEE / "data" / "raw" / profile, run_dir=run_dir, run_id=run_id,
              date_statut=date_statut, bus=bus, llm=llm, inject=inject)
    t0 = time.perf_counter()
    bus.emit("run_start", profile=profile, mode=llm.mode, model=llm.model, date_statut=date_statut.isoformat(),
             inject=inject)
    state = build_graph(ctx).invoke({}, {"recursion_limit": 50})
    duration = round(time.perf_counter() - t0, 2)

    gt = ground_truth(profile)
    mappings = {r["file"]: r["mapping"] for r in state["results"]}
    # contrôle final indépendant de la boucle : la synthèse restituée ne doit contenir aucun chiffre faux
    final = judge_mod.check(state["reports"], state["kpis"], [t["tache"] for t in state["tasks"]])
    summary = {
        "run_id": run_id, "profil": profile, "mode": llm.mode, "modele": llm.model,
        "duree_s": duration, "fichiers": len(state["results"]), "taches": len(state["tasks"]),
        "lignes_aberrantes": [a["id_tache"] for a in state["anomalies"]],
        "colonnes_a_valider": sum(c["a_valider"] for m in mappings.values() for c in m),
        "mapping_vs_verite": mapping_accuracy(mappings, gt["mapping"]) if gt else None,
        "kpi_ecarts_vs_verite": len(kpi_diff(state["kpis"], gt["kpis"])) if gt else None,
        "juge": {"essais": len(state["judge_log"]), "rejets": sum(not j["ok"] for j in state["judge_log"]),
                 "taux_rejet": round(sum(not j["ok"] for j in state["judge_log"]) / len(state["judge_log"]), 2),
                 "erreurs_rattrapees": sum(j["errors"] for j in state["judge_log"]),
                 "repli_gabarit": bool(state.get("fallback")), "chiffres_verifies": final["checked"],
                 "chiffres_faux_final": len(final["errors"])},
        "kpi": state["kpis"]["global"], "lots_a_risque": state["kpis"]["lots_a_risque"],
        "appels_llm": len(llm.calls),
        "sorties": state["outputs"],
    }
    bus.emit("run_end", duration_s=duration, summary={k: summary[k] for k in
                                                       ("fichiers", "taches", "juge", "kpi", "lots_a_risque")})
    agents_seen = {e.get("agent") for e in bus.events if e["type"] == "agent_start"}
    summary["evenements"] = len(bus.events)
    summary["agents_avec_evenements"] = sorted(a for a in agents_seen if a)
    summary["agents_sans_evenement"] = [a for a in AGENTS if a not in agents_seen]
    bus.close()
    dump_json(run_dir / "run_summary.json", summary)
    return summary


def print_summary(s: dict) -> None:
    g, j = s["kpi"], s["juge"]
    mp = s["mapping_vs_verite"]
    lines = [
        f"=== Run {s['run_id']} ({s['profil']}, mode {s['mode']}) — {s['duree_s']} s ===",
        f"Fichiers : {s['fichiers']} | tâches consolidées : {s['taches']} | "
        f"lignes aberrantes : {', '.join(s['lignes_aberrantes']) or 'aucune'}",
        f"Mapping : {mp['ok']}/{mp['total']} colonnes = {mp['pct']} % vs vérité terrain | "
        f"{s['colonnes_a_valider']} colonne(s) à valider" if mp else "Mapping : pas de vérité terrain",
        f"KPI : avancement {g['avancement_pondere_pct']} % | SPI {g['spi']} | retards {g['nb_taches_en_retard']} | "
        f"écart charge {g['ecart_charge_h']} h | lots à risque : {', '.join(s['lots_a_risque']) or 'aucun'}",
        f"KPI vs vérité terrain : {s['kpi_ecarts_vs_verite']} écart(s)",
        f"Juge : {j['essais']} essai(s), {j['rejets']} rejet(s) (taux {j['taux_rejet']}), "
        f"{j['erreurs_rattrapees']} erreur(s) rattrapée(s), {j['chiffres_verifies']} chiffres vérifiés, "
        f"{j['chiffres_faux_final']} faux dans la synthèse finale"
        + (" [repli gabarit]" if j["repli_gabarit"] else ""),
        f"Événements : {s['evenements']} | agents : {', '.join(s['agents_avec_evenements'])}",
        f"Sorties : runs/{s['run_id']}/ ({', '.join(s['sorties'].values())}) + viz/latest_events.js",
    ]
    print("\n".join(lines))


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(prog="pilotage")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("run", "bench"):
        p = sub.add_parser(name)
        p.add_argument("--profile", default="csee", choices=["csee", "michelin"])
        p.add_argument("--mode", default="", choices=["", "mock", "live"])
        p.add_argument("--no-inject", action="store_true", help="pas d'erreur injectée (mock)")
        p.add_argument("--date", default=DATE_STATUT.isoformat(), help="date de statut AAAA-MM-JJ")
        if name == "run":
            p.add_argument("--run-id")
            p.add_argument("--json", action="store_true", help="affiche le résumé en JSON")
        else:
            p.add_argument("--n", type=int, default=5)
    a = ap.parse_args(argv)
    d = date.fromisoformat(a.date)
    if a.cmd == "run":
        s = run_pipeline(a.profile, a.mode, not a.no_inject, a.run_id, date_statut=d)
        print(json.dumps(s, ensure_ascii=False, indent=2, default=str) if a.json else "")
        print_summary(s)
        return 0 if s["juge"]["chiffres_faux_final"] == 0 else 1
    rows = []
    for i in range(a.n):
        s = run_pipeline(a.profile, a.mode, not a.no_inject, f"bench-{datetime.now():%H%M%S}-{i + 1}",
                         copy_to_viz=False, date_statut=d)
        rows.append({k: s[k] for k in ("run_id", "duree_s")} | s["juge"])
        print(f"run {i + 1}/{a.n} : {s['duree_s']} s, rejets {s['juge']['rejets']}, "
              f"faux final {s['juge']['chiffres_faux_final']}")
    tot_rej = sum(r["rejets"] for r in rows)
    tot_ess = sum(r["essais"] for r in rows)
    res = {"n": a.n, "chiffres_faux_final_total": sum(r["chiffres_faux_final"] for r in rows),
           "taux_rejet_juge": round(tot_rej / tot_ess, 2), "duree_max_s": max(r["duree_s"] for r in rows),
           "runs": rows}
    dump_json(CSEE / "runs" / f"bench-{a.profile}.json", res)
    print(f"Bilan : {res['chiffres_faux_final_total']} chiffre(s) faux sur {a.n} runs, "
          f"taux de rejet du juge {res['taux_rejet_juge']}, durée max {res['duree_max_s']} s")
    return 0 if res["chiffres_faux_final_total"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
