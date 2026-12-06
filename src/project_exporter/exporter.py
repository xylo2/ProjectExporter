# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Consolidation de fichiers d'un projet selon différents modes d'export."""

import fnmatch
import logging
import os
from pathlib import Path
from typing import List, Optional, Set, Tuple
from .config import ExporterConfig
from .gitignore import GitignoreManager
from .skeleton import collect_sibling_interface_docs, extract_skeleton


class ProjectExporter:
    """Consolide un projet en mode full, code, tests ou skeleton."""

    MODE_LABELS: dict[str, str] = {
        "full": "COMPLET (code + tests)",
        "code": "PARTIEL — CODE UNIQUEMENT (sans tests)",
        "tests": "PARTIEL — TESTS UNIQUEMENT",
        "skeleton": "PARTIEL — SQUELETTE / SIGNATURES",
    }

    @staticmethod
    def _normalize_subpaths(raw_subpaths: Optional[List[str]]) -> List[str]:
        """Normalise une liste de sous-chemins relatifs en format POSIX."""
        sep_back: str = chr(92)
        return [p.strip().replace(sep_back, "/").strip("/") for p in (raw_subpaths or []) if p.strip()]

    @staticmethod
    def _normalize_extras(raw_extras: Optional[List[str]]) -> Optional[Set[str]]:
        """Normalise l'ensemble des identifiants d'extras demandés."""
        if raw_extras is None:
            return None
        sep_back: str = chr(92)
        return {str(x).strip().replace(sep_back, "/") for x in raw_extras if str(x).strip()}

    @classmethod
    def _resolve_export_mode(cls, raw_mode: str) -> str:
        """Normalise et valide le mode d'export parmi les libellés supportés."""
        clean_mode: str = (raw_mode or "full").strip().lower()
        return clean_mode if clean_mode in cls.MODE_LABELS else "full"

    def __init__(
        self, root_dir: Path, config: ExporterConfig, output_file: Path, script_path: Path,
        logger: logging.Logger, export_mode: str = "full", include_subpaths: Optional[List[str]] = None,
        path_prefix: str = "", include_extras: Optional[List[str]] = None,
    ) -> None:
        """Initialise les chemins, le mode d'export, les sous-dossiers et les extras."""
        self.root_dir, self.config = root_dir.resolve(), config
        self.output_file, self.script_path = output_file.resolve(), script_path.resolve()
        self.logger: logging.Logger = logger
        self.export_mode: str = self._resolve_export_mode(export_mode)
        self.path_prefix: str = (path_prefix or "").strip().replace(chr(92), "/").strip("/")
        self.include_subpaths: List[str] = self._normalize_subpaths(include_subpaths)
        self.include_extras: Optional[Set[str]] = self._normalize_extras(include_extras)
        self.gitignore_mgr: GitignoreManager = GitignoreManager(self.root_dir, self.logger, self.config.respect_gitignore)
    def _format_display_rel(self, rel_posix: str) -> str:
        """Préfixe un chemin relatif avec path_prefix si configuré."""
        if not self.path_prefix:
            return rel_posix
        return f"{self.path_prefix}/{rel_posix}"

    @staticmethod
    def is_test_rel_path(rel_posix: str) -> bool:
        """Indique si un chemin relatif correspond à un fichier ou dossier de test."""
        sep_back: str = chr(92)
        parts: List[str] = [p.lower() for p in rel_posix.replace(sep_back, "/").split("/") if p]
        if any(p in ("tests", "test", "__tests__") for p in parts[:-1]):
            return True
        fname: str = parts[-1] if parts else ""
        return fname.startswith("test_") or fname.endswith(
            ("_test.py", ".test.js", ".spec.js", ".test.ts", ".spec.ts")
        )

    def should_exclude_dir(self, dir_path: Path) -> bool:
        """Détermine si un répertoire doit être ignoré lors du parcours."""
        dir_name: str = dir_path.name
        if dir_name in self.config.excluded_dirs or dir_name.endswith(".egg-info"):
            return True
        if self.export_mode == "code" and dir_name.lower() in ("tests", "test", "__tests__"):
            return True
        return self.gitignore_mgr.is_ignored(dir_path, is_dir=True)

    def _matches_exclusion(self, file_path: Path) -> bool:
        """Vérifie si le fichier correspond aux motifs d'exclusion configurés."""
        rel_posix: str = file_path.relative_to(self.root_dir).as_posix().lower()
        name_low, suf_low = file_path.name.lower(), file_path.suffix.lower()
        for pat in self.config.excluded_patterns:
            pat_low: str = pat.lower()
            if (pat_low.startswith(".") and not pat_low.startswith("*") and suf_low == pat_low) or fnmatch.fnmatch(name_low, pat_low) or fnmatch.fnmatch(rel_posix, pat_low):
                return True
        return False

    def is_target_file(self, file_path: Path) -> bool:
        """Valide qu'un fichier est éligible à l'export en incluant les fichiers racine."""
        try:
            resolved: Path = file_path.resolve()
            resolved.relative_to(self.root_dir)
        except (OSError, ValueError):
            return False
        if resolved in (self.output_file, self.script_path) or self.gitignore_mgr.is_ignored(file_path, is_dir=False) or self._matches_exclusion(file_path):
            return False
        if not (file_path.name in self.config.included_exact_names or file_path.suffix.lower() in self.config.included_extensions):
            return False
        rel_posix: str = file_path.relative_to(self.root_dir).as_posix()
        is_root_file: bool = "/" not in rel_posix
        if is_root_file and self.export_mode in ("skeleton", "code", "tests"):
            return True
        if self.include_subpaths and not any(rel_posix == sp or rel_posix.startswith(f"{sp}/") for sp in self.include_subpaths):
            return False
        is_test: bool = self.is_test_rel_path(rel_posix)
        if (self.export_mode == "code" and is_test) or (self.export_mode == "tests" and not is_test):
            return False
        return True
    def _read_file_content(self, file_path: Path, raw_mode: bool = False) -> str:
        """Lit un fichier avec repli d'encodage et extrait son squelette si requis."""
        try:
            raw: str = file_path.read_text(encoding=self.config.primary_encoding)
        except UnicodeDecodeError:
            raw = file_path.read_text(encoding=self.config.fallback_encoding)
        except Exception as exc:
            return f"[ERREUR DE LECTURE : {exc}]"
        if self.export_mode == "skeleton" and not raw_mode:
            return extract_skeleton(file_path.suffix.lower(), raw)
        return raw

    def _prepare_output_file(self) -> None:
        """Crée le répertoire parent et supprime un éventuel ancien export."""
        self.output_file.parent.mkdir(parents=True, exist_ok=True)
        if self.output_file.exists():
            self.output_file.unlink()

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Estime le volume en tokens d'un texte (~4 caractères par token)."""
        return max(1, (len(text) + 3) // 4) if text else 0

    @classmethod
    def build_manifest(cls, entries: List[Tuple[str, str, int]], export_mode: str = "full", all_files: Optional[List[str]] = None) -> str:
        """Génère l'en-tête récapitulatif des fichiers exportés et omis."""
        mode_label: str = cls.MODE_LABELS.get(export_mode, cls.MODE_LABELS["full"])
        total_lines: int = sum(ln_cnt for _, _, ln_cnt in entries)
        total_tokens: int = sum(cls.estimate_tokens(body) for _, body, _ in entries)
        header_lines: List[str] = [f"=== EXPORT : {mode_label} | {len(entries)} fichier(s) | {total_lines} lignes | ~{total_tokens:,} tok ===".replace(",", " ")]
        for rel, body, ln_cnt in entries:
            size_tag: str = " [>250l ⚠️]" if ln_cnt > 250 else (" [>75l]" if ln_cnt > 75 else "")
            header_lines.append(f"- {rel} ({ln_cnt}l, ~{cls.estimate_tokens(body)}t){size_tag}")
        if all_files and len(all_files) > len(entries):
            included_set = {rel for rel, _, _ in entries}
            omitted = [f for f in all_files if f not in included_set]
            header_lines.append(f"--- Arborescence omise ({len(omitted)} fichier(s)) : {', '.join(omitted)} ---")
        return "\n".join(header_lines) + "\n\n"

    def _append_todo_entry(self, file_path: Path, rel_posix: str, seen_rel: Set[str], collected: List[Tuple[str, str, int]]) -> None:
        """Lit et ajoute un fichier TODO validé dans la liste des extras."""
        seen_rel.add(rel_posix.lower())
        rel_label: str = self._format_display_rel(rel_posix)
        normalized: str = self._read_file_content(file_path, raw_mode=True).rstrip() + "\n"
        collected.append((rel_label, normalized, len(normalized.splitlines())))

    def _collect_todo_extra(self) -> List[Tuple[str, str, int]]:
        """Ajoute TODO.md et doc(s)/TODO_*.md du projet actif si sélectionnés."""
        if not self.include_extras:
            return []
        want_all: bool = "TODO_ALL" in self.include_extras or "TODO.md" in self.include_extras
        collected: List[Tuple[str, str, int]] = []
        seen_rel: Set[str] = set()
        for cand_name in ("TODO.md", "todo.md", "Todo.md"):
            todo_file: Path = self.root_dir / cand_name
            if todo_file.is_file() and (want_all or cand_name in self.include_extras):
                self._append_todo_entry(todo_file, todo_file.name, seen_rel, collected)
                break
        for sub_name in ("docs", "doc"):
            sub_dir: Path = self.root_dir / sub_name
            if not sub_dir.is_dir():
                continue
            for md_file in sorted(sub_dir.iterdir(), key=lambda p: p.name.lower()):
                low: str = md_file.name.lower()
                rel_posix: str = f"{sub_name}/{md_file.name}"
                if md_file.is_file() and low.startswith("todo_") and low.endswith(".md") and rel_posix.lower() not in seen_rel and (want_all or rel_posix in self.include_extras):
                    self._append_todo_entry(md_file, rel_posix, seen_rel, collected)
        return collected

    def _collect_project_entries(self) -> Tuple[List[Tuple[str, str, int]], List[str]]:
        """Parcourt l'arborescence et retourne les entrées retenues et tous les fichiers valides."""
        entries: List[Tuple[str, str, int]] = []
        all_files: List[str] = []
        for current_root, dirs, files in os.walk(self.root_dir):
            curr_path: Path = Path(current_root)
            self.gitignore_mgr.register_directory(curr_path)
            dirs[:] = sorted(d for d in dirs if not self.should_exclude_dir(curr_path / d))
            for file_name in sorted(files):
                file_path: Path = curr_path / file_name
                rel: str = self._format_display_rel(file_path.relative_to(self.root_dir).as_posix())
                is_valid = file_path.suffix.lower() in self.config.included_extensions or file_path.name in self.config.included_exact_names
                if is_valid and not self.gitignore_mgr.is_ignored(file_path, is_dir=False) and not self._matches_exclusion(file_path):
                    all_files.append(rel)
                if self.is_target_file(file_path):
                    content: str = self._read_file_content(file_path)
                    cleaned = [ln for ln in content.splitlines() if not ln.startswith("# Commandes pip à exécuter :")]
                    normalized: str = "\n".join(cleaned).rstrip() + "\n"
                    entries.append((rel, normalized, len(normalized.splitlines())))
        return entries, all_files

    def export(self) -> int:
        """Parcourt l'arborescence, joint les contrats/extras choisis et écrit l'export."""
        self._prepare_output_file()
        entries, all_files = self._collect_project_entries()
        entries.extend(self._collect_todo_extra())
        entries.extend(collect_sibling_interface_docs(
            self.root_dir, self.config.excluded_dirs, self._format_display_rel,
            lambda p: self._read_file_content(p, raw_mode=True), allowed_ids=self.include_extras,
        ))
        with self.output_file.open("w", encoding="utf-8") as out:
            out.write(self.build_manifest(entries, export_mode=self.export_mode, all_files=all_files))
            for rel, normalized, _ in entries:
                out.write(f"--- {rel} ---\n{normalized}\n")
        return len(entries)
