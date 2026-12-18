# ProjectExporter (`project_exporter`)

[![CI][ci-badge]][ci-url]
[![License: GPL v3][lic-badge]](LICENSE)

Moteur Python autonome (zéro dépendance externe à l'exécution) permettant de consolider l'arborescence d'un projet en un fichier texte structuré et annoté en tokens pour les assistants IA.

## Fonctionnalités

- **4 périmètres d'export** : `full` (code + tests), `code` (applicatif uniquement), `tests` (suites de tests uniquement) et `skeleton` (imports et signatures Python / JavaScript / TypeScript).
- **Filtrage hiérarchique `.gitignore` & `.exportignore`** : support complet des règles imbriquées par sous-dossier, négations (`!`), classes de caractères (`[...]`), motifs glob (`**`) et remontée jusqu'à la racine du dépôt (`.git` ou `.exportignore` parent) lors de l'export d'un sous-répertoire.
- **Nommage automatique des sous-répertoires** : l'export d'un chemin relatif imbriqué (ex. `rep1/rep2`) génère automatiquement `rep1_rep2_export.txt` dans le répertoire courant.
- **Contexte inter-projets et documents partagés** : inclusion optionnelle des fichiers `TODO.md` / `doc(s)/TODO_*.md`, découverte automatique des contrats `doc(s)/*_interface.md` des dépôts frères, et option `--include-shared` pour embarquer les `.md` situés à la racine de `shared_docs_dir` (`c:\git\shared` par défaut dans `config.ini`).
- **Manifeste chiffré** : en-tête récapitulant le nombre de fichiers, lignes, tokens estimés (`~4 car./tok`), alertes de taille (`[>75l]`, `[>250l ⚠️]`) et arborescence omise.

## Installation

- Installation locale en mode éditable (ou depuis GitHub) :
  - `pip install -e ".[dev]"`
  - `pip install git+https://github.com/xylo2/ProjectExporter.git`

## Utilisation CLI

- Export complet du répertoire courant :
  - `python export_project.py .`
- Export d'un sous-répertoire (génère `rep1_rep2_export.txt`) avec documents partagés :
  - `python export_project.py rep1/rep2 --include-shared`
- Export ciblé avec options :
  - `python export_project.py /chemin/projet -o export.txt -s src tests -i py,md -e "*.bak" --no-gitignore -v`

## Documentation & dépôts frères

- [`docs/PROJECT_EXPORTER_INTERFACE.md`](docs/PROJECT_EXPORTER_INTERFACE.md) : contrat d'interface Python et CLI.
- Dépôt distant : `https://github.com/xylo2/ProjectExporter`
- Outils associés : `https://github.com/xylo2/TestsRunner` et `https://github.com/xylo2/AIChromeExtension`.

## Tests

- `python tools/run_tests_clip.py --no-clipboard`

[ci-badge]: https://github.com/xylo2/ProjectExporter/actions/workflows/ci.yml/badge.svg
[ci-url]: https://github.com/xylo2/ProjectExporter/actions/workflows/ci.yml
[lic-badge]: https://img.shields.io/badge/License-GPLv3-blue.svg
