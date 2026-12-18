# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Collecte des fichiers TODO et documents partagés en complément d'export."""

import os
from pathlib import Path
from typing import Callable, List, Optional, Set, Tuple


def _append_todo_entry(
    file_path: Path,
    rel_posix: str,
    seen_rel: Set[str],
    collected: List[Tuple[str, str, int]],
    format_rel_fn: Callable[[str], str],
    read_raw_fn: Callable[[Path], str],
) -> None:
    """Lit et ajoute un fichier TODO validé dans la liste des extras."""
    seen_rel.add(rel_posix.lower())
    rel_label: str = format_rel_fn(rel_posix)
    normalized: str = read_raw_fn(file_path).rstrip() + "\n"
    collected.append((rel_label, normalized, len(normalized.splitlines())))


def _collect_root_todo(
    root_dir: Path,
    include_extras: Set[str],
    want_all: bool,
    seen_rel: Set[str],
    collected: List[Tuple[str, str, int]],
    format_rel_fn: Callable[[str], str],
    read_raw_fn: Callable[[Path], str],
) -> None:
    """Collecte le fichier TODO éventuel situé à la racine du projet."""
    for cand_name in ("TODO.md", "todo.md", "Todo.md"):
        todo_file: Path = root_dir / cand_name
        is_selected: bool = want_all or cand_name in include_extras
        if todo_file.is_file() and is_selected:
            _append_todo_entry(
                todo_file,
                todo_file.name,
                seen_rel,
                collected,
                format_rel_fn,
                read_raw_fn,
            )
            return


def _collect_subdir_todos(
    root_dir: Path,
    include_extras: Set[str],
    want_all: bool,
    seen_rel: Set[str],
    collected: List[Tuple[str, str, int]],
    format_rel_fn: Callable[[str], str],
    read_raw_fn: Callable[[Path], str],
) -> None:
    """Collecte les fichiers doc(s)/TODO_*.md sélectionnés."""
    for sub_name in ("docs", "doc"):
        sub_dir: Path = root_dir / sub_name
        if not sub_dir.is_dir():
            continue
        for md_file in sorted(sub_dir.iterdir(), key=lambda p: p.name.lower()):
            low: str = md_file.name.lower()
            rel_posix: str = f"{sub_name}/{md_file.name}"
            is_todo_md: bool = (
                md_file.is_file()
                and low.startswith("todo_")
                and low.endswith(".md")
            )
            is_selected: bool = want_all or rel_posix in include_extras
            if is_todo_md and rel_posix.lower() not in seen_rel and is_selected:
                _append_todo_entry(
                    md_file,
                    rel_posix,
                    seen_rel,
                    collected,
                    format_rel_fn,
                    read_raw_fn,
                )
def collect_todo_extras(
    root_dir: Path,
    include_extras: Optional[Set[str]],
    format_rel_fn: Callable[[str], str],
    read_raw_fn: Callable[[Path], str],
) -> List[Tuple[str, str, int]]:
    """Ajoute TODO.md et doc(s)/TODO_*.md du projet actif si sélectionnés."""
    if not include_extras:
        return []
    want_all: bool = (
        "TODO_ALL" in include_extras or "TODO.md" in include_extras
    )
    collected: List[Tuple[str, str, int]] = []
    seen_rel: Set[str] = set()
    _collect_root_todo(
        root_dir,
        include_extras,
        want_all,
        seen_rel,
        collected,
        format_rel_fn,
        read_raw_fn,
    )
    _collect_subdir_todos(
        root_dir,
        include_extras,
        want_all,
        seen_rel,
        collected,
        format_rel_fn,
        read_raw_fn,
    )
    return collected


def collect_shared_markdown_docs(
    root_dir: Path,
    shared_docs_dir: str,
    format_rel_fn: Callable[[str], str],
    read_raw_fn: Callable[[Path], str],
) -> List[Tuple[str, str, int]]:
    """Collecte les fichiers .md à la racine du dossier partagé configuré."""
    raw_dir: str = (shared_docs_dir or "").strip()
    if not raw_dir:
        return []
    resolved_shared: Path = Path(os.path.realpath(raw_dir))
    if not resolved_shared.is_dir():
        return []
    resolved_root: Path = Path(os.path.realpath(str(root_dir)))
    collected: List[Tuple[str, str, int]] = []
    for item in sorted(resolved_shared.iterdir(), key=lambda p: p.name.lower()):
        if not item.is_file() or item.suffix.lower() != ".md":
            continue
        real_item: Path = Path(os.path.realpath(str(item)))
        if not real_item.is_file():
            continue
        rel_str: str = os.path.relpath(str(real_item), str(resolved_root))
        rel_posix: str = rel_str.replace(os.sep, "/")
        rel_label: str = format_rel_fn(rel_posix)
        normalized: str = read_raw_fn(real_item).rstrip() + "\n"
        collected.append((rel_label, normalized, len(normalized.splitlines())))
    return collected
