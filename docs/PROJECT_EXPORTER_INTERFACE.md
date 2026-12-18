# Contrats d'interface — ProjectExporter (`project_exporter`)

Document de référence pour l'intégration programmatique et CLI de `ProjectExporter` (`https://github.com/xylo2/ProjectExporter`).

## 1. Installation et point d'entrée CLI
- Installation :
  - `pip install -e c:\git\ProjectExporter`
  - `pip install git+https://github.com/xylo2/ProjectExporter.git`
- Point d'entrée CLI (`export_project.py` ou console script `project-exporter`) :
  - `python export_project.py [target_dir] [-o OUTPUT] [-c CONFIG] [-m {full,code,tests,skeleton}] [-s SUBPATHS [SUBPATHS ...]] [--from-log LOG] [-i EXT] [-e GLOB] [--no-gitignore] [--include-shared] [-v]`
  - Lorsqu'un sous-répertoire relatif au répertoire courant est ciblé (ex. `rep1/rep2`), le fichier généré par défaut reprend l'ensemble des segments (`rep1_rep2_export.txt`).

## 2. API Python publique (`project_exporter`)
- `__version__: str` : version courante du paquet (`"0.1.0"`).
- `ExporterConfig(config_path: Path, logger: logging.Logger)` :
  - Charge `config.ini` (section `[export]`) et expose `output_filename`, `respect_gitignore`, `shared_docs_dir` (défaut `c:\git\shared`), `excluded_dirs`, `included_extensions`, `included_exact_names`, `excluded_patterns`, `primary_encoding`, `fallback_encoding`.
  - `resolve_export_project_name(target_dir: Path, base_dir: Path) -> str` : produit `rep1_rep2` si `target_dir` est un sous-répertoire de `base_dir`, sinon `target_dir.name`.
  - `build_output_filename(project_name: str) -> str` : produit `<projet>_export.txt` (ou nom dérivé).
  - `apply_cli_overrides(includes: List[str], excludes: List[str], no_gitignore: bool) -> None`.
- `ProjectExporter(root_dir: Path, config: ExporterConfig, output_file: Path, script_path: Path, logger: logging.Logger, export_mode: str = "full", include_subpaths: Optional[List[str]] = None, path_prefix: str = "", include_extras: Optional[List[str]] = None, include_shared_docs: bool = False)` :
  - `export_mode` : `"full"`, `"code"`, `"tests"` ou `"skeleton"`.
  - `include_subpaths` : liste optionnelle de sous-dossiers/fichiers relatifs à exporter (prioritaire sur l'inclusion automatique des fichiers racine).
  - `include_extras` : identifiants d'extras (`"TODO.md"`, `"TODO_ALL"`, `"doc(s)/TODO_*.md"`, `"../<Frere>/doc(s)/*_interface.md"`). Passer `[]` désactive les extras et contrats frères.
  - `include_shared_docs` : lorsque `True`, embarque les fichiers `.md` situés à la racine de `config.shared_docs_dir`.
  - `export() -> int` : écrit l'archive consolidée UTF-8 et retourne le nombre de fichiers exportés.
  - `estimate_tokens(text: str) -> int` et `build_manifest(entries, export_mode="full", all_files=None) -> str`.
- `ProjectTreeWalker(root_dir, config, output_file, gitignore_mgr, export_mode, include_subpaths, format_rel_fn)` (`project_exporter.walker`) :
  - `should_exclude_dir(dir_path: Path) -> bool`, `is_base_eligible(file_path: Path) -> bool`, `is_target_file(file_path: Path) -> bool`, `collect_files() -> Tuple[List[Path], List[str]]` (parcours et filtrage en une passe).
- `extract_skeleton(ext_low: str, source: str) -> str`, `extract_paths_from_log(log_path: Path, root_dir: Optional[Path] = None) -> List[str]`, `find_sibling_interface_paths(root_dir: Path, excluded_dirs: Set[str]) -> List[Tuple[str, Path]]`, `collect_sibling_interface_docs(...) -> List[Tuple[str, str, int]]`, `collect_shared_markdown_docs(...) -> List[Tuple[str, str, int]]`.
- `GitignoreManager(root_dir: Path, logger: logging.Logger, enabled: bool = True)` & `GitignoreRule(pattern: str)` :
  - Évalue hiérarchiquement `.gitignore` (si `enabled=True`) et `.exportignore` (toujours actif), en remontant les dossiers ancêtres jusqu'au `.git` ou au plus haut `.exportignore` parent.

## 3. Dépôts frères compatibles
- `TestsRunner` : `https://github.com/xylo2/TestsRunner`
- `AIChromeExtension` / `WatchClipboard` : `https://github.com/xylo2/AIChromeExtension`
