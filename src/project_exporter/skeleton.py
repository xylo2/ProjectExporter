# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Extraction des signatures, contrats d'interface frères et chemins de logs."""

import ast
import os
from pathlib import Path
import re
from typing import Callable, Dict, List, Optional, Set, Tuple

_ANSI_RE: re.Pattern[str] = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_LOG_PATH_RE: re.Pattern[str] = re.compile(
    r"(?:^|[\s\-*•:\[\('\",;|])"
    r"([A-Za-z0-9_.\-/\\]+\.[A-Za-z][A-Za-z0-9_]{0,9})"
    r"(?:::[A-Za-z0-9_.]+|:\d+)?"
)
_SKIP_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "node_modules",
    ".watch_clipboard",
}


def _extract_python_skeleton(source: str) -> str:
    """Extrait les imports et signatures de classes/fonctions d'un source Python."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return source
    lines: List[str] = source.splitlines()
    out: List[str] = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            out.append(lines[node.lineno - 1])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append(lines[node.lineno - 1] + " ...")
        elif isinstance(node, ast.ClassDef):
            out.append(lines[node.lineno - 1])
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out.append(lines[item.lineno - 1] + " ...")
    return "\n".join(out) if out else source


def _extract_js_skeleton(source: str) -> str:
    """Extrait les déclarations de classes, fonctions et constantes d'un source JS."""
    sig_re = re.compile(
        r"^\s*(?:export\s+)?(?:class\s+\w+|async\s+\w+\s*\(|"
        r"(?:const|let|var)\s+\w+\s*=|\w+\s*\([^;]*\)\s*\{)"
    )
    out: List[str] = [
        ln.rstrip() for ln in source.splitlines() if sig_re.match(ln)
    ]
    return "\n".join(out) if out else source


def extract_skeleton(ext_low: str, source: str) -> str:
    """Sélectionne l'extracteur de squelette selon l'extension du fichier."""
    if ext_low == ".py":
        return _extract_python_skeleton(source)
    if ext_low == ".js":
        return _extract_js_skeleton(source)
    return source
def _index_root_files(resolved_root: Path) -> Dict[str, List[str]]:
    """Indexe les fichiers du projet par nom de base en minuscules."""
    index: Dict[str, List[str]] = {}
    for curr_root, dirs, files in os.walk(resolved_root):
        kept: List[str] = []
        for name in sorted(dirs):
            if name not in _SKIP_DIRS:
                kept.append(name)
        dirs[:] = kept
        curr_path: Path = Path(curr_root)
        for fname in sorted(files):
            rel: str = (curr_path / fname).relative_to(resolved_root).as_posix()
            index.setdefault(fname.lower(), []).append(rel)
    return index


def _resolve_log_candidate(
    raw_rel: str,
    resolved_root: Optional[Path],
    name_index: Dict[str, List[str]],
) -> Optional[str]:
    """Résout un chemin relatif extrait d'un log contre le dossier cible."""
    sep_back: str = chr(92)
    rel: str = raw_rel.replace(sep_back, "/").lstrip("./")
    if resolved_root is None:
        return rel if "/" in rel else None
    if (resolved_root / rel).is_file():
        return rel
    src_candidate: Path = resolved_root / "src" / rel
    if src_candidate.is_file():
        return f"src/{rel}"
    base_low: str = Path(rel).name.lower()
    rel_low: str = rel.lower()
    for indexed in name_index.get(base_low, []):
        idx_low: str = indexed.lower()
        if idx_low == rel_low or idx_low.endswith(f"/{rel_low}"):
            return indexed
    return rel if "/" in rel else None


def extract_paths_from_log(
    log_path: Path,
    root_dir: Optional[Path] = None,
) -> List[str]:
    """Extrait et résout les chemins de fichiers uniques cités dans un log."""
    raw_text: str = log_path.read_text(encoding="utf-8", errors="replace")
    clean_text: str = _ANSI_RE.sub("", raw_text)
    resolved_root: Optional[Path] = (
        root_dir.resolve() if root_dir is not None else None
    )
    name_index: Dict[str, List[str]] = (
        _index_root_files(resolved_root) if resolved_root is not None else {}
    )
    found: List[str] = []
    seen: Set[str] = set()
    for line in clean_text.splitlines():
        for match in _LOG_PATH_RE.finditer(line):
            resolved_rel: Optional[str] = _resolve_log_candidate(
                match.group(1),
                resolved_root,
                name_index,
            )
            if resolved_rel and resolved_rel not in seen:
                seen.add(resolved_rel)
                found.append(resolved_rel)
    return found


def find_sibling_interface_paths(
    root_dir: Path,
    excluded_dirs: Set[str],
) -> List[Tuple[str, Path]]:
    """Retourne la liste triée (identifiant, chemin) des contrats frères."""
    parent_root: Path = root_dir.parent
    if not parent_root.is_dir() or parent_root == root_dir:
        return []
    found: List[Tuple[str, Path]] = []
    try:
        siblings = sorted(parent_root.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return []
    for sibling in siblings:
        try:
            if not sibling.is_dir() or sibling.resolve() == root_dir:
                continue
            if sibling.name in excluded_dirs or sibling.name.startswith("."):
                continue
            for doc_folder_name in ("doc", "docs"):
                doc_dir: Path = sibling / doc_folder_name
                if not doc_dir.is_dir():
                    continue
                for md_file in sorted(
                    doc_dir.iterdir(), key=lambda p: p.name.lower()
                ):
                    if md_file.is_file() and md_file.name.lower().endswith(
                        "_interface.md"
                    ):
                        rel_id: str = (
                            f"../{sibling.name}/{doc_folder_name}/{md_file.name}"
                        )
                        found.append((rel_id, md_file))
        except OSError:
            continue
    return found


def collect_sibling_interface_docs(
    root_dir: Path,
    excluded_dirs: Set[str],
    format_rel_fn: Callable[[str], str],
    read_raw_fn: Callable[[Path], str],
    allowed_ids: Optional[Set[str]] = None,
) -> List[Tuple[str, str, int]]:
    """Collecte les contrats doc(s)/*_interface.md filtrés des projets frères."""
    collected: List[Tuple[str, str, int]] = []
    for raw_id, md_file in find_sibling_interface_paths(
        root_dir, excluded_dirs
    ):
        if allowed_ids is not None and raw_id not in allowed_ids:
            continue
        rel_label: str = format_rel_fn(raw_id)
        normalized: str = read_raw_fn(md_file).rstrip() + "\n"
        collected.append((rel_label, normalized, len(normalized.splitlines())))
    return collected
