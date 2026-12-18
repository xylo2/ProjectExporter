# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Consolidation de fichiers d'un projet selon différents modes d'export."""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from .config import ExporterConfig
from .extras import collect_shared_markdown_docs, collect_todo_extras
from .gitignore import GitignoreManager
from . import manifest as mf
from .skeleton import collect_sibling_interface_docs, extract_skeleton
from .walker import ProjectTreeWalker

class ProjectExporter:
    """Consolide un projet en mode full, code, tests ou skeleton."""

    MODE_LABELS: Dict[str, str] = mf.MODE_LABELS

    @classmethod
    def _resolve_export_mode(cls, raw_mode: str) -> str:
        """Normalise et valide le mode d'export parmi les libellés."""
        clean_mode: str = (raw_mode or "full").strip().lower()
        return clean_mode if clean_mode in cls.MODE_LABELS else "full"

    def __init__(
        self, root_dir: Path, config: ExporterConfig, output_file: Path,
        script_path: Path, logger: logging.Logger, export_mode: str = "full",
        include_subpaths: Optional[List[str]] = None, path_prefix: str = "",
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
        self.include_subpaths: List[str] = mf.normalize_subpaths(include_subpaths)
        self.include_extras: Optional[Set[str]] = mf.normalize_extras(include_extras)
        self.include_shared_docs: bool = bool(include_shared_docs)
        self.gitignore_mgr: GitignoreManager = GitignoreManager(
            self.root_dir, self.logger, self.config.respect_gitignore
        )
        self.walker: ProjectTreeWalker = ProjectTreeWalker(
            self.root_dir, self.config, self.output_file, self.gitignore_mgr,
            self.export_mode, self.include_subpaths, self._format_display_rel,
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
        return self.walker.should_exclude_dir(dir_path)

    def is_target_file(self, file_path: Path) -> bool:
        """Valide qu'un fichier est éligible selon le mode et les filtres."""
        return self.walker.is_target_file(file_path)

    def _read_file_content(
        self, file_path: Path, raw_mode: bool = False
    ) -> str:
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

    def _collect_supplemental_entries(self) -> List[Tuple[str, str, int]]:
        """Collecte TODO, documents partagés et contrats frères demandés."""
        def _read_raw(path: Path) -> str:
            """Lit un fichier annexe sans extraction de squelette."""
            return self._read_file_content(path, raw_mode=True)

        extra_entries: List[Tuple[str, str, int]] = collect_todo_extras(
            self.root_dir,
            self.include_extras,
            self._format_display_rel,
            _read_raw,
        )
        if self.include_shared_docs:
            extra_entries.extend(
                collect_shared_markdown_docs(
                    self.root_dir,
                    self.config.shared_docs_dir,
                    self._format_display_rel,
                    _read_raw,
                )
            )
        extra_entries.extend(
            collect_sibling_interface_docs(
                self.root_dir,
                self.config.excluded_dirs,
                self._format_display_rel,
                _read_raw,
                allowed_ids=self.include_extras,
            )
        )
        return extra_entries

    def export(self) -> int:
        """Parcourt l'arborescence, joint les extras et écrit l'export."""
        self._prepare_output_file()
        target_files, all_files = self.walker.collect_files()
        entries: List[Tuple[str, str, int]] = []
        for file_path in target_files:
            rel_posix: str = file_path.relative_to(self.root_dir).as_posix()
            rel: str = self._format_display_rel(rel_posix)
            normalized, line_count = self._read_entry_lines(file_path)
            entries.append((rel, normalized, line_count))
        entries.extend(self._collect_supplemental_entries())
        manifest: str = self.build_manifest(
            entries, export_mode=self.export_mode, all_files=all_files
        )
        with self.output_file.open("w", encoding="utf-8") as out:
            out.write(manifest)
            for rel, normalized, _ in entries:
                out.write(f"--- {rel} ---\n{normalized}\n")
        return len(entries)
