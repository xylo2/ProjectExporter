# Contrats d'interface — ProjectExporter (`project_exporter`)

Document de référence pour l'intégration programmatique et CLI de `ProjectExporter` (`https://github.com/xylo2/ProjectExporter`).

## 1. Installation et point d'entrée CLI
- Installation :
  - `pip install -e c:\git\ProjectExporter`
  - `pip install git+https://github.com/xylo2/ProjectExporter.git`
- Point d'entrée CLI (`export_project.py` ou console script `project-exporter`) :
  - `python export_project.py [target_dir] [-o OUTPUT] [-c CONFIG] [-m {full,code,tests,skeleton}] [-s SUBPATHS [SUBPATHS ...]] [--from-log LOG] [-i EXT] [-e GLOB] [--no-gitignore] [-v]`

## 2. API Python publique (`project_exporter`)
- `__version__: str` : version courante du paquet (`"0.1.0"`).
- `ExporterConfig(config_path: Path, logger: logging.Logger)` :
  - Charge `config.ini` (section `[export]`) et expose `output_filename`, `respect_gitignore`, `excluded_dirs`, `included_extensions`, `included_exact_names`, `excluded_patterns`, `primary_encoding`, `fallback_encoding`.
  - `build_output_filename(project_name: str) -> str` : produit `<projet>_export.txt` (ou nom dérivé).
  - `apply_cli_overrides(includes: List[str], excludes: List[str], no_gitignore: bool) -> None`.
- `ProjectExporter(root_dir: Path, config: ExporterConfig, output_file: Path, script_path: Path, logger: logging.Logger, export_mode: str = "full", include_subpaths: Optional[List[str]] = None, path_prefix: str = "", include_extras: Optional[List[str]] = None)` :
  - `export_mode` : `"full"`, `"code"`, `"tests"` ou `"skeleton"`.
  - `include_subpaths` : liste optionnelle de sous-dossiers/fichiers relatifs à exporter (prioritaire sur l'inclusion automatique des fichiers racine).
  - `include_extras` : identifiants d'extras (`"TODO.md"`, `"TODO_ALL"`, `"doc(s)/TODO_*.md"`, `"../<Frere>/doc(s)/*_interface.md"`). Passer `[]` désactive les extras et contrats frères.
  - `export() -> int` : écrit l'archive consolidée UTF-8 et retourne le nombre de fichiers exportés.
  - `estimate_tokens(text: str) -> int` et `build_manifest(entries, export_mode="full", all_files=None) -> str`.
- `extract_skeleton(ext_low: str, source: str) -> str`, `extract_paths_from_log(log_path: Path, root_dir: Optional[Path] = None) -> List[str]`, `find_sibling_interface_paths(root_dir: Path, excluded_dirs: Set[str]) -> List[Tuple[str, Path]]`, `collect_sibling_interface_docs(...) -> List[Tuple[str, str, int]]`.
- `GitignoreManager(root_dir: Path, logger: logging.Logger, enabled: bool = True)` & `GitignoreRule(pattern: str)` :
  - Évalue hiérarchiquement `.gitignore` (si `enabled=True`) et `.exportignore` (toujours actif), en remontant les dossiers ancêtres jusqu'au `.git` ou au plus haut `.exportignore` parent.

## 3. Dépôts frères compatibles
- `TestsRunner` : `https://github.com/xylo2/TestsRunner`
- `AIChromeExtension` / `WatchClipboard` : `https://github.com/xylo2/AIChromeExtension`
