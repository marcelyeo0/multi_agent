"""Reporter : synthèses par niveau de management (direction / chef de projet / chef de lot) (P6).

Le LLM rédige ; il reçoit les KPI déjà calculés et n'a pas le droit d'en produire
d'autres. En mode mock, le texte est construit par gabarit et, si demandé, une
erreur est injectée au premier essai pour démontrer la boucle avec le juge.
"""
from __future__ import annotations

import json
import re

from ..llm import LLMClient

SECTIONS = ("direction", "projet", "lots")


def fr(x, d: int = 1) -> str:
    """Nombre au format français (virgule décimale, pas de séparateur de milliers)."""
    if x is None:
        return "n/a"
    if isinstance(x, int) or (isinstance(x, float) and d == 0):
        return str(int(round(x)))
    return f"{x:.{d}f}".replace(".", ",")


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'s' if n > 1 else ''}"


# ---------------------------------------------------------------------------
# Gabarits déterministes (mode mock, et repli si le LLM échoue 3 fois)
# ---------------------------------------------------------------------------
def template_direction(k: dict, projet: str) -> str:
    g = k["global"]
    risque = [k["lots"][c] for c in k["lots_a_risque"]]
    late = k["taches_en_retard"]
    lines = [
        f"### Vue direction — {projet}",
        f"*Situation au {k['date_statut']}*",
        "",
        "| Avancement pondéré | SPI global | Tâches en retard |",
        "|:-:|:-:|:-:|",
        f"| **{fr(g['avancement_pondere_pct'])} %** | **{fr(g['spi'], 2)}** | **{g['nb_taches_en_retard']}** |",
        "",
        f"- Le projet est avancé à {fr(g['avancement_pondere_pct'])} % (pondéré par la charge), "
        f"avec un SPI de {fr(g['spi'], 2)} : {'léger retard' if g['spi'] < 1 else 'dans les temps'} global.",
    ]
    if risque:
        lr = ", ".join(f"{l['lot']} (SPI {fr(l['spi'], 2)})" for l in risque)
        lines.append(f"- Point d'attention : {_plural(len(risque), 'lot')} sous le seuil de SPI "
                     f"{fr(k['seuil_spi_risque'], 1)} : {lr}.")
    else:
        lines.append(f"- Aucun lot sous le seuil de SPI {fr(k['seuil_spi_risque'], 1)}.")
    ecart = g["ecart_charge_h"]
    lines.append(f"- Charge : {fr(g['charge_consommee_h'])} h consommées pour {fr(g['ev_h'])} h acquises, "
                 f"soit un écart de {'+' if ecart >= 0 else ''}{fr(ecart)} h ; "
                 f"{_plural(len(late), 'tâche')} en retard à arbitrer.")
    return "\n".join(lines)


def template_projet(k: dict) -> str:
    rows = ["### Vue chef de projet — tableau par lot", "",
            "| Lot | Tâches | Avancement pondéré | SPI | En retard | Charge prévue (h) | Consommée (h) | Écart (h) | Risque |",
            "|---|--:|--:|--:|--:|--:|--:|--:|:-:|"]
    for code, l in k["lots"].items():
        rows.append(f"| {l['lot']} ({code}) | {l['nb_taches']} | {fr(l['avancement_pondere_pct'])} % | "
                    f"{fr(l['spi'], 2)} | {l['nb_taches_en_retard']} | {fr(l['charge_prevue_h'])} | "
                    f"{fr(l['charge_consommee_h'])} | {fr(l['ecart_charge_h'])} | "
                    f"{'⚠ à risque' if l['a_risque'] else 'ok'} |")
    g = k["global"]
    rows.append(f"| **Total** | **{g['nb_taches']}** | **{fr(g['avancement_pondere_pct'])} %** | "
                f"**{fr(g['spi'], 2)}** | **{g['nb_taches_en_retard']}** | **{fr(g['charge_prevue_h'])}** | "
                f"**{fr(g['charge_consommee_h'])}** | **{fr(g['ecart_charge_h'])}** | |")
    return "\n".join(rows)


def template_lots(k: dict) -> str:
    out = ["### Vue chefs de lot — détail et actions"]
    late_by_lot: dict[str, list] = {}
    for t in k["taches_en_retard"]:
        late_by_lot.setdefault(t["id_lot"], []).append(t)
    blocked = {}
    for t in k.get("details", {}).get("taches_bloquees", []):
        blocked.setdefault(t["id_lot"], []).append(t)
    for code, l in k["lots"].items():
        out += ["", f"#### {l['lot']} ({code})",
                f"Avancement {fr(l['avancement_pondere_pct'])} % · SPI {fr(l['spi'], 2)} · "
                f"{_plural(l['nb_taches_en_retard'], 'tâche')} en retard · écart de charge {fr(l['ecart_charge_h'])} h."]
        actions = []
        for t in late_by_lot.get(code, []):
            out.append(f"- En retard : {t['id_tache']} « {t['tache']} » — {t['retard_j']} j après la fin prévue, "
                       f"avancement {fr(t['avancement_pct'], 0)} %, responsable {t['responsable']}.")
            actions.append(f"Replanifier {t['id_tache']} avec {t['responsable']} et confirmer une nouvelle date.")
        for t in blocked.get(code, []):
            out.append(f"- Bloquée : {t['id_tache']} « {t['tache']} ».")
            actions.append(f"Lever le blocage de {t['id_tache']} (escalade au chef de projet).")
        if l["a_risque"]:
            actions.append("Revue de lot cette semaine : renfort ou re-séquencement des tâches en cours.")
        if l["ev_h"] and l["ecart_charge_h"] > 0.1 * l["ev_h"]:
            actions.append(f"Analyser la surconsommation de charge ({fr(l['ecart_charge_h'])} h).")
        if not actions:
            actions.append("Rien à signaler : poursuivre le plan.")
        out.append("**Actions :** " + " ".join(f"({chr(97 + i)}) {a}" for i, a in enumerate(actions)))
    return "\n".join(out)


def templates(k: dict, projet: str) -> dict:
    return {"direction": template_direction(k, projet), "projet": template_projet(k), "lots": template_lots(k)}


def inject_error(reports: dict, k: dict) -> tuple[dict, dict]:
    """Fausse volontairement l'avancement global dans la vue direction (démo du juge)."""
    good = k["global"]["avancement_pondere_pct"]
    taken = [l["avancement_pondere_pct"] for l in k["lots"].values()] + \
            [t["avancement_pct"] for t in k["taches_en_retard"]]
    delta = 6.0
    while any(abs(good + delta - v) <= 0.5 for v in taken):
        delta += 1.0
    wrong = round(good + delta, 1)
    txt = reports["direction"].replace(f"{fr(good)} %", f"{fr(wrong)} %", 1)
    return {**reports, "direction": txt}, {"section": "direction", "juste": good, "injecte": wrong}


# ---------------------------------------------------------------------------
# Appel LLM
# ---------------------------------------------------------------------------
SYSTEM = ("Tu es l'agent Reporter d'un pipeline de pilotage de lots projets. Tu rédiges en français "
          "trois synthèses en Markdown à partir des KPI fournis, déjà calculés. Règles : n'invente aucun "
          "nombre, ne fais aucun calcul, recopie les valeurs telles quelles (virgule décimale). "
          "Structure obligatoire, avec exactement ces titres :\n"
          "## DIRECTION\n(un tableau de 3 KPI : avancement pondéré, SPI global, tâches en retard ; puis 3 phrases)\n"
          "## PROJET\n(un tableau par lot : tâches, avancement pondéré, SPI, en retard, charges, écart, risque)\n"
          "## LOTS\n(pour chaque lot : détail des tâches en retard ou bloquées et actions concrètes)")


def _kpi_for_prompt(k: dict) -> dict:
    return {k2: v for k2, v in k.items() if k2 != "details"} | {"taches_bloquees": k["details"]["taches_bloquees"]}


def _split(text: str) -> dict:
    parts = re.split(r"(?im)^##\s*(DIRECTION|PROJET|LOTS)\s*$", text)
    out = {}
    for i in range(1, len(parts) - 1, 2):
        out[parts[i].lower()] = parts[i + 1].strip()
    return out


def write_reports(k: dict, projet: str, llm: LLMClient, attempt: int = 0, feedback: list | None = None,
                  inject: bool = True) -> tuple[dict, dict]:
    """Rédige les 3 synthèses. Renvoie (rapports, méta : prompt, erreur injectée…)."""
    user = "KPI (JSON) :\n" + json.dumps(_kpi_for_prompt(k), ensure_ascii=False, indent=1)
    if feedback:
        user += ("\n\nLe juge a rejeté ta version précédente. Corrige ces chiffres faux, recopie les valeurs "
                 "exactes du JSON :\n" + "\n".join(f"- {e['message']}" for e in feedback))
    meta = {"attempt": attempt, "prompt_excerpt": (SYSTEM[:300] + " … " + user[:300])}

    def mock_text() -> str:
        t = templates(k, projet)
        return "\n\n".join(f"## {s.upper()}\n{t[s]}" for s in SECTIONS)

    text = llm.chat_text(SYSTEM, user, mock=mock_text, agent="reporter")
    reports = _split(text)
    if llm.mode != "live" and inject and attempt == 0:
        reports, meta["erreur_injectee"] = inject_error(reports, k)
    return reports, meta
