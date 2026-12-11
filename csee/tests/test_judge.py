"""P6 : le juge rattrape les chiffres faux ; la synthèse finale n'en contient aucun."""
from datetime import date

import pytest

import pilotage.graph as graph_mod
from pilotage.agents.judge import check
from pilotage.agents.kpi import compute_kpis
from pilotage.agents.reporter import fr, inject_error, templates
from pilotage.cli import run_pipeline
from pilotage.profiles import PROFILES

from test_mapper import run_profile


@pytest.fixture(scope="module")
def ctx():
    _, tasks, _, _ = run_profile("csee")
    lots = [(l["code"], l["label"]) for l in PROFILES["csee"]["lots"]]
    k = compute_kpis(tasks, date(2026, 12, 11), lots)
    return k, [t["tache"] for t in tasks]


def test_gabarit_juste_accepte(ctx):
    k, labels = ctx
    v = check(templates(k, "P"), k, labels)
    assert v["ok"] and v["checked"] > 30


def test_erreur_injectee_rattrapee(ctx):
    k, labels = ctx
    bad, info = inject_error(templates(k, "P"), k)
    v = check(bad, k, labels)
    assert not v["ok"] and len(v["errors"]) == 1
    assert v["errors"][0]["valeur"] == fr(info["injecte"])


@pytest.mark.parametrize("faux", ["SPI de 0,81", "écart de +999,0 h", "75,0 h consommées", "33 j après"])
def test_autres_erreurs_detectees(ctx, faux):
    k, labels = ctx
    r = templates(k, "P")
    r["direction"] += f"\n- Phrase ajoutée : {faux}."
    assert not check(r, k, labels)["ok"]


def test_tolerance_un_demi_point(ctx):
    k, labels = ctx
    r = templates(k, "P")
    g = k["global"]["avancement_pondere_pct"]
    r["direction"] += f"\n- Arrondi : {fr(g + 0.4)} %."
    assert check(r, k, labels)["ok"]


def test_section_manquante(ctx):
    k, labels = ctx
    r = templates(k, "P")
    del r["lots"]
    assert not check(r, k, labels)["ok"]


def test_zero_chiffre_faux_sur_5_runs(tmp_path):
    for i in range(5):
        s = run_pipeline("csee", "mock", True, f"r{i}", tmp_path, copy_to_viz=False)
        assert s["juge"]["chiffres_faux_final"] == 0
        assert s["juge"]["rejets"] == 1  # l'erreur injectée est rattrapée à chaque fois


def test_repli_apres_2_relances(tmp_path, monkeypatch):
    """Reporter toujours faux -> 1 essai + 2 relances, puis repli sur gabarit, 0 chiffre faux."""
    orig = graph_mod.write_reports

    def always_wrong(k, projet, llm, attempt=0, feedback=None, inject=True):
        rep, meta = orig(k, projet, llm, 0, feedback, inject=True)
        return rep, meta

    monkeypatch.setattr(graph_mod, "write_reports", always_wrong)
    s = run_pipeline("csee", "mock", True, "repli", tmp_path, copy_to_viz=False)
    assert s["juge"]["essais"] == 3 and s["juge"]["repli_gabarit"]
    assert s["juge"]["chiffres_faux_final"] == 0
