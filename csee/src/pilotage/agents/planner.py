"""Planner : inventorie les fichiers sources et affecte chacun à un lot (P5)."""
from __future__ import annotations

from pathlib import Path

from ..profiles import PROFILES, identify_lot


def plan(raw_dir: Path, profile: str) -> dict:
    """Renvoie la liste des fichiers à traiter (un worker par fichier) et les fichiers ignorés."""
    files, ignored = [], []
    for p in sorted(raw_dir.glob("*.xlsx")):
        if p.name.startswith("~$"):
            continue
        lot = identify_lot(profile, p.name)
        if lot is None:
            ignored.append({"file": p.name, "raison": "aucun lot reconnu dans le nom"})
            continue
        files.append({"path": str(p), "file": p.name, "id_lot": lot[0], "lot": lot[1]})
    order = [l["code"] for l in PROFILES[profile]["lots"]]
    files.sort(key=lambda f: order.index(f["id_lot"]))
    return {"files": files, "ignored": ignored,
            "etapes": ["ingestion x%d (parallèle)" % len(files), "mapping", "validation",
                       "consolidation", "kpi", "reporter", "juge", "restitution"]}
