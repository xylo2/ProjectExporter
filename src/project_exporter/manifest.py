# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Normalisation des chemins, filtres, estimation de tokens et manifeste."""

import fnmatch
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

MODE_LABELS: Dict[str, str] = {
    "full": "COMPLET (code + tests)",
    "code": "PARTIEL — CODE UNIQUEMENT (sans tests)",
    "tests": "PARTIEL — TESTS UNIQUEMENT",
    "skeleton": "PARTIEL — SQUELETTE / SIGNATURES",
}


def normalize_subpaths(raw_subpaths: Optional[List[str]]) -> List[str]:
    """Normalise une liste de sous-chemins relatifs en format POSIX."""
    sep_back: str = chr(92)
    result: List[str] = []
    for raw in raw_subpaths or []:
        cleaned: str = raw.strip().replace(sep_back, "/").strip("/")
        if cleaned:
            result.append(cleaned)
    return result


def normalize_extras(raw_extras: Optional[List[str]]) -> Optional[Set[str]]:
    """Normalise l'ensemble des identifiants d'extras demandés."""
    if raw_extras is None:
        return None
    sep_back: str = chr(92)
    result: Set[str] = set()
    for raw in raw_extras:
        cleaned: str = str(raw).strip().replace(sep_back, "/")
        if cleaned:
            result.add(cleaned)
    return result


def is_test_rel_path(rel_posix: str) -> bool:
    """Indique si un chemin relatif correspond à un test."""
    parts: List[str] = []
    for segment in rel_posix.replace(chr(92), "/").split("/"):
        if segment:
            parts.append(segment.lower())
    for folder in parts[:-1]:
        if folder in ("tests", "test", "__tests__"):
            return True
    fname: str = parts[-1] if parts else ""
    suffixes: Tuple[str, ...] = (
        "_test.py",
        ".test.js",
        ".spec.js",
        ".test.ts",
        ".spec.ts",
    )
    return fname.startswith("test_") or fname.endswith(suffixes)


def matches_exclusion_pattern(
    rel_posix_low: str,
    file_path: Path,
    excluded_patterns: Set[str],
) -> bool:
    """Vérifie si le fichier correspond aux motifs d'exclusion."""
    name_low: str = file_path.name.lower()
    suf_low: str = file_path.suffix.lower()
    for pat in excluded_patterns:
        pat_low: str = pat.lower()
        is_ext: bool = (
            pat_low.startswith(".")
            and not pat_low.startswith("*")
            and suf_low == pat_low
        )
        if is_ext or fnmatch.fnmatch(name_low, pat_low):
            return True
        if fnmatch.fnmatch(rel_posix_low, pat_low):
            return True
    return False


def matches_subpaths(rel_posix: str, include_subpaths: List[str]) -> bool:
    """Vérifie si un chemin relatif appartient aux sous-chemins filtrés."""
    for sp in include_subpaths:
        if rel_posix == sp or rel_posix.startswith(f"{sp}/"):
            return True
    return False


def estimate_tokens(text: str) -> int:
    """Estime le volume en tokens d'un texte (~4 caractères par token)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def _format_manifest_entry(rel: str, body: str, ln_cnt: int) -> str:
    """Formate une ligne d'entrée du manifeste avec son alerte de taille."""
    size_tag: str = ""
    if ln_cnt > 250:
        size_tag = " [>250l ⚠️]"
    elif ln_cnt > 75:
        size_tag = " [>75l]"
    tok_cnt: int = estimate_tokens(body)
    return f"- {rel} ({ln_cnt}l, ~{tok_cnt}t){size_tag}"


def build_manifest(
    entries: List[Tuple[str, str, int]],
    export_mode: str = "full",
    all_files: Optional[List[str]] = None,
) -> str:
    """Génère l'en-tête récapitulatif des fichiers exportés et omis."""
    mode_label: str = MODE_LABELS.get(export_mode, MODE_LABELS["full"])
    total_lines: int = 0
    total_tokens: int = 0
    for _, body, ln_cnt in entries:
        total_lines += ln_cnt
        total_tokens += estimate_tokens(body)
    tok_fmt: str = f"{total_tokens:,}".replace(",", " ")
    summary: str = (
        f"=== EXPORT : {mode_label} | {len(entries)} fichier(s) | "
        f"{total_lines} lignes | ~{tok_fmt} tok ==="
    )
    header_lines: List[str] = [summary]
    included_set: Set[str] = set()
    for rel, body, ln_cnt in entries:
        included_set.add(rel)
        header_lines.append(_format_manifest_entry(rel, body, ln_cnt))
    if all_files and len(all_files) > len(entries):
        omitted: List[str] = []
        for rel_item in all_files:
            if rel_item not in included_set:
                omitted.append(rel_item)
        joined: str = ", ".join(omitted)
        header_lines.append(
            f"--- Arborescence omise ({len(omitted)} fichier(s)) : "
            f"{joined} ---"
        )
    return "\n".join(header_lines) + "\n\n"
