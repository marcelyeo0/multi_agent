"""Fixtures communes : chemins et génération du jeu de données si absent."""
import subprocess
import sys
from pathlib import Path

import pytest

CSEE = Path(__file__).resolve().parents[1]
DATA = CSEE / "data"


@pytest.fixture(scope="session", autouse=True)
def dataset():
    """Garantit que les fichiers bruts et la vérité terrain existent."""
    if not (DATA / "ground_truth" / "michelin" / "kpis.json").exists():
        subprocess.run([sys.executable, str(DATA / "generate_dataset.py"), "--profile", "all"], check=True)
    return DATA
