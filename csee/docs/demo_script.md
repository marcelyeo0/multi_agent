# Script de démo (2 min, cible < 2 min 30)

**Préparation, avant l'entretien (5 min) :**
- `.\demo.ps1 -NoOpen` une fois, pour vérifier que tout tourne et rafraîchir `viz/latest_events.js`.
- Ouvrir 4 onglets dans cet ordre :
  1. l'explorateur sur `data\raw\csee\` ;
  2. `viz\pipeline.html` en pause à 0 s (clic sur la timeline à gauche) ;
  3. `runs\demo-csee\synthese.html` ;
  4. `viz\tracking.html`.
- Écran en 1920×1080 ou 1366×768. Dans le visualiseur, cliquer sur « Plein écran ».
- Plan B sans Python : `pipeline.html` rejoue le dernier run commité. S'il est absent, cliquer sur « Démo ».

| Temps | Écran | Ce que je dis |
|---|---|---|
| 0:00 – 0:15 | (aucun) | « Le problème : chaque responsable de lot remonte son avancement dans **son propre Excel**. Consolider prend des heures, et les chiffres de synthèse ne sont pas toujours ceux des fichiers. » |
| 0:15 – 0:35 | Explorateur `data\raw\csee` ; ouvrir `Essais_site_suivi.xlsx` puis `Planning_Essais_Usine.xlsx` | « 5 fichiers, 5 formats : en-têtes en français ou en anglais, dates FR ou ISO, avancement en %, en fraction ou en texte, titres au-dessus du tableau, cellules fusionnées. Et une ligne aberrante : 180 %. » |
| 0:35 – 1:10 | `pipeline.html`, lecture à 1× | « Le planner lance **5 workers en parallèle** : les 5 ingestions s'allument en même temps. Le mapper (LLM) propose colonne par colonne avec une confiance. » Clic sur **Mapping** : « Avct à 0,62, je le marque à valider par un humain. » « Le KPI est **100 % déterministe** : le LLM ne calcule jamais. » |
| 1:10 – 1:35 | Même page, l'arête rouge juge vers reporter apparaît | « Le reporter rédige 3 synthèses. **Le juge** extrait chaque nombre et le compare aux KPI. Ici il rattrape 65,7 % au lieu de 59,7 %, renvoie au reporter, et la relance repart en vert. 78 chiffres vérifiés, 0 faux. » |
| 1:35 – 1:55 | `synthese.html` (onglet Direction, puis Chef de projet) | « Une vue par niveau : direction en un écran (3 KPI, 3 phrases), tableau par lot pour le chef de projet, actions pour les chefs de lot. Le lot Essais site est sous le SPI 0,9. » |
| 1:55 – 2:15 | `tracking.html` | « Et ma méthode : phases, indicateurs cible contre mesuré, tests verts. » Conclusion : « **En production : Power Automate pour la collecte, ce pipeline pour la consolidation.** » |

**Questions probables :**
- *Et si le LLM se trompe de colonne ?* Le seuil de confiance envoie en validation humaine, et la mesure contre la vérité terrain donne 58/58 en mock. Le mode live (`LLM_MODE=live`, API ISIMA) passe par le même contrôle.
- *Pourquoi un juge déterministe ?* Un chiffre faux devant la direction coûte plus cher qu'une relance. Le juge est du code testé, pas un second LLM.
- *Lien avec Power Apps / Power Automate ?* Voir `docs/power_platform.md` : la saisie dans Power Apps, une liste SharePoint, une alerte si le retard dépasse 5 jours. Le pipeline prend le relais pour les fichiers hétérogènes existants.
- *Passage à l'échelle ?* Un worker par fichier, en parallèle avec LangGraph. Le coût LLM se limite à 1 appel par fichier plus 1 à 3 pour la synthèse.

**Chronométrage :** jouer la démo 3 fois de suite et noter chaque durée ici, puis dans `tracking.js` (P8) avec `python tools\track.py phase P8 --measure "Durée démo=<s>" --measure "Démos sans accroc d'affilée=3"`.

| Essai | Durée | Accroc ? |
|---|---|---|
| 1 | | |
| 2 | | |
| 3 | | |
