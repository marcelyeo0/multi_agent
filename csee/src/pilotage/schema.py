"""Modèles pydantic du schéma commun (miroir de data/schema/lot_schema.json)."""
from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

# Champs du schéma commun, dans l'ordre du CSV consolidé
FIELDS = [
    "id_tache", "id_lot", "lot", "tache", "responsable", "date_debut_prevue",
    "date_fin_prevue", "date_fin_reelle", "avancement_pct", "charge_prevue_h",
    "charge_consommee_h", "statut", "commentaire",
]

# Champs que le mapper doit retrouver dans les colonnes source
# (id_lot et lot viennent du planner, d'après le nom du fichier)
MAPPABLE_FIELDS: dict[str, str] = {
    "id_tache": "identifiant / référence / numéro de la tâche",
    "tache": "libellé de la tâche, de l'opération ou du livrable",
    "responsable": "personne responsable (pilote, owner, rédacteur)",
    "date_debut_prevue": "date de début prévue",
    "date_fin_prevue": "date de fin prévue / date cible",
    "date_fin_reelle": "date de fin réelle / de livraison (vide si non terminée)",
    "avancement_pct": "avancement (en %, en fraction 0-1 ou en texte « 45 % »)",
    "charge_prevue_h": "charge prévue / budget en heures",
    "charge_consommee_h": "charge consommée / réalisée en heures",
    "statut": "statut / état de la tâche",
    "commentaire": "commentaire, remarque, observation",
}

Statut = Literal["a_faire", "en_cours", "termine", "bloque"]


class Task(BaseModel):
    """Une tâche de lot harmonisée (contrat de données commun)."""

    id_tache: str = Field(pattern=r"^[A-Z]{3}-\d{3}$")
    id_lot: str = Field(pattern=r"^[A-Z]{3}$")
    lot: str = Field(min_length=1)
    tache: str = Field(min_length=1)
    responsable: str = Field(min_length=1)
    date_debut_prevue: date
    date_fin_prevue: date
    date_fin_reelle: Optional[date] = None
    avancement_pct: float = Field(ge=0, le=100)
    charge_prevue_h: float = Field(gt=0)
    charge_consommee_h: float = Field(ge=0)
    statut: Statut
    commentaire: Optional[str] = None

    @field_validator("commentaire")
    @classmethod
    def _vide_vers_none(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() or None if isinstance(v, str) else v

    @model_validator(mode="after")
    def _regles_bloquantes(self) -> "Task":
        """Règles métier qui rendent la ligne inexploitable."""
        if self.date_fin_prevue < self.date_debut_prevue:
            raise ValueError("date_fin_prevue < date_debut_prevue")
        if self.charge_consommee_h > 3 * self.charge_prevue_h:
            raise ValueError("charge_consommee_h > 3 x charge_prevue_h")
        return self

    def row(self) -> dict:
        """Ligne sérialisable (dates ISO) dans l'ordre de FIELDS."""
        d = self.model_dump(mode="json")
        return {k: d[k] for k in FIELDS}
