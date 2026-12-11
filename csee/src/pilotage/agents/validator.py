"""Validator : normalisation (dates, pourcentages, statuts, identifiants) + règles métier (P3).

Une ligne qui viole une règle bloquante (avancement hors [0, 100], charge
consommée > 3x prévue, champ obligatoire manquant, dates incohérentes) est
écartée comme « aberrante ». Les incohérences mineures sont gardées en avertissement.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from pydantic import ValidationError

from ..profiles import norm
from ..schema import Task
from .ingestion import RawTable
from .mapper import ColumnMapping

STATUTS = {
    "termine": ["termine", "fait", "done", "clos", "closed", "livre", "realise", "acheve", "complete"],
    "en_cours": ["en cours", "in progress", "demarre", "en redaction", "wip", "ongoing", "started"],
    "a_faire": ["a faire", "non demarre", "not started", "planifie", "todo", "to do", "prevu"],
    "bloque": ["bloque", "blocked", "en attente", "suspendu", "on hold"],
}
EXCEL_EPOCH = date(1899, 12, 30)


@dataclass
class ValidationResult:
    tasks: list[Task] = field(default_factory=list)
    anomalies: list[dict] = field(default_factory=list)
    warnings: list[dict] = field(default_factory=list)
    conversions: dict = field(default_factory=dict)


def parse_date(v) -> date | None:
    """Date Excel, texte ISO, texte FR (jj/mm/aaaa) ou numéro de série Excel."""
    if v in (None, ""):
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, (int, float)) and 20000 < v < 80000:
        return EXCEL_EPOCH + timedelta(days=int(v))
    s = str(v).strip()
    if m := re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})(?:[ T].*)?", s):
        return date(int(m[1]), int(m[2]), int(m[3]))
    if m := re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s):
        return date(int(m[3]), int(m[2]), int(m[1]))
    raise ValueError(f"date illisible : {s!r}")


def parse_number(v) -> float | None:
    """Nombre, ou texte « 1 234,5 » / « 45 % »."""
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace(" ", "").replace(" ", "").replace("%", "").replace(",", ".")
    return float(s)


def percent_scale(values: list) -> tuple[float, str]:
    """Détecte l'échelle d'une colonne d'avancement : texte « % », fraction 0-1 ou 0-100."""
    if any(isinstance(v, str) and "%" in v for v in values):
        return 1.0, "texte « % »"
    nums = [parse_number(v) for v in values if v not in (None, "")]
    if nums and max(nums) <= 1.0:
        return 100.0, "fraction 0-1 -> x100"
    return 1.0, "pourcentage 0-100"


def parse_statut(v, avancement: float | None) -> str:
    """Vocabulaire hétérogène -> a_faire | en_cours | termine | bloque."""
    s = norm(v or "").strip()
    for key, words in STATUTS.items():
        if s in words:
            return key
    # repli : déduit de l'avancement
    if avancement is None or avancement == 0:
        return "a_faire"
    return "termine" if avancement >= 100 else "en_cours"


def make_id(raw, id_lot: str, row_index: int) -> str:
    """Identifiant normalisé LOT-NNN à partir des chiffres finaux de la référence source."""
    m = re.search(r"(\d+)\s*$", str(raw or ""))
    return f"{id_lot}-{int(m[1]) if m else row_index + 1:03d}"


def validate(table: RawTable, mapping: list[ColumnMapping], id_lot: str, lot: str) -> ValidationResult:
    """Applique le mapping, normalise chaque ligne et la valide contre le schéma."""
    res = ValidationResult()
    idx = {m.target: table.columns.index(m.source) for m in mapping if m.target}
    scale, how = (1.0, "absent")
    if "avancement_pct" in idx:
        scale, how = percent_scale([r[idx["avancement_pct"]] for r in table.rows])
    res.conversions["avancement_pct"] = how

    def get(row, f):
        return row[idx[f]] if f in idx else None

    for i, row in enumerate(table.rows):
        ref = get(row, "id_tache")
        tid = make_id(ref, id_lot, i)
        try:
            av = parse_number(get(row, "avancement_pct"))
            av = round(av * scale, 2) if av is not None else 0.0
            rec = {
                "id_tache": tid, "id_lot": id_lot, "lot": lot,
                "tache": str(get(row, "tache") or "").strip(),
                "responsable": str(get(row, "responsable") or "").strip(),
                "date_debut_prevue": parse_date(get(row, "date_debut_prevue")),
                "date_fin_prevue": parse_date(get(row, "date_fin_prevue")),
                "date_fin_reelle": parse_date(get(row, "date_fin_reelle")),
                "avancement_pct": av,
                "charge_prevue_h": parse_number(get(row, "charge_prevue_h")),
                "charge_consommee_h": parse_number(get(row, "charge_consommee_h")) or 0.0,
                "statut": parse_statut(get(row, "statut"), av),
                "commentaire": (str(get(row, "commentaire")).strip() or None)
                if get(row, "commentaire") not in (None, "") else None,
            }
            # règles métier bloquantes, explicitées avant la validation pydantic
            regles = []
            if not 0 <= av <= 100:
                regles.append(f"avancement_pct = {av:g} hors [0, 100]")
            cp, cc = rec["charge_prevue_h"], rec["charge_consommee_h"]
            if cp and cc > 3 * cp:
                regles.append(f"charge consommée {cc:g} h > 3 x charge prévue {cp:g} h")
            if regles:
                raise ValueError("; ".join(regles))
            task = Task(**rec)
        except (ValidationError, ValueError, TypeError) as e:
            msgs = ([f"{'.'.join(map(str, er['loc'])) or 'ligne'} : {er['msg']}" for er in e.errors()]
                    if isinstance(e, ValidationError) else str(e).split("; "))
            res.anomalies.append({"id_tache": tid, "fichier": table.file, "ref_source": str(ref),
                                  "tache": str(get(row, "tache") or ""), "raisons": msgs})
            continue
        # règles non bloquantes
        if task.statut == "termine" and (task.avancement_pct < 100 or not task.date_fin_reelle):
            res.warnings.append({"id_tache": tid, "msg": "terminé sans 100 % ou sans date de fin réelle"})
        if task.date_fin_reelle and task.statut != "termine":
            res.warnings.append({"id_tache": tid, "msg": "date de fin réelle mais statut non terminé"})
        res.tasks.append(task)
    return res
