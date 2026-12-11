"""Met à jour viz/tracking.js (window.TRACKING) à la fin d'une phase.

Usage :
  python tools/track.py phase P1 --status done --note "..." \
      --measure "Fichiers .xlsx=5" --measure "Tâches au total=45" [--commit abc1234] [--check-all]
  python tools/track.py metric mapping_pct 100
  python tools/track.py commit P0 1640d04
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "viz" / "tracking.js"
HEADER = ("// Données du suivi de projet, lues par tracking.html via <script src=\"tracking.js\">.\n"
          "// Mis à jour par tools/track.py à la fin de chaque phase.\n"
          "// Statuts phase : todo | in_progress | done | at_risk.\n"
          "// Indicateurs : target (cible) vs measured (null tant que non mesuré — jamais inventé).\n")


def load() -> dict:
    txt = PATH.read_text(encoding="utf-8")
    return json.loads(txt[txt.index("{"): txt.rindex("}") + 1])


def save(data: dict) -> None:
    data["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    PATH.write_text(HEADER + "window.TRACKING = " + json.dumps(data, ensure_ascii=False, indent=2) + ";\n",
                    encoding="utf-8")


def judge(ind: dict) -> str:
    """met / partial / missed selon cible vs mesuré."""
    m, t = ind["measured"], ind["target"]
    if m is None:
        return "pending"
    if ind.get("lower_is_better"):
        return "met" if m <= t else ("partial" if m <= t * 1.5 + 1 else "missed")
    return "met" if m >= t else ("partial" if m >= 0.8 * t else "missed")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("phase")
    p.add_argument("id")
    p.add_argument("--status")
    p.add_argument("--note")
    p.add_argument("--commit")
    p.add_argument("--measure", action="append", default=[], help="libellé=valeur")
    p.add_argument("--check-all", action="store_true", help="coche toutes les actions")
    p.add_argument("--check", action="append", default=[], help="index d'action à cocher")
    m = sub.add_parser("metric")
    m.add_argument("key")
    m.add_argument("value", type=float)
    c = sub.add_parser("commit")
    c.add_argument("id")
    c.add_argument("sha")
    a = ap.parse_args()

    data = load()
    if a.cmd == "metric":
        v = a.value
        data["key_metrics"][a.key] = int(v) if v.is_integer() else v
    else:
        ph = next(x for x in data["phases"] if x["id"] == a.id)
        if a.cmd == "commit":
            ph["commit"] = a.sha
        else:
            for spec in a.measure:
                label, val = spec.rsplit("=", 1)
                ind = next(i for i in ph["indicators"] if i["label"] == label)
                v = float(val)
                ind["measured"] = int(v) if v.is_integer() else v
                ind["status"] = judge(ind)
            if a.check_all:
                for act in ph["actions"]:
                    act["done"] = True
            for i in a.check:
                ph["actions"][int(i)]["done"] = True
            if a.status:
                ph["status"] = a.status
                ph["finished_at" if a.status in ("done", "at_risk") else "started_at"] = \
                    datetime.now().astimezone().isoformat(timespec="seconds")
            if a.note is not None:
                ph["note"] = a.note
            if a.commit:
                ph["commit"] = a.commit
    save(data)
    print(f"tracking.js mis à jour ({a.cmd} {getattr(a, 'id', getattr(a, 'key', ''))})")


if __name__ == "__main__":
    main()
