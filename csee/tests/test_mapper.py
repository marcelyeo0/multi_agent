"""P3 : ingestion + mapping + validation contre la vérité terrain."""
import pytest

from conftest import DATA
from pilotage.agents.ingestion import read_table
from pilotage.agents.mapper import map_columns
from pilotage.agents.validator import validate
from pilotage.llm import LLMClient
from pilotage.metrics import consolidation_diff, ground_truth, mapping_accuracy
from pilotage.profiles import identify_lot


def run_profile(profile):
    llm = LLMClient("mock")
    llm.latency = 0
    mappings, tasks, anomalies, crashes = {}, [], [], []
    for f in sorted((DATA / "raw" / profile).glob("*.xlsx")):
        try:
            table = read_table(f)
            cols = map_columns(table, llm)
            code, label = identify_lot(profile, f.name)
            res = validate(table, cols, code, label)
        except Exception as e:  # on compte les crashs au lieu d'échouer au premier
            crashes.append((f.name, repr(e)))
            continue
        mappings[f.name] = [vars(c) for c in cols]
        tasks += [t.row() for t in res.tasks]
        anomalies += res.anomalies
    return mappings, tasks, anomalies, crashes


@pytest.mark.parametrize("profile", ["csee", "michelin"])
def test_mapping_au_moins_95_pct(profile):
    mappings, _, _, crashes = run_profile(profile)
    assert crashes == []
    acc = mapping_accuracy(mappings, ground_truth(profile)["mapping"])
    print(f"\n[{profile}] mapping {acc['ok']}/{acc['total']} = {acc['pct']} %")
    assert acc["pct"] >= 95, acc["erreurs"]


@pytest.mark.parametrize("profile", ["csee", "michelin"])
def test_zero_crash_et_ligne_aberrante(profile):
    _, tasks, anomalies, crashes = run_profile(profile)
    assert crashes == []
    gt = ground_truth(profile)
    assert sorted(a["id_tache"] for a in anomalies) == sorted(a["id_tache"] for a in gt["kpis"]["anomalies"])
    assert len(tasks) == len(gt["rows"])


@pytest.mark.parametrize("profile", ["csee", "michelin"])
def test_consolidation_identique_verite_terrain(profile):
    _, tasks, _, _ = run_profile(profile)
    assert consolidation_diff(tasks, ground_truth(profile)["rows"]) == []


def test_colonnes_abregees_a_valider():
    mappings, *_ = run_profile("csee")
    flagged = [m["source"] for m in mappings["MES_tableau_de_bord.xlsx"] if m["a_valider"]]
    assert "Avct" in flagged  # abréviation ambiguë -> validation humaine
