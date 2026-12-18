# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Parcours de l'arborescence et filtrage en une passe des fichiers."""

import os
from pathlib import Path
from typing import Callable, List, Tuple
from .config import ExporterConfig
from .gitignore import GitignoreManager
from . import manifest as mf


class ProjectTreeWalker:
    """Parcourt le dépôt et filtre les répertoires et fichiers cibles."""

    def __init__(
        self,
        root_dir: Path,
        config: ExporterConfig,
        output_file: Path,
        gitignore_mgr: GitignoreManager,
        export_mode: str,
        include_subpaths: List[str],
        format_rel_fn: Callable[[str], str],
    ) -> None:
        """Initialise les critères de filtrage du parcours."""
        self.root_dir: Path = root_dir
        self.config: ExporterConfig = config
        self.output_file: Path = output_file
        self.gitignore_mgr: GitignoreManager = gitignore_mgr
        self.export_mode: str = export_mode
        self.include_subpaths: List[str] = include_subpaths
        self.format_rel_fn: Callable[[str], str] = format_rel_fn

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
            rel_low, file_path, self.config.excluded_patterns
        )
    def _is_eligible_extension(self, file_path: Path) -> bool:
        """Indique si le nom ou l'extension du fichier est inclus."""
        if file_path.name in self.config.included_exact_names:
            return True
        return file_path.suffix.lower() in self.config.included_extensions

    def _matches_mode_and_subpaths(self, rel_posix: str) -> bool:
        """Vérifie l'éligibilité selon les sous-chemins et le mode actif."""
        if self.include_subpaths:
            if not mf.matches_subpaths(rel_posix, self.include_subpaths):
                return False
        is_root: bool = "/" not in rel_posix
        if is_root and not self.include_subpaths:
            if self.export_mode in ("skeleton", "code", "tests"):
                return True
        is_test: bool = mf.is_test_rel_path(rel_posix)
        if self.export_mode == "code" and is_test:
            return False
        if self.export_mode == "tests" and not is_test:
            return False
        return True

    def is_base_eligible(self, file_path: Path) -> bool:
        """Vérifie chemin, sortie, règles ignore, exclusions et extension."""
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
        return self._is_eligible_extension(file_path)

    def is_target_file(self, file_path: Path) -> bool:
        """Valide qu'un fichier est éligible selon le mode et les filtres."""
        if not self.is_base_eligible(file_path):
            return False
        rel_posix: str = file_path.relative_to(self.root_dir).as_posix()
        return self._matches_mode_and_subpaths(rel_posix)

    def collect_files(self) -> Tuple[List[Path], List[str]]:
        """Parcourt le projet en une passe et retourne cibles et valides."""
        target_files: List[Path] = []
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
                if not self.is_base_eligible(file_path):
                    continue
                rel_posix: str = file_path.relative_to(self.root_dir).as_posix()
                all_files.append(self.format_rel_fn(rel_posix))
                if self._matches_mode_and_subpaths(rel_posix):
                    target_files.append(file_path)
        return target_files, all_files
