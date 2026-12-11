"""Client LLM compatible OpenAI + mode mock déterministe.

Règle d'or : le LLM ne fait jamais d'arithmétique. Il propose des mappings de
colonnes et rédige du texte ; les chiffres viennent de agents/kpi.py.

Configuration (fichier csee/.env ou variables d'environnement) :
  LLM_MODE=mock|live, LLM_BASE_URL, LLM_API_KEY, LLM_MODEL,
  LLM_MOCK_LATENCY (secondes simulées par appel en mock, défaut 0.25).
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def load_env() -> None:
    """Charge csee/.env si présent (sans écraser l'environnement)."""
    try:
        from dotenv import load_dotenv
        load_dotenv(ENV_FILE, override=False)
    except ImportError:  # python-dotenv absent : on se contente de l'environnement
        pass


@dataclass
class LLMClient:
    """Façade unique : mock (déterministe, hors ligne) ou live (API OpenAI-compatible)."""

    mode: str = ""
    calls: list[dict] = field(default_factory=list)

    def __post_init__(self) -> None:
        load_env()
        self.mode = (self.mode or os.getenv("LLM_MODE", "mock")).lower()
        self.model = os.getenv("LLM_MODEL", "mock-model") if self.mode == "live" else "mock"
        self.latency = float(os.getenv("LLM_MOCK_LATENCY", "0.25"))
        self._client = None
        if self.mode == "live":
            from openai import OpenAI
            self._client = OpenAI(base_url=os.getenv("LLM_BASE_URL"), api_key=os.getenv("LLM_API_KEY"))

    # -- appels -------------------------------------------------------------
    def chat_text(self, system: str, user: str, *, mock: Callable[[], str], agent: str = "") -> str:
        """Renvoie du texte ; en mock, appelle la fonction déterministe fournie."""
        t0 = time.perf_counter()
        if self.mode == "live":
            resp = self._client.chat.completions.create(
                model=self.model, temperature=0,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
            out = resp.choices[0].message.content or ""
        else:
            time.sleep(self.latency)
            out = mock()
        self.calls.append({"agent": agent, "mode": self.mode, "prompt_chars": len(system) + len(user),
                           "answer_chars": len(out), "duration_s": round(time.perf_counter() - t0, 3)})
        return out

    def chat_json(self, system: str, user: str, *, mock: Callable[[], dict], agent: str = "") -> dict:
        """Renvoie un objet JSON (extrait du premier bloc {...} de la réponse en live)."""
        if self.mode != "live":
            return json.loads(self.chat_text(system, user, mock=lambda: json.dumps(mock(), ensure_ascii=False),
                                             agent=agent))
        txt = self.chat_text(system + "\nRéponds uniquement par un objet JSON valide.", user,
                             mock=lambda: "{}", agent=agent)
        m = re.search(r"\{.*\}", txt, re.S)
        return json.loads(m.group(0)) if m else {}
