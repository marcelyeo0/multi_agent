# Copilote multi-agent de pilotage des lots projets

**Le problème :** chaque responsable de lot suit son avancement dans son propre Excel, et la consolidation est manuelle, lente et source d'erreurs.
**La solution :** un pipeline multi-agent (LangGraph). Il ingère les fichiers hétérogènes en parallèle et les harmonise vers un schéma commun. Il calcule les KPI de façon déterministe et rédige une synthèse par niveau de management. Un agent juge vérifie chaque chiffre.
**En production :** Power Apps et Power Automate font la collecte (voir `docs/power_platform.md`), ce pipeline fait la consolidation.

## Pipeline

```mermaid
flowchart LR
  F[(5 Excel hétérogènes)] --> P[Planner]
  P -->|Send x5, en parallèle| W1[Ingestion INS] & W2[Ingestion EUS] & W3[Ingestion ESI] & W4[Ingestion MES] & W5[Ingestion DOC]
  W1 & W2 & W3 & W4 & W5 --> M[Mapper LLM<br/>colonne → champ + confiance]
  M --> V[Validator<br/>dates, %, statuts, règles métier]
  V --> C[Consolidation]
  C --> K[KPI déterministe<br/>avancement pondéré, SPI, retards]
  K --> R[Reporter LLM<br/>direction / projet / lots]
  R --> J{Juge<br/>chaque nombre vs KPI}
  J -- rejet, 2 relances max --> R
  J -- validé --> S[Restitution<br/>.md + .html]
```

Dans le schéma, chaque worker enchaîne ingestion, mapping et validation pour un fichier. Les 5 workers tournent en parallèle. Le LLM ne fait **jamais** d'arithmétique : il propose des mappings et rédige du texte, et les chiffres viennent de `agents/kpi.py`.

## Chiffres mesurés

Ces chiffres ont été mesurés le 11/12/2026 en mode `mock` sur le jeu de données synthétique.

| Mesure | Valeur | Comment |
|---|---|---|
| Colonnes correctement mappées | **58/58 (100 %)** par profil | `tests/test_mapper.py`, comparé à `ground_truth/*/mapping.json` |
| Colonnes signalées « à valider » | 4 (`N°` ×2, `Avct`, `Obs.`) | confiance < 0,7 |
| Lignes aberrantes détectées | 1/1 (ESI-010 : 180 %, 950 h) | écartée, motif tracé dans `anomalies.json` |
| KPI exacts vs vérité terrain | **100 %** (81 valeurs CSEE, 96 Michelin), depuis les Excel bruts | `tests/test_kpi.py` |
| Durée d'un run (graphe) | **0,88 s** | latence LLM simulée : 0,25 s par appel |
| Durée de la commande complète | 8 à 11 s | `demo.ps1 -NoOpen` ×3, imports Python compris |
| Erreurs rattrapées par le juge | 1 par run (erreur injectée), soit un taux de rejet de 0,5 | `pilotage.cli bench` |
| Chiffres faux dans la synthèse finale | **0 sur 10 runs** (5 CSEE + 5 Michelin) | 78 chiffres vérifiés par run (CSEE) |
| Tests | **30/30 verts** | `pytest` |

Le mode `live` (API ISIMA compatible OpenAI) est câblé mais n'a **pas encore été mesuré**. Les chiffres de mapping ci-dessus viennent du mapper mock, un appariement lexical pondéré avec contrôle de type.

## Lancer (PowerShell)

```powershell
cd csee
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env          # LLM_MODE=mock par défaut (aucun réseau)

python data\generate_dataset.py --profile all --check-hash   # 2 x 5 Excel + vérité terrain
$env:PYTHONPATH = "src"
python -m pilotage.cli run --profile csee                    # un run + résumé
python -m pilotage.cli run --profile michelin
python -m pilotage.cli bench --profile csee --n 5            # 0 chiffre faux sur 5 runs ?
pytest                                                       # 30 tests

.\demo.ps1                                                   # run + ouverture des 3 pages
```

Pour passer en mode live, renseigner `LLM_BASE_URL`, `LLM_API_KEY` et `LLM_MODEL` dans `.env`, puis mettre `LLM_MODE=live` ou passer `--mode live`.

## Les pages (double-clic, `file://`, sans CDN)

- **`viz/pipeline.html`** : visualiseur façon n8n, qui rejoue `viz/latest_events.js` (copie automatique du dernier run).
  - Fichiers .xlsx qui volent vers les 5 ingestions allumées en même temps, particules sur les arêtes, bulles de messages, arête rouge de rejet du juge puis relance en vert.
  - Clic sur un nœud : rôle, entrées et sorties, extrait du prompt, journal, et tableau de mapping avec la confiance pour le mapper.
  - Lecture et pause (espace), vitesse 0,5× à 4×, timeline cliquable, profils CSEE et Michelin, plein écran.
  - Glisser-déposer d'un `runs/<id>/events.jsonl`, ou mode « Démo » simulé.
  - Ancre `#t=20&n=judge` pour sauter à un instant précis.
- **`viz/tracking.html`** : suivi du projet.
  - Comptes à rebours, jauge, Gantt avec ligne « maintenant », cartes de phase (cible vs mesuré), indicateurs clés, risques, burn-down.
  - Les cases des étapes manuelles (P2) sont mémorisées dans le navigateur ; « Exporter tracking.js » régénère le fichier.
- **`runs/<id>/synthese.html`** : les 3 synthèses validées par le juge. La vue direction tient sur un écran.

## Arborescence

```
data/generate_dataset.py     générateur reproductible (seed 42, octets identiques à chaque run)
data/raw/{csee,michelin}/    5 Excel hétérogènes par profil
data/ground_truth/<profil>/  consolidated.csv, kpis.json, mapping.json
data/schema/lot_schema.json  contrat de données (13 champs typés + règles métier)
src/pilotage/
  agents/                    planner, ingestion, mapper, validator, kpi, reporter, judge
  graph.py                   orchestration LangGraph (Send pour le parallélisme, boucle juge → reporter)
  events.py                  bus d'événements -> runs/<id>/events.jsonl + events.js + viz/latest_events.js
  llm.py                     client OpenAI-compatible + mock déterministe
  cli.py                     run / bench
tests/                       dataset, mapper, kpi, graph, judge
tools/track.py               mise à jour de viz/tracking.js en fin de phase
runs/example/                run d'exemple commité
docs/                        power_platform.md, demo_script.md
```

## Définitions des KPI (date de statut D = 11/12/2026)

- **Valeur planifiée** PV = charge prévue × fraction du temps écoulé entre le début et la fin prévus, bornée entre 0 et 1.
- **Valeur acquise** EV = charge prévue × avancement.
- **Avancement pondéré** = ΣEV / Σcharge prévue.
- **SPI** = ΣEV / ΣPV. Un lot est **à risque** si son SPI est inférieur à 0,9.
- **Tâche en retard** : non terminée et fin prévue antérieure à D.
- **Écart de charge** = charge consommée − EV.
