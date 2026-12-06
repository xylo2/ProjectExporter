# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Extraction des signatures et contrats d'interface frères."""

import ast
from pathlib import Path
import re
from typing import Callable, List, Optional, Set, Tuple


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
    out: List[str] = [ln.rstrip() for ln in source.splitlines() if sig_re.match(ln)]
    return "\n".join(out) if out else source


def extract_skeleton(ext_low: str, source: str) -> str:
    """Sélectionne l'extracteur de squelette selon l'extension du fichier."""
    if ext_low == ".py":
        return _extract_python_skeleton(source)
    if ext_low == ".js":
        return _extract_js_skeleton(source)
    return source
def find_sibling_interface_paths(
    root_dir: Path,
    excluded_dirs: Set[str],
) -> List[Tuple[str, Path]]:
    """Retourne la liste triée (identifiant_relatif, chemin_absolu) des contrats frères."""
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
                for md_file in sorted(doc_dir.iterdir(), key=lambda p: p.name.lower()):
                    if md_file.is_file() and md_file.name.lower().endswith("_interface.md"):
                        found.append((f"../{sibling.name}/{doc_folder_name}/{md_file.name}", md_file))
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
    for raw_id, md_file in find_sibling_interface_paths(root_dir, excluded_dirs):
        if allowed_ids is not None and raw_id not in allowed_ids:
            continue
        rel_label: str = format_rel_fn(raw_id)
        normalized: str = read_raw_fn(md_file).rstrip() + "\n"
        collected.append((rel_label, normalized, len(normalized.splitlines())))
    return collected
