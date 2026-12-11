# Copilote multi-agent de pilotage des lots projets

> Squelette (phase P0). Le pitch, le schéma et les chiffres mesurés arrivent en P8.

## Pitch (à compléter en P8)

Chaque responsable de lot remonte son avancement dans son propre Excel. Le pipeline les ingère, les harmonise vers un schéma commun, calcule les KPI de façon déterministe, rédige une synthèse par niveau de management, et un agent juge vérifie chaque chiffre.

## Pipeline

```mermaid
flowchart LR
  F[5 fichiers .xlsx] --> P[Planner]
  P --> I1[Ingestion x5, en parallèle]
  I1 --> M[Mapper LLM]
  M --> V[Validator]
  V --> K[KPI déterministe]
  K --> R[Reporter LLM]
  R --> J{Juge}
  J -- rejet, 2 relances max --> R
  J -- ok --> S[Restitution]
```

## Contrat de données

`data/schema/lot_schema.json` : 13 champs typés (id_tache, id_lot, lot, tache, responsable, dates prévues/réelle, avancement_pct, charges prévue/consommée, statut, commentaire) et règles métier.

## Lancer (PowerShell)

```powershell
cd csee
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python data\generate_dataset.py          # P1
$env:PYTHONPATH = "src"
python -m pilotage.cli run --profile csee # P5
pytest                                    # tests
Start-Process viz\pipeline.html
Start-Process viz\tracking.html
```

## Chiffres mesurés

À remplir en P8 (aucune valeur avant mesure).
