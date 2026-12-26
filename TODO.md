# TODO - ProjectExporter

## Gestion et exposition des URLs du projet

- [ ] **Paramètre d'affichage en en-tête d'export** :
  - Ajouter une option CLI / configuration (ex: `--list-urls` ou `include_detected_urls: true`) permettant d'insérer automatiquement en haut de l'export généré la liste des URLs trouvées dans les fichiers du projet.
  - Extraire automatiquement les URLs présentes dans le code source, les fichiers de configuration (`requirements.txt`, `pyproject.toml`, workflows GitHub Actions, etc.) et la documentation.
- [ ] **Liste d'URLs de référence configurable** :
  - Permettre de définir une liste personnalisée d'URLs valides dans la configuration du projet (ex: dépôts internes, dépendances Git comme `xylo2/TestsRunner`, documentations officielles) afin qu'elles soient systématiquement incluses dans l'en-tête d'export, même si elles ne figurent pas encore dans les fichiers analysés.
- [ ] **Articulation en amont / en aval avec `TestsRunner`** :
  - *En amont (`ProjectExporter`)* : injecter les URLs complètes dans le contexte fourni à l'assistant afin d'éviter toute troncature ou invention de liens lors de la génération.
  - *En aval (`TestsRunner`)* : conserver l'assainissement automatique via `repair_project_urls` lors de l'exécution et de l'audit qualité (`--audit-only`) comme filet de sécurité sur les fichiers générés.
  
  
  
  Tu as tout à fait raison : dans ton export tools, les fichiers de ChromeAI (spill_detector.ts, block_grouper.ts, turn_grouper.ts, block_controls_render.ts, etc.) sont bien présents en code complet (l'export était « partiel — squelette / signatures » uniquement sur les fichiers Python de watch_clipboard, mais tout le dossier ChromeAI/src/ a été exporté en entier). => bug !!!
