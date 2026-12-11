"""P4 : les KPI calculés sont égaux à kpis.json (vérité terrain)."""
from datetime import date

import pytest

from pilotage.agents.kpi import compute_kpis
from pilotage.metrics import ground_truth, kpi_diff
from pilotage.profiles import PROFILES

from test_mapper import run_profile


def lots(profile):
    return [(l["code"], l["label"]) for l in PROFILES[profile]["lots"]]


def as_rows(gt_rows):
    """Lignes CSV -> types du schéma (nombres, None)."""
    out = []
    for r in gt_rows:
        r = dict(r)
        for k in ("avancement_pct", "charge_prevue_h", "charge_consommee_h"):
            r[k] = float(r[k])
        r["date_fin_reelle"] = r["date_fin_reelle"] or None
        r["commentaire"] = r["commentaire"] or None
        out.append(r)
    return out


@pytest.mark.parametrize("profile", ["csee", "michelin"])
def test_kpi_sur_verite_terrain(profile):
    gt = ground_truth(profile)
    d = date.fromisoformat(gt["kpis"]["date_statut"])
    assert kpi_diff(compute_kpis(as_rows(gt["rows"]), d, lots(profile)), gt["kpis"]) == []


@pytest.mark.parametrize("profile", ["csee", "michelin"])
def test_kpi_bout_en_bout(profile):
    """Excel hétérogènes -> ingestion -> mapping -> validation -> KPI = kpis.json."""
    gt = ground_truth(profile)
    _, tasks, _, _ = run_profile(profile)
    d = date.fromisoformat(gt["kpis"]["date_statut"])
    assert kpi_diff(compute_kpis(tasks, d, lots(profile)), gt["kpis"]) == []


def test_definitions_sur_cas_simple():
    """Cas calculable à la main : 1 tâche à mi-parcours, avancée à 25 %."""
    rows = [{"id_tache": "AAA-001", "id_lot": "AAA", "lot": "A", "tache": "t", "responsable": "r",
             "date_debut_prevue": "2026-12-01", "date_fin_prevue": "2026-12-21", "date_fin_reelle": None,
             "avancement_pct": 25.0, "charge_prevue_h": 100.0, "charge_consommee_h": 40.0,
             "statut": "en_cours", "commentaire": None}]
    k = compute_kpis(rows, date(2026, 12, 11), [("AAA", "A")])
    assert k["global"]["pv_h"] == 50.0 and k["global"]["ev_h"] == 25.0
    assert k["global"]["spi"] == 0.5 and k["lots_a_risque"] == ["AAA"]
    assert k["global"]["ecart_charge_h"] == 15.0 and k["global"]["nb_taches_en_retard"] == 0
