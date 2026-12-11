"""Mapper : propose colonne source -> champ du schéma commun, avec une confiance (P3).

- mode live : le LLM reçoit les en-têtes + 3 valeurs d'exemple par colonne et
  renvoie un mapping JSON ;
- mode mock : même contrat, réponse calculée de façon déterministe par un
  appariement lexical (synonymes pondérés) + contrôle du type des valeurs.

Toute proposition de confiance < 0,7 est signalée « à valider par un humain ».
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from ..llm import LLMClient
from ..profiles import norm
from ..schema import MAPPABLE_FIELDS
from .ingestion import RawTable

SEUIL_VALIDATION = 0.7

# (synonyme normalisé, poids) — les abréviations ont un poids faible : un humain doit valider
SYNONYMS: dict[str, list[tuple[str, float]]] = {
    "id_tache": [("ref", 0.95), ("reference", 0.95), ("id", 0.9), ("identifiant", 0.95),
                 ("code doc", 0.9), ("code", 0.8), ("numero", 0.9), ("n", 0.65), ("no", 0.65)],
    "tache": [("tache", 1.0), ("task", 1.0), ("intitule", 0.95), ("libelle", 0.95),
              ("operation", 0.9), ("livrable", 0.9), ("document", 0.85), ("designation", 0.9),
              ("activite", 0.9)],
    "responsable": [("responsable", 1.0), ("pilote", 0.9), ("owner", 0.95), ("redacteur", 0.85),
                    ("technicien", 0.85), ("porteur", 0.85), ("resp", 0.78)],
    "date_debut_prevue": [("debut prevu", 1.0), ("planned start", 1.0), ("planning debut", 0.95),
                          ("date debut", 0.9), ("deb prev", 0.76), ("debut", 0.8), ("start", 0.8)],
    "date_fin_prevue": [("fin prevue", 1.0), ("planned end", 1.0), ("planning fin", 0.9),
                        ("date cible", 0.85), ("echeance", 0.9), ("fin prev", 0.76), ("fin", 0.6),
                        ("end", 0.6)],
    "date_fin_reelle": [("fin reelle", 1.0), ("actual end", 1.0), ("planning fin reelle", 0.95),
                        ("date livraison", 0.85), ("livre le", 0.85), ("fin real", 0.76)],
    "avancement_pct": [("avancement", 1.0), ("pct realise", 0.95), ("progress", 1.0),
                       ("progression", 1.0), ("avancement pct", 1.0), ("avct", 0.62)],
    "charge_prevue_h": [("heures prevues", 1.0), ("planned effort h", 1.0), ("planned effort", 0.95),
                        ("charge h prevue", 0.95), ("charge prevue", 1.0), ("budget h", 0.85),
                        ("budget", 0.8), ("ch prev", 0.74)],
    "charge_consommee_h": [("heures passees", 1.0), ("actual effort h", 1.0), ("actual effort", 0.95),
                           ("charge h consommee", 0.95), ("charge consommee", 1.0), ("realise h", 0.85),
                           ("temps passe", 0.9), ("ch cons", 0.74)],
    "statut": [("statut", 1.0), ("status", 1.0), ("etat", 0.95), ("etat doc", 0.9), ("state", 0.95)],
    "commentaire": [("commentaire", 1.0), ("commentaires", 1.0), ("comment", 1.0), ("remarques", 0.95),
                    ("remarque", 0.95), ("observations", 0.95), ("notes", 0.85), ("obs", 0.62)],
}
DATE_FIELDS = {"date_debut_prevue", "date_fin_prevue", "date_fin_reelle"}
NUM_FIELDS = {"avancement_pct", "charge_prevue_h", "charge_consommee_h"}


@dataclass
class ColumnMapping:
    source: str
    target: str | None
    confidence: float
    a_valider: bool
    raison: str = ""


def tokens(text: str) -> list[str]:
    """Normalise un en-tête : sans accents, % -> pct, ponctuation retirée."""
    t = norm(text).replace("%", " pct ")
    return [w for w in re.split(r"[^a-z0-9]+", t) if w]


def _looks_date(v: str) -> bool:
    return bool(re.match(r"^\d{4}-\d{2}-\d{2}|^\d{1,2}/\d{1,2}/\d{4}", v))


def _looks_num(v: str) -> bool:
    return bool(re.fullmatch(r"-?\d+([.,]\d+)?\s*%?", v.strip()))


def _lexical(col: list[str], syn: list[str]) -> float:
    """Qualité d'appariement entre les tokens d'un en-tête et ceux d'un synonyme."""
    if col == syn:
        return 1.0
    n = len(syn)
    for i in range(len(col) - n + 1):
        if col[i:i + n] == syn:
            extra = len(col) - n
            return max(0.55, 0.92 - 0.06 * extra + 0.02 * n)
    return 0.0


def mock_mapping(table: RawTable) -> dict:
    """Réponse « LLM » déterministe : même format JSON que le mode live."""
    samples = table.samples()
    cands = []  # (score, colonne, champ)
    for col in table.columns:
        ct = tokens(col)
        vals = samples.get(col, [])
        for fld, syns in SYNONYMS.items():
            best = max(w * _lexical(ct, tokens(s)) for s, w in syns)
            if best and vals:
                if fld in DATE_FIELDS and not any(_looks_date(v) for v in vals):
                    best *= 0.4
                if fld in NUM_FIELDS and not all(_looks_num(v) for v in vals):
                    best *= 0.4
            if best > 0:
                cands.append((round(best, 2), col, fld))
    # affectation gloutonne : un champ par colonne, une colonne par champ
    cands.sort(key=lambda c: (-c[0], table.columns.index(c[1])))
    used_cols, used_fields, out = set(), set(), {}
    for score, col, fld in cands:
        if col in used_cols or fld in used_fields or score < 0.35:
            continue
        used_cols.add(col)
        used_fields.add(fld)
        out[col] = {"source": col, "target": fld, "confidence": score,
                    "raison": f"en-tête proche de « {fld} »"}
    mapping = []
    for col in table.columns:
        mapping.append(out.get(col, {"source": col, "target": None, "confidence": 0.8,
                                     "raison": "aucun champ du schéma ne correspond : colonne ignorée"}))
    return {"mapping": mapping}


SYSTEM = ("Tu es l'agent Mapper d'un pipeline de pilotage de lots projets. "
          "On te donne les colonnes d'un fichier Excel de suivi (en-tête + exemples de valeurs). "
          "Associe chaque colonne à UN champ du schéma commun, ou à null si aucun ne convient. "
          "Un champ ne peut être utilisé qu'une fois. Ne calcule rien. "
          'Format : {"mapping": [{"source": str, "target": str|null, "confidence": 0..1, "raison": str}]}')


def build_prompt(table: RawTable) -> str:
    return json.dumps({"fichier": table.file, "onglet": table.sheet,
                       "schema": MAPPABLE_FIELDS, "colonnes": table.samples()},
                      ensure_ascii=False, indent=1, default=str)


def map_columns(table: RawTable, llm: LLMClient) -> list[ColumnMapping]:
    """Interroge le LLM (ou le mock) puis nettoie la réponse."""
    raw = llm.chat_json(SYSTEM, build_prompt(table), mock=lambda: mock_mapping(table), agent="mapper")
    by_src = {m.get("source"): m for m in raw.get("mapping", []) if isinstance(m, dict)}
    result, seen = [], {}
    for col in table.columns:
        m = by_src.get(col, {})
        tgt = m.get("target")
        tgt = tgt if tgt in MAPPABLE_FIELDS else None
        conf = float(m.get("confidence", 0) or 0)
        if tgt in seen:  # champ en double : on garde la plus forte confiance
            other = seen[tgt]
            if other.confidence >= conf:
                tgt, conf = None, 0.5
            else:
                other.target, other.confidence, other.a_valider = None, 0.5, True
        cm = ColumnMapping(col, tgt, round(conf, 2), conf < SEUIL_VALIDATION, m.get("raison", ""))
        if tgt:
            seen[tgt] = cm
        result.append(cm)
    return result


__all__ = ["ColumnMapping", "map_columns", "mock_mapping", "SEUIL_VALIDATION"]
