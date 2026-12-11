"""P5 : orchestration LangGraph (durée, événements, parallélisme)."""
import json

import pytest

from pilotage.cli import AGENTS, run_pipeline


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    return run_pipeline("csee", "mock", True, "t-graph", tmp_path_factory.mktemp("runs"), copy_to_viz=False)


def test_run_mock_sous_30_s(run):
    assert run["duree_s"] < 30


def test_un_evenement_par_agent_au_moins(run):
    assert run["agents_sans_evenement"] == []
    assert set(run["agents_avec_evenements"]) == set(AGENTS)


def test_fichiers_et_types_evenements(run, tmp_path_factory):
    run_dir = next(tmp_path_factory.getbasetemp().glob("runs*/t-graph"))
    events = [json.loads(l) for l in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    types = {e["type"] for e in events}
    assert {"run_start", "file_ingested", "agent_start", "message", "agent_end",
            "judge_reject", "judge_accept", "run_end"} <= types
    assert (run_dir / "events.js").read_text(encoding="utf-8").startswith("// Généré")
    assert all("ts" in e and "t" in e for e in events)
    assert all("duration_ms" in e for e in events if e["type"] == "agent_end")
    msgs = [e for e in events if e["type"] == "message"]
    assert all({"from", "to", "resume", "payload_size"} <= set(e) for e in msgs)


def test_workers_en_parallele(tmp_path_factory):
    run_dir = next(tmp_path_factory.getbasetemp().glob("runs*/t-graph"))
    ev = [json.loads(l) for l in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    starts = [e["t"] for e in ev if e["type"] == "agent_start" and e["agent"] == "mapper"]
    ends = [e["t"] for e in ev if e["type"] == "agent_end" and e["agent"] == "mapper"]
    assert len(starts) == 5
    assert max(starts) < min(ends)  # les 5 mappers tournent en même temps
