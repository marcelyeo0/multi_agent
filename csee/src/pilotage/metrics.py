"""Mesures de qualité contre la vérité terrain (utilisées par les tests et la CLI)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

GT_ROOT = Path(__file__).resolve().parents[2] / "data" / "ground_truth"


def ground_truth(profile: str) -> dict:
    """Charge mapping.json, kpis.json et consolidated.csv d'un profil (s'ils existent)."""
    d = GT_ROOT / profile
    if not (d / "kpis.json").exists():
        return {}
    with (d / "consolidated.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return {"mapping": json.loads((d / "mapping.json").read_text(encoding="utf-8")),
            "kpis": json.loads((d / "kpis.json").read_text(encoding="utf-8")),
            "rows": rows}


def mapping_accuracy(mappings: dict[str, list[dict]], gt_mapping: dict) -> dict:
    """Part des colonnes dont le champ cible proposé = celui de la vérité terrain."""
    ok = tot = 0
    errors = []
    for fname, cols in mappings.items():
        expected = gt_mapping.get(fname, {}).get("colonnes", {})
        for m in cols:
            tot += 1
            if expected.get(m["source"]) == m["target"]:
                ok += 1
            else:
                errors.append({"fichier": fname, "source": m["source"], "propose": m["target"],
                               "attendu": expected.get(m["source"])})
    return {"ok": ok, "total": tot, "pct": round(100 * ok / tot, 1) if tot else 0.0, "erreurs": errors}


def _flat(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (int, float)):
        return str(float(v))
    return str(v)


def consolidation_diff(rows: list[dict], gt_rows: list[dict]) -> list[dict]:
    """Différences cellule par cellule entre la consolidation et la vérité terrain."""
    diffs = []
    gt = {r["id_tache"]: r for r in gt_rows}
    got = {r["id_tache"]: r for r in rows}
    for tid in sorted(set(gt) | set(got)):
        if tid not in got or tid not in gt:
            diffs.append({"id_tache": tid, "champ": "*", "attendu": tid in gt, "obtenu": tid in got})
            continue
        for k, v in gt[tid].items():
            if _flat(got[tid].get(k)) != v:
                diffs.append({"id_tache": tid, "champ": k, "attendu": v, "obtenu": got[tid].get(k)})
    return diffs


def kpi_diff(kpis: dict, expected: dict, tol: float = 1e-9) -> list[str]:
    """Chemins des KPI qui diffèrent de kpis.json (comparaison récursive)."""
    out = []

    def walk(a, b, path):
        if isinstance(b, dict):
            for k in b:
                if k in ("profil", "projet", "anomalies"):
                    continue
                if not isinstance(a, dict) or k not in a:
                    out.append(f"{path}.{k} manquant")
                else:
                    walk(a[k], b[k], f"{path}.{k}")
        elif isinstance(b, list):
            if not isinstance(a, list) or len(a) != len(b):
                out.append(f"{path} longueur")
            else:
                for i, (x, y) in enumerate(zip(a, b)):
                    walk(x, y, f"{path}[{i}]")
        elif isinstance(b, (int, float)) and not isinstance(b, bool) and isinstance(a, (int, float)):
            if abs(a - b) > tol:
                out.append(f"{path} : {a} != {b}")
        elif a != b:
            out.append(f"{path} : {a!r} != {b!r}")

    walk(kpis, expected, "kpis")
    return out
