# Mini-chaîne Power Platform (P2, à faire à la main)

Objectif : montrer en entretien la **collecte** côté outils Microsoft (Power Apps + SharePoint + Power Automate), le pipeline Python se chargeant de la **consolidation**. Compter 3–4 h. Coche chaque étape dans `viz/tracking.html` (carte P2), puis clique sur « Exporter tracking.js ».

Prérequis : un compte Microsoft 365 avec Power Apps et Power Automate (licence étudiante ou essai développeur gratuit : *Microsoft 365 Developer Program* / *Power Apps Developer Plan*).

## 1. Liste SharePoint « Avancement lots » (≈ 30 min)

1. Sur un site SharePoint (ou « Mon site »), **Nouveau → Liste → Liste vide**, nom `Avancement lots`.
2. Colonnes à créer (reprennent `data/schema/lot_schema.json`) :

| Colonne | Type SharePoint | Remarque |
|---|---|---|
| Titre (existante) | Ligne de texte | renommer en **Tâche** |
| IdTache | Ligne de texte | ex. `ESI-001` |
| Lot | Choix | Installation, Essais usine, Essais site, Mise en service, Documentation |
| Responsable | Personne ou Ligne de texte | |
| DateDebutPrevue | Date | |
| DateFinPrevue | Date | |
| DateFinReelle | Date | facultative |
| AvancementPct | Nombre | min 0, max 100 |
| ChargePrevueH | Nombre | |
| ChargeConsommeeH | Nombre | |
| Statut | Choix | À faire, En cours, Terminé, Bloqué |
| Commentaire | Plusieurs lignes de texte | |

3. Importer 5 à 10 lignes depuis `data/ground_truth/csee/consolidated.csv` (copier-coller en mode « Modifier sous forme de grille »). Mettre **au moins une tâche non terminée dont la fin prévue est dépassée de plus de 5 jours** (ex. `ESI-001`).

## 2. Formulaire Power Apps de saisie d'avancement (≈ 1 h)

1. Dans la liste : **Intégrer → Power Apps → Créer une application** (application canevas générée automatiquement), ou make.powerapps.com → **Créer → À partir de SharePoint**.
2. Écran de parcours : galerie filtrée sur le lot de l'utilisateur. Exemple de filtre :
   `Filter('Avancement lots', Lot.Value = drpLot.Selected.Value)`
3. Écran de modification : ne garder que **AvancementPct, ChargeConsommeeH, Statut, DateFinReelle, Commentaire** (le reste en lecture seule).
4. Contrôles utiles :
   - curseur (Slider) 0–100 pas de 5 pour l'avancement ;
   - règle : si `Statut = "Terminé"` alors avancement forcé à 100 et date de fin réelle obligatoire (propriété `Required` de la carte : `drpStatut.Selected.Value = "Terminé"`).
5. **Enregistrer** puis **Publier**. Tester une saisie sur téléphone si possible (application Power Apps).

## 3. Flux Power Automate « Alerte retard > 5 j » (≈ 1 h)

Deux variantes ; la première suffit pour la démo.

**A. Flux planifié (recommandé)**
1. make.powerautomate.com → **Créer → Flux de cloud planifié**, tous les jours à 8 h.
2. Action **SharePoint – Obtenir les éléments** sur `Avancement lots`, avec la *requête de filtre OData* :
   `Statut ne 'Terminé' and DateFinPrevue lt '@{addDays(utcNow(), -5, 'yyyy-MM-dd')}'`
3. **Appliquer à chacun** → **Office 365 Outlook – Envoyer un e-mail (V2)** (ou **Teams – Publier un message**) :
   - Objet : `Retard > 5 j : @{items('Appliquer_à_chacun')?['IdTache']} – @{items('Appliquer_à_chacun')?['Title']}`
   - Corps : lot, responsable, date de fin prévue, avancement, nombre de jours de retard
     `@{div(sub(ticks(utcNow()), ticks(items('Appliquer_à_chacun')?['DateFinPrevue'])), 864000000000)}`.
4. **Tester → Manuellement** et vérifier la réception de l'alerte.

**B. Flux déclenché à la modification**
Déclencheur **Lorsqu'un élément est créé ou modifié**, condition identique, même action d'envoi.

## 4. Capture vidéo de 30 s (≈ 30 min)

Enchaînement à filmer (Win + Alt + R avec la Xbox Game Bar, ou Clipchamp) :
1. (0–10 s) saisie d'un avancement dans l'application Power Apps ;
2. (10–20 s) la ligne mise à jour dans la liste SharePoint ;
3. (20–30 s) exécution du flux et e-mail/Teams d'alerte reçu.

Enregistrer sous `docs/power_platform_demo.mp4` (non commité si > 10 Mo).

## Message pour l'entretien

« En production, la **collecte** se fait dans Power Apps et les alertes partent de Power Automate ; mon pipeline prend le relais pour **consolider** des sources hétérogènes, calculer les KPI de façon déterministe et produire une synthèse par niveau de management, contrôlée par un agent juge. »

Pont technique possible : un flux Power Automate qui exporte la liste en `.xlsx` dans un dossier OneDrive lu par le pipeline (`data/raw/`).
