# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Consolidation de fichiers d'un projet selon différents modes d'export."""

import logging
import os
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from .config import ExporterConfig
from .extras import collect_shared_markdown_docs, collect_todo_extras
from .gitignore import GitignoreManager
from . import manifest as mf
from .skeleton import collect_sibling_interface_docs, extract_skeleton


class ProjectExporter:
    """Consolide un projet en mode full, code, tests ou skeleton."""

    MODE_LABELS: Dict[str, str] = mf.MODE_LABELS

    @staticmethod
    def _normalize_subpaths(raw_subpaths: Optional[List[str]]) -> List[str]:
        """Normalise une liste de sous-chemins relatifs en format POSIX."""
        return mf.normalize_subpaths(raw_subpaths)

    @staticmethod
    def _normalize_extras(raw: Optional[List[str]]) -> Optional[Set[str]]:
        """Normalise l'ensemble des identifiants d'extras demandés."""
        return mf.normalize_extras(raw)

    @classmethod
    def _resolve_export_mode(cls, raw_mode: str) -> str:
        """Normalise et valide le mode d'export parmi les libellés."""
        clean_mode: str = (raw_mode or "full").strip().lower()
        if clean_mode in cls.MODE_LABELS:
            return clean_mode
        return "full"

    def __init__(
        self,
        root_dir: Path,
        config: ExporterConfig,
        output_file: Path,
        script_path: Path,
        logger: logging.Logger,
        export_mode: str = "full",
        include_subpaths: Optional[List[str]] = None,
        path_prefix: str = "",
        include_extras: Optional[List[str]] = None,
        include_shared_docs: bool = False,
    ) -> None:
        """Initialise les chemins, le mode, les sous-dossiers et extras."""
        self.root_dir: Path = root_dir.resolve()
        self.config: ExporterConfig = config
        self.output_file: Path = output_file.resolve()
        self.script_path: Path = script_path.resolve()
        self.logger: logging.Logger = logger
        self.export_mode: str = self._resolve_export_mode(export_mode)
        raw_prefix: str = (path_prefix or "").strip().replace(chr(92), "/")
        self.path_prefix: str = raw_prefix.strip("/")
        self.include_subpaths: List[str] = mf.normalize_subpaths(
            include_subpaths
        )
        self.include_extras: Optional[Set[str]] = mf.normalize_extras(
            include_extras
        )
        self.include_shared_docs: bool = bool(include_shared_docs)
        self.gitignore_mgr: GitignoreManager = GitignoreManager(
            self.root_dir,
            self.logger,
            self.config.respect_gitignore,
        )

    def _format_display_rel(self, rel_posix: str) -> str:
        """Préfixe un chemin relatif avec path_prefix si configuré."""
        if not self.path_prefix:
            return rel_posix
        return f"{self.path_prefix}/{rel_posix}"

    @staticmethod
    def is_test_rel_path(rel_posix: str) -> bool:
        """Indique si un chemin relatif correspond à un test."""
        return mf.is_test_rel_path(rel_posix)

    def should_exclude_dir(self, dir_path: Path) -> bool:
        """Détermine si un répertoire doit être ignoré lors du parcours."""
        dir_name: str = dir_path.name
        if dir_name in self.config.excluded_dirs:
            return True
        if dir_name.endswith(".egg-info"):
            return True
        if self.export_mode == "code":
            if dir_name.lower() in ("tests", "test", "__tests__"):
                return True
        return self.gitignore_mgr.is_ignored(dir_path, is_dir=True)

    def _matches_exclusion(self, file_path: Path) -> bool:
        """Vérifie si le fichier correspond aux motifs d'exclusion."""
        rel_low: str = file_path.relative_to(self.root_dir).as_posix().lower()
        return mf.matches_exclusion_pattern(
            rel_low,
            file_path,
            self.config.excluded_patterns,
        )

    def _is_eligible_extension(self, file_path: Path) -> bool:
        """Indique si le nom ou l'extension du fichier est inclus."""
        if file_path.name in self.config.included_exact_names:
            return True
        return file_path.suffix.lower() in self.config.included_extensions

    def is_target_file(self, file_path: Path) -> bool:
        """Valide qu'un fichier est éligible selon le mode et les filtres."""
        try:
            resolved: Path = file_path.resolve()
            resolved.relative_to(self.root_dir)
        except (OSError, ValueError):
            return False
        if resolved == self.output_file:
            return False
        if self.gitignore_mgr.is_ignored(file_path, is_dir=False):
            return False
        if self._matches_exclusion(file_path):
            return False
        if not self._is_eligible_extension(file_path):
            return False
        rel_posix: str = file_path.relative_to(self.root_dir).as_posix()
        if self.include_subpaths:
            if not mf.matches_subpaths(rel_posix, self.include_subpaths):
                return False
        is_root: bool = "/" not in rel_posix
        if is_root and not self.include_subpaths:
            if self.export_mode in ("skeleton", "code", "tests"):
                return True
        is_test: bool = self.is_test_rel_path(rel_posix)
        if self.export_mode == "code" and is_test:
            return False
        if self.export_mode == "tests" and not is_test:
            return False
        return True
    def _read_file_content(self, file_path: Path, raw_mode: bool = False) -> str:
        """Lit un fichier avec repli d'encodage et squelette si requis."""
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
        """Crée le répertoire parent et supprime un ancien export."""
        self.output_file.parent.mkdir(parents=True, exist_ok=True)
        if self.output_file.exists():
            self.output_file.unlink()

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Estime le volume en tokens d'un texte (~4 caractères par token)."""
        return mf.estimate_tokens(text)

    @classmethod
    def build_manifest(
        cls,
        entries: List[Tuple[str, str, int]],
        export_mode: str = "full",
        all_files: Optional[List[str]] = None,
    ) -> str:
        """Génère l'en-tête récapitulatif des fichiers exportés et omis."""
        return mf.build_manifest(entries, export_mode, all_files)

    def _read_entry_lines(self, file_path: Path) -> Tuple[str, int]:
        """Lit, nettoie et normalise le contenu d'un fichier exporté."""
        cleaned: List[str] = []
        raw_text: str = self._read_file_content(file_path)
        for line in raw_text.splitlines():
            if not line.startswith("# Commandes pip à exécuter :"):
                cleaned.append(line)
        normalized: str = "\n".join(cleaned).rstrip() + "\n"
        return normalized, len(normalized.splitlines())

    def _collect_project_entries(
        self,
    ) -> Tuple[List[Tuple[str, str, int]], List[str]]:
        """Parcourt le projet et retourne les entrées retenues et valides."""
        entries: List[Tuple[str, str, int]] = []
        all_files: List[str] = []
        for current_root, dirs, files in os.walk(self.root_dir):
            curr_path: Path = Path(current_root)
            self.gitignore_mgr.register_directory(curr_path)
            kept_dirs: List[str] = []
            for dir_name in sorted(dirs):
                if not self.should_exclude_dir(curr_path / dir_name):
                    kept_dirs.append(dir_name)
            dirs[:] = kept_dirs
            for file_name in sorted(files):
                file_path: Path = curr_path / file_name
                rel_posix: str = file_path.relative_to(self.root_dir).as_posix()
                rel: str = self._format_display_rel(rel_posix)
                ignored: bool = self.gitignore_mgr.is_ignored(file_path, False)
                excluded: bool = self._matches_exclusion(file_path)
                is_eligible: bool = (
                    self._is_eligible_extension(file_path)
                    and not ignored
                    and not excluded
                )
                if is_eligible:
                    all_files.append(rel)
                if self.is_target_file(file_path):
                    normalized, line_count = self._read_entry_lines(file_path)
                    entries.append((rel, normalized, line_count))
        return entries, all_files

    def _read_raw(self, file_path: Path) -> str:
        """Lit un fichier brut sans extraction de squelette."""
        return self._read_file_content(file_path, raw_mode=True)

    def _collect_supplemental_entries(self) -> List[Tuple[str, str, int]]:
        """Collecte TODO, documents partagés et contrats frères demandés."""
        extra_entries: List[Tuple[str, str, int]] = collect_todo_extras(
            self.root_dir,
            self.include_extras,
            self._format_display_rel,
            self._read_raw,
        )
        if self.include_shared_docs:
            extra_entries.extend(
                collect_shared_markdown_docs(
                    self.root_dir,
                    self.config.shared_docs_dir,
                    self._format_display_rel,
                    self._read_raw,
                )
            )
        extra_entries.extend(
            collect_sibling_interface_docs(
                self.root_dir,
                self.config.excluded_dirs,
                self._format_display_rel,
                self._read_raw,
                allowed_ids=self.include_extras,
            )
        )
        return extra_entries

    def export(self) -> int:
        """Parcourt l'arborescence, joint les extras et écrit l'export."""
        self._prepare_output_file()
        entries, all_files = self._collect_project_entries()
        entries.extend(self._collect_supplemental_entries())
        manifest: str = self.build_manifest(
            entries,
            export_mode=self.export_mode,
            all_files=all_files,
        )
        with self.output_file.open("w", encoding="utf-8") as out:
            out.write(manifest)
            for rel, normalized, _ in entries:
                out.write(f"--- {rel} ---\n{normalized}\n")
        return len(entries)
