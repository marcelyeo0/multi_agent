"""Bus d'événements : runs/<run_id>/events.jsonl + events.js, copie vers viz/latest_events.js (P5).

Types : run_start, file_ingested, agent_start, message, agent_end, judge_reject,
judge_accept, run_end. Chaque événement porte seq, ts (ISO), t (s depuis le début).
Thread-safe : les workers d'ingestion émettent en parallèle.
"""
from __future__ import annotations

import json
import shutil
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

VIZ_DIR = Path(__file__).resolve().parents[2] / "viz"


class EventBus:
    """Collecte les événements d'un run et les écrit au fil de l'eau."""

    def __init__(self, run_dir: Path, run_id: str, copy_to_viz: bool = True):
        self.run_dir = run_dir
        self.run_id = run_id
        self.copy_to_viz = copy_to_viz
        self.events: list[dict] = []
        self._lock = threading.Lock()
        self._t0 = time.perf_counter()
        run_dir.mkdir(parents=True, exist_ok=True)
        self._fh = (run_dir / "events.jsonl").open("w", encoding="utf-8")

    def emit(self, type_: str, **data) -> dict:
        """Ajoute un événement horodaté (et l'écrit immédiatement)."""
        with self._lock:
            ev = {"seq": len(self.events), "ts": datetime.now().astimezone().isoformat(timespec="milliseconds"),
                  "t": round(time.perf_counter() - self._t0, 3), "type": type_, "run_id": self.run_id}
            ev.update({k: v for k, v in data.items() if v is not None})
            self.events.append(ev)
            self._fh.write(json.dumps(ev, ensure_ascii=False, default=str) + "\n")
            self._fh.flush()
            return ev

    def message(self, frm: str, to: str, resume: str, payload=None) -> dict:
        """Message entre agents : résumé lisible + taille de la charge utile."""
        size = len(json.dumps(payload, ensure_ascii=False, default=str)) if payload is not None else 0
        return self.emit("message", **{"from": frm, "to": to, "resume": resume, "payload_size": size})

    @contextmanager
    def agent(self, node: str, agent: str, file: str | None = None, **start):
        """Encadre l'exécution d'un agent : agent_start puis agent_end (durée, sortie)."""
        t0 = time.perf_counter()
        self.emit("agent_start", node=node, agent=agent, file=file, **start)
        info: dict = {}
        try:
            yield info
        except Exception as e:
            self.emit("agent_end", node=node, agent=agent, file=file, status="error",
                      duration_ms=round(1000 * (time.perf_counter() - t0)), error=repr(e))
            raise
        self.emit("agent_end", node=node, agent=agent, file=file, status=info.pop("status", "ok"),
                  duration_ms=round(1000 * (time.perf_counter() - t0)), **info)

    def close(self) -> None:
        """Ferme le journal, écrit events.js et le copie vers viz/latest_events.js."""
        self._fh.close()
        js = ("// Généré par pilotage.events — run " + self.run_id + "\n"
              "window.PIPELINE_EVENTS = " + json.dumps(self.events, ensure_ascii=False, default=str) + ";\n")
        (self.run_dir / "events.js").write_text(js, encoding="utf-8")
        if self.copy_to_viz:
            VIZ_DIR.mkdir(exist_ok=True)
            shutil.copyfile(self.run_dir / "events.js", VIZ_DIR / "latest_events.js")
