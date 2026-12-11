"""P1 : jeu de données synthétique (volume, vérité terrain, reproductibilité)."""
import importlib.util
import json
import sys

import pytest

from conftest import DATA


def load_generator():
    spec = importlib.util.spec_from_file_location("gen", DATA / "generate_dataset.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gen"] = mod  # requis par @dataclass
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("profile", ["csee", "michelin"])
def test_volume_et_verite_terrain(profile):
    files = sorted((DATA / "raw" / profile).glob("*.xlsx"))
    assert len(files) == 5
    gt = DATA / "ground_truth" / profile
    lines = (gt / "consolidated.csv").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) - 1 >= 40
    kpis = json.loads((gt / "kpis.json").read_text(encoding="utf-8"))
    assert kpis["global"]["nb_taches"] == len(lines) - 1
    assert len(kpis["anomalies"]) == 1


@pytest.mark.parametrize("profile", ["csee", "michelin"])
def test_generation_reproductible(tmp_path, profile):
    gen = load_generator()
    h1 = gen.generate(profile, tmp_path / "a")["hash"]
    h2 = gen.generate(profile, tmp_path / "b")["hash"]
    assert h1 == h2
    assert h1 == gen.dataset_hash(DATA, profile)  # identique aux fichiers commités
