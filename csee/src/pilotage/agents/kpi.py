"""Worker KPI : calcul 100 % déterministe, sans LLM (P4).

Définitions (date de statut D) :
- fraction planifiée d'une tâche = clamp((D - début prévu) / (fin prévue - début prévu), 0, 1) ;
- valeur planifiée PV = charge prévue x fraction planifiée ;
- valeur acquise EV = charge prévue x avancement / 100 ;
- avancement pondéré = somme EV / somme charge prévue (en %) ;
- SPI = somme EV / somme PV ; lot « à risque » si SPI < 0,9 ;
- tâche en retard = non terminée et fin prévue < D ;
- écart de charge = charge consommée - EV (positif = surconsommation).
Les sommes utilisent math.fsum (résultat exact, indépendant de l'ordre).
"""
from __future__ import annotations

import math
from datetime import date

import pandas as pd

SEUIL_SPI = 0.9


def _frame(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    for c in ("date_debut_prevue", "date_fin_prevue", "date_fin_reelle"):
        df[c] = pd.to_datetime(df[c], errors="coerce").dt.date
    for c in ("avancement_pct", "charge_prevue_h", "charge_consommee_h"):
        df[c] = df[c].astype(float)
    return df.sort_values("id_tache").reset_index(drop=True)


def _planned_fraction(debut: date, fin: date, d: date) -> float:
    total = (fin - debut).days
    done = (d - debut).days
    return max(0.0, min(1.0, done / total))


def _aggregate(df: pd.DataFrame) -> dict:
    prevue = math.fsum(df["charge_prevue_h"])
    conso = math.fsum(df["charge_consommee_h"])
    ev = math.fsum(df["ev"])
    pv = math.fsum(df["pv"])
    return {
        "nb_taches": int(len(df)),
        "avancement_pondere_pct": round(100 * ev / prevue, 1) if prevue else 0.0,
        "spi": round(ev / pv, 2) if pv else None,
        "ev_h": round(ev, 1),
        "pv_h": round(pv, 1),
        "charge_prevue_h": round(prevue, 1),
        "charge_consommee_h": round(conso, 1),
        "ecart_charge_h": round(conso - ev, 1),
        "nb_taches_en_retard": int(df["en_retard"].sum()),
    }


def compute_kpis(rows: list[dict], date_statut: date, lots: list[tuple[str, str]]) -> dict:
    """Calcule tous les KPI à partir des tâches consolidées.

    rows : tâches au schéma commun ; lots : [(code, libellé)] dans l'ordre d'affichage.
    """
    df = _frame(rows)
    df["ev"] = [c * a / 100 for c, a in zip(df["charge_prevue_h"], df["avancement_pct"])]
    df["pv"] = [c * _planned_fraction(s, e, date_statut)
                for c, s, e in zip(df["charge_prevue_h"], df["date_debut_prevue"], df["date_fin_prevue"])]
    df["en_retard"] = (df["statut"] != "termine") & (df["date_fin_prevue"] < date_statut)

    out = {"date_statut": date_statut.isoformat(), "seuil_spi_risque": SEUIL_SPI,
           "global": _aggregate(df), "lots": {}}
    for code, label in lots:
        sub = df[df["id_lot"] == code]
        if sub.empty:
            continue
        d = _aggregate(sub)
        d["lot"] = label
        d["a_risque"] = d["spi"] is not None and d["spi"] < SEUIL_SPI
        out["lots"][code] = d
    out["lots_a_risque"] = [c for c, d in out["lots"].items() if d["a_risque"]]
    late = df[df["en_retard"]]
    out["taches_en_retard"] = [{
        "id_tache": r.id_tache, "id_lot": r.id_lot, "tache": r.tache, "responsable": r.responsable,
        "date_fin_prevue": r.date_fin_prevue.isoformat(), "retard_j": (date_statut - r.date_fin_prevue).days,
        "avancement_pct": float(r.avancement_pct),
    } for r in late.itertuples()]
    # détails pour le reporter (hors vérité terrain)
    out["details"] = {
        "taches_bloquees": [{"id_tache": r.id_tache, "id_lot": r.id_lot, "tache": r.tache,
                             "commentaire": r.commentaire} for r in df[df["statut"] == "bloque"].itertuples()],
        "par_statut": {k: int(v) for k, v in df["statut"].value_counts().sort_index().items()},
        "alertes_retard_5j": [t["id_tache"] for t in out["taches_en_retard"] if t["retard_j"] > 5],
    }
    return out
