// Données du suivi de projet, lues par tracking.html via <script src="tracking.js">.
// Mis à jour par tools/track.py à la fin de chaque phase.
// Statuts phase : todo | in_progress | done | at_risk.
// Indicateurs : target (cible) vs measured (null tant que non mesuré — jamais inventé).
window.TRACKING = {
  "project": "Copilote multi-agent — pilotage des lots projets",
  "branch": "csee-pilotage-lots",
  "repo": "https://github.com/marcelyeo0/multi_agent",
  "updated_at": "2026-12-11T11:21:25+01:00",
  "deadlines": [
    {
      "label": "Michelin — digitalisation",
      "at": "2026-12-14T09:00:00+01:00"
    },
    {
      "label": "CSEE Riom",
      "at": "2026-12-15T16:00:00+01:00"
    }
  ],
  "demo_freeze": "2026-12-13T22:00:00+01:00",
  "phases": [
    {
      "id": "P0",
      "title": "Cadrage",
      "when": "ven. matin (1 h)",
      "start": "2026-12-11T09:30:00+01:00",
      "end": "2026-12-11T10:30:00+01:00",
      "status": "done",
      "actions": [
        {
          "label": "Branche csee-pilotage-lots",
          "done": true
        },
        {
          "label": "Arborescence csee/",
          "done": true
        },
        {
          "label": "lot_schema.json",
          "done": true
        },
        {
          "label": "README squelette",
          "done": true
        },
        {
          "label": ".env.example",
          "done": true
        }
      ],
      "indicators": [
        {
          "label": "Branche créée",
          "target": 1,
          "measured": 1,
          "unit": "bool",
          "status": "met"
        },
        {
          "label": "Champs typés dans le schéma",
          "target": 10,
          "measured": 13,
          "unit": "champs",
          "status": "met"
        }
      ],
      "note": "13 champs typés (12 demandés + id_tache), 5 règles métier. README racine converti UTF-16 → UTF-8 (contenu conservé). P1 : id_lot passe d'enum à pattern ^[A-Z]{3}$ pour le profil michelin.",
      "commit": "1640d04",
      "finished_at": "2026-12-11T09:36:00+01:00"
    },
    {
      "id": "P1",
      "title": "Jeu de données synthétique",
      "when": "ven. (2 h)",
      "start": "2026-12-11T10:30:00+01:00",
      "end": "2026-12-11T12:30:00+01:00",
      "status": "done",
      "actions": [
        {
          "label": "generate_dataset.py (seed fixe)",
          "done": true
        },
        {
          "label": "5 fichiers .xlsx avec pièges (colonnes, dates FR/ISO, %/fraction, onglets, en-tête décalé, fusion, 1 aberrante)",
          "done": true
        },
        {
          "label": "Profil michelin (vocabulaire atelier)",
          "done": true
        },
        {
          "label": "Vérité terrain consolidated.csv + kpis.json",
          "done": true
        }
      ],
      "indicators": [
        {
          "label": "Fichiers .xlsx",
          "target": 5,
          "measured": 5,
          "unit": "fichiers",
          "status": "met"
        },
        {
          "label": "Tâches au total",
          "target": 40,
          "measured": 45,
          "unit": "tâches",
          "status": "met"
        },
        {
          "label": "Vérité terrain écrite",
          "target": 1,
          "measured": 1,
          "unit": "bool",
          "status": "met"
        },
        {
          "label": "Génération reproductible (même hash ×2)",
          "target": 1,
          "measured": 1,
          "unit": "bool",
          "status": "met"
        }
      ],
      "note": "45 tâches + 1 ligne aberrante (ESI-010 : 180 %, 950 h) par profil. Pièges : en-têtes FR/EN/abrégés, dates FR/ISO/Excel, % entier / fraction / texte « 45 % », 3 onglets, en-tête ligne 3-4, en-tête 2 lignes fusionné, responsables fusionnés, ligne TOTAL. Vérité terrain : lot ESI à risque (SPI 0,70), 2 tâches en retard. pytest tests/test_dataset.py : 4/4.",
      "commit": "55e9d85",
      "finished_at": "2026-12-11T09:43:18+01:00"
    },
    {
      "id": "P2",
      "title": "Mini-chaîne Power Platform (manuelle)",
      "when": "ven. aprem / sam. matin (3–4 h)",
      "start": "2026-12-11T14:00:00+01:00",
      "end": "2026-12-12T12:00:00+01:00",
      "status": "todo",
      "manual": true,
      "actions": [
        {
          "label": "Formulaire Power Apps de saisie d'avancement",
          "done": false
        },
        {
          "label": "Liste SharePoint",
          "done": false
        },
        {
          "label": "Flux Power Automate : alerte si retard > 5 j",
          "done": false
        },
        {
          "label": "Capture vidéo 30 s",
          "done": false
        }
      ],
      "indicators": [
        {
          "label": "Checklist présente",
          "target": 1,
          "measured": 1,
          "unit": "bool",
          "status": "met"
        }
      ],
      "note": "Checklist et pas-à-pas dans docs/power_platform.md. À faire à la main : cocher les cases dans tracking.html puis « Exporter tracking.js ».",
      "commit": null
    },
    {
      "id": "P3",
      "title": "Ingestion + mapping",
      "when": "sam.",
      "start": "2026-12-12T09:00:00+01:00",
      "end": "2026-12-12T13:00:00+01:00",
      "status": "done",
      "actions": [
        {
          "label": "ingestion.py : détection onglet + ligne d'en-tête",
          "done": true
        },
        {
          "label": "mapper.py : mapping JSON + confiance (< 0,7 → à valider)",
          "done": true
        },
        {
          "label": "validator.py : normalisation dates / pourcentages",
          "done": true
        }
      ],
      "indicators": [
        {
          "label": "Colonnes correctement mappées",
          "target": 95,
          "measured": 100,
          "unit": "%",
          "status": "met"
        },
        {
          "label": "Crashs sur 5 fichiers",
          "target": 0,
          "measured": 0,
          "unit": "crash",
          "status": "met",
          "lower_is_better": true
        },
        {
          "label": "Ligne aberrante détectée",
          "target": 1,
          "measured": 1,
          "unit": "bool",
          "status": "met"
        }
      ],
      "note": "Mapping 58/58 colonnes (100 %) sur chaque profil, en mode mock (appariement lexical pondéré + contrôle de type). Mode live (LLM ISIMA) non mesuré à ce stade. 4 colonnes abrégées signalées « à valider » (N°, Avct, Obs.). Ligne aberrante ESI-010 écartée (180 %, 950 h > 3 x 40 h). Consolidation = vérité terrain, 0 cellule différente. pytest : 11/11.",
      "commit": "5b956fa",
      "finished_at": "2026-12-11T09:47:03+01:00"
    },
    {
      "id": "P4",
      "title": "Worker KPI",
      "when": "sam.",
      "start": "2026-12-12T14:00:00+01:00",
      "end": "2026-12-12T17:00:00+01:00",
      "status": "done",
      "actions": [
        {
          "label": "Avancement pondéré par la charge (global + par lot)",
          "done": true
        },
        {
          "label": "Tâches en retard",
          "done": true
        },
        {
          "label": "SPI (EV / PV) et lots à risque (SPI < 0,9)",
          "done": true
        },
        {
          "label": "Écart de charge",
          "done": true
        }
      ],
      "indicators": [
        {
          "label": "KPI égaux à kpis.json",
          "target": 100,
          "measured": 100,
          "unit": "%",
          "status": "met"
        },
        {
          "label": "pytest tests/test_kpi.py vert",
          "target": 1,
          "measured": 1,
          "unit": "bool",
          "status": "met"
        }
      ],
      "note": "KPI identiques à kpis.json sur les 2 profils, depuis la vérité terrain ET de bout en bout depuis les Excel (comparaison récursive de toutes les valeurs). CSEE : avancement pondéré 59,7 %, SPI 0,95, lot ESI à risque (SPI 0,70), 2 tâches en retard, écart de charge +142 h. pytest test_kpi.py : 5/5 ; suite : 16/16.",
      "commit": "dde6068",
      "finished_at": "2026-12-11T09:48:02+01:00"
    },
    {
      "id": "P5",
      "title": "Orchestration LangGraph",
      "when": "sam. soir / dim. matin",
      "start": "2026-12-12T18:00:00+01:00",
      "end": "2026-12-13T11:00:00+01:00",
      "status": "done",
      "actions": [
        {
          "label": "graph.py : planner → workers ∥ → consolidation → KPI → reporter → juge",
          "done": true
        },
        {
          "label": "events.py : événements horodatés + durée",
          "done": true
        },
        {
          "label": "Copie auto vers viz/latest_events.js",
          "done": true
        },
        {
          "label": "Résumé CLI",
          "done": true
        }
      ],
      "indicators": [
        {
          "label": "Durée run mock",
          "target": 30,
          "measured": 0.88,
          "unit": "s",
          "status": "met",
          "lower_is_better": true
        },
        {
          "label": "Agents avec ≥ 1 événement",
          "target": 100,
          "measured": 100,
          "unit": "%",
          "status": "met"
        },
        {
          "label": "Résumé CLI affiché",
          "target": 1,
          "measured": 1,
          "unit": "bool",
          "status": "met"
        }
      ],
      "note": "Run complet mock en 0,88 s (latence LLM simulée 0,25 s/appel). 9/9 agents émettent des événements (81 événements, 8 types). Les 5 workers démarrent dans la même milliseconde (Send LangGraph) : les 5 mappers se chevauchent. Run d'exemple commité dans runs/example/. Reporter et juge livrés avec le graphe (validés en P6). pytest : 30/30.",
      "commit": "a966295",
      "finished_at": "2026-12-11T09:53:06+01:00"
    },
    {
      "id": "P6",
      "title": "Reporter + juge",
      "when": "dim.",
      "start": "2026-12-13T09:00:00+01:00",
      "end": "2026-12-13T13:00:00+01:00",
      "status": "done",
      "actions": [
        {
          "label": "3 synthèses : direction, chef de projet, chef de lot",
          "done": true
        },
        {
          "label": "Juge : extraction des nombres, tolérance 0,5 pt, 2 relances max",
          "done": true
        },
        {
          "label": "Mock : 1 erreur injectée au 1er essai",
          "done": true
        }
      ],
      "indicators": [
        {
          "label": "Chiffres faux en synthèse finale (5 runs)",
          "target": 0,
          "measured": 0,
          "unit": "erreurs",
          "status": "met",
          "lower_is_better": true
        },
        {
          "label": "Taux de rejet du juge loggé",
          "target": 1,
          "measured": 1,
          "unit": "bool",
          "status": "met"
        }
      ],
      "note": "Bench 5 runs × 2 profils : 0 chiffre faux en synthèse finale, taux de rejet du juge 0,5 (1 rejet sur 2 essais : l'erreur injectée, ex. 65,7 % au lieu de 59,7 %, est rattrapée à chaque run). 78 chiffres vérifiés par run (CSEE). Repli sur gabarit déterministe testé après 2 relances. Juge déterministe : tolérance 0,5 pt (% et h), 0,005 (SPI), exact (comptes, jours). pytest : 30/30.",
      "commit": "1e4d9c5",
      "finished_at": "2026-12-11T09:53:15+01:00"
    },
    {
      "id": "P7",
      "title": "Restitution",
      "when": "dim. aprem",
      "start": "2026-12-13T14:00:00+01:00",
      "end": "2026-12-13T18:00:00+01:00",
      "status": "done",
      "actions": [
        {
          "label": "Synthèses HTML/Markdown dans runs/<id>/",
          "done": true
        },
        {
          "label": "viz/pipeline.html finalisé",
          "done": true
        },
        {
          "label": "viz/tracking.html finalisé",
          "done": true
        }
      ],
      "indicators": [
        {
          "label": "Erreurs console en file://",
          "target": 0,
          "measured": 0,
          "unit": "erreurs",
          "status": "met",
          "lower_is_better": true
        },
        {
          "label": "Vue direction tient en un écran",
          "target": 1,
          "measured": 1,
          "unit": "bool",
          "status": "met"
        }
      ],
      "note": "Contrôle par Edge headless (--enable-logging), méthode validée sur une page témoin qui remonte bien ses 2 erreurs. 0 erreur sur pipeline.html (début, saut à 20 s avec panneau juge, mode démo sans latest_events.js), tracking.html et runs/example/synthese.html. Vue direction capturée à 1366×768 : tient sur un écran sans défilement. Animations sur requestAnimationFrame et prefers-reduced-motion respecté.",
      "commit": "359fb47",
      "finished_at": "2026-12-11T11:19:17+01:00"
    },
    {
      "id": "P8",
      "title": "Démo + README",
      "when": "dim. soir",
      "start": "2026-12-13T18:00:00+01:00",
      "end": "2026-12-13T22:00:00+01:00",
      "status": "in_progress",
      "actions": [
        {
          "label": "README : pitch, mermaid, chiffres mesurés, PowerShell",
          "done": true
        },
        {
          "label": "docs/demo_script.md (2 min)",
          "done": true
        },
        {
          "label": "Démo jouée 3 fois",
          "done": false
        }
      ],
      "indicators": [
        {
          "label": "Démos sans accroc d'affilée",
          "target": 3,
          "measured": null,
          "unit": "démos",
          "status": "pending"
        },
        {
          "label": "Durée démo",
          "target": 150,
          "measured": null,
          "unit": "s",
          "status": "pending",
          "lower_is_better": true
        }
      ],
      "note": "README (pitch, mermaid, chiffres mesurés, PowerShell) et docs/demo_script.md écrits. Répétition automatique : .\\demo.ps1 -NoOpen 3 fois de suite, 3/3 sans erreur (8 à 11 s, imports compris). La démo orale reste à jouer et à chronométrer par toi : les indicateurs P8 restent « non mesurés » jusque-là.",
      "commit": null,
      "started_at": "2026-12-11T11:21:25+01:00"
    }
  ],
  "key_metrics": {
    "mapping_pct": 100,
    "kpi_exact_pct": 100,
    "run_duration_s": 0.88,
    "judge_catches": 1,
    "tests_passed": 30,
    "tests_total": 30
  }
};
