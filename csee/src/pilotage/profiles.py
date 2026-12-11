"""Profils de démonstration : seuls les libellés changent (CSEE ferroviaire / Michelin atelier)."""
from __future__ import annotations

import unicodedata

PROFILES: dict[str, dict] = {
    "csee": {
        "projet": "Resignalisation ligne fictive L42",
        "contexte": "lots projets ferroviaires (signalisation)",
        "lots": [
            {"code": "INS", "label": "Installation", "keywords": ["installation"]},
            {"code": "EUS", "label": "Essais usine", "keywords": ["usine"]},
            {"code": "ESI", "label": "Essais site", "keywords": ["site"]},
            {"code": "MES", "label": "Mise en service", "keywords": ["mes_", "mise_en_service"]},
            {"code": "DOC", "label": "Documentation", "keywords": ["documentation"]},
        ],
    },
    "michelin": {
        "projet": "Nouvelle ligne atelier fictive A7",
        "contexte": "projet industriel en atelier",
        "lots": [
            {"code": "MON", "label": "Montage ligne", "keywords": ["montage"]},
            {"code": "ESS", "label": "Essais machine", "keywords": ["machine"]},
            {"code": "QUA", "label": "Qualification process", "keywords": ["qualification"]},
            {"code": "DEM", "label": "Démarrage production", "keywords": ["demarrage"]},
            {"code": "DOC", "label": "Documentation atelier", "keywords": ["documentation"]},
        ],
    },
}


def norm(text: str) -> str:
    """Minuscules sans accents."""
    t = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return t.lower()


def identify_lot(profile: str, filename: str) -> tuple[str, str] | None:
    """Associe un fichier à un lot d'après son nom ; None si aucun mot-clé."""
    name = norm(filename)
    for lot in PROFILES[profile]["lots"]:
        if any(k in name for k in lot["keywords"]):
            return lot["code"], lot["label"]
    return None
