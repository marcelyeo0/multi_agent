"""Juge : vérifie chaque chiffre des synthèses contre les KPI calculés (P6).

Déterministe : extrait tous les nombres du texte (hors identifiants, dates et
libellés), devine leur nature d'après le contexte (%, h, j, SPI) et cherche une
valeur calculée correspondante. Tolérance : 0,5 point pour les % et les heures,
0,005 pour le SPI, exact pour les comptes et les jours. Un seul nombre sans
correspondance = rejet, avec la liste des erreurs renvoyée au reporter.
"""
from __future__ import annotations

import re

TOL = {"pct": 0.5, "h": 0.5, "spi": 0.005, "jours": 0.0, "compte": 0.0}
NUM = re.compile(r"(?<![\w.,])[+-]?\d+(?:[.,]\d+)?(?![\d])")


def build_facts(k: dict) -> dict[str, set[float]]:
    """Ensemble des valeurs autorisées, par nature."""
    f = {kind: set() for kind in TOL}
    blocs = [k["global"], *k["lots"].values()]
    for b in blocs:
        f["pct"].add(b["avancement_pondere_pct"])
        if b["spi"] is not None:
            f["spi"].add(b["spi"])
        for key in ("charge_prevue_h", "charge_consommee_h", "ev_h", "pv_h"):
            f["h"].add(b[key])
        f["h"].add(abs(b["ecart_charge_h"]))
        f["compte"].update({b["nb_taches"], b["nb_taches_en_retard"]})
    f["spi"].add(k["seuil_spi_risque"])
    for t in k["taches_en_retard"]:
        f["pct"].add(t["avancement_pct"])
        f["jours"].add(t["retard_j"])
    f["jours"].add(5)  # seuil d'alerte retard
    det = k.get("details", {})
    f["compte"].update({len(k["lots"]), len(k["lots_a_risque"]), len(k["taches_en_retard"]),
                        len(det.get("taches_bloquees", [])), *det.get("par_statut", {}).values()})
    return f


def _clean(text: str, labels: list[str]) -> str:
    """Retire ce qui contient des chiffres sans être un KPI : libellés, identifiants, dates."""
    for lab in sorted({l for l in labels if l and re.search(r"\d", l)}, key=len, reverse=True):
        text = text.replace(lab, " ")
    text = re.sub(r"\b[A-Z]{3}-\d{3}\b", " ", text)
    text = re.sub(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{4}\b", " ", text)
    text = re.sub(r"(?m)^\s*\d+\.\s", "- ", text)  # numéros de liste Markdown
    text = re.sub(r"#+\s", "", text)
    return text


def _kind(text: str, start: int, end: int) -> str | None:
    after = text[end:end + 8]
    before = text[max(0, start - 20):start]
    if re.match(r"\s*%", after):
        return "pct"
    if re.match(r"\s*h\b", after):
        return "h"
    if re.match(r"\s*(j\b|jours?\b)", after):
        return "jours"
    if re.search(r"SPI(\s+global)?\s*(de|:|=)?\s*\**$", before):
        return "spi"
    return None


def check(reports: dict, k: dict, labels: list[str] | None = None) -> dict:
    """Vérifie les synthèses ; renvoie ok, erreurs, nombre de chiffres contrôlés."""
    facts = build_facts(k)
    errors, checked = [], 0
    labels = (labels or []) + [k.get("projet", "")] + [l["lot"] for l in k["lots"].values()] + \
        [t["tache"] for t in k["taches_en_retard"]] + \
        [t["tache"] for t in k.get("details", {}).get("taches_bloquees", [])]
    for section in ("direction", "projet", "lots"):
        if not reports.get(section):
            errors.append({"section": section, "valeur": None,
                           "message": f"synthèse « {section} » absente"})
            continue
        text = _clean(reports[section], labels)
        for m in NUM.finditer(text):
            raw = m.group(0)
            val = abs(float(raw.replace(",", ".")))
            kind = _kind(text, m.start(), m.end())
            kinds = [kind] if kind else list(TOL)
            checked += 1
            if any(abs(val - v) <= TOL[kd] + 1e-9 for kd in kinds for v in facts[kd]):
                continue
            pool = [(abs(val - v), v) for kd in kinds for v in facts[kd]]
            nearest = min(pool)[1] if pool else None
            ctx = text[max(0, m.start() - 40):m.end() + 10].replace("\n", " ").strip()
            errors.append({
                "section": section, "valeur": raw, "nature": kind or "?", "plus_proche": nearest,
                "contexte": ctx,
                "message": f"« {raw}{' %' if kind == 'pct' else ''} » ({kind or 'nombre'}) dans la synthèse "
                           f"{section} ne correspond à aucun KPI calculé"
                           + (f" ; valeur la plus proche : {nearest}" if nearest is not None else "")
                           + f" — contexte : « {ctx} »",
            })
    return {"ok": not errors, "errors": errors, "checked": checked}
