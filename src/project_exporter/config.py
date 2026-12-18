# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Chargement et validation de la configuration de l'exporteur."""

import configparser
import logging
from pathlib import Path
import re
from typing import List, Set


class ExporterConfig:
    """Charge et expose les paramètres d'export depuis config.ini et CLI."""

    def __init__(self, config_path: Path, logger: logging.Logger) -> None:
        """Initialise les valeurs par défaut puis charge le fichier INI."""
        self.config_path: Path = config_path
        self.logger: logging.Logger = logger
        self._parser: configparser.ConfigParser = configparser.ConfigParser()
        self.output_filename: str = "{project_name}_export.txt"
        self.respect_gitignore: bool = True
        self.shared_docs_dir: str = r"c:\git\shared"
        self.excluded_dirs: Set[str] = {
            ".venv", "venv", "env", "__pycache__", ".git", ".idea", ".vscode",
            "build", "dist", "node_modules", ".pytest_cache", ".mypy_cache",
            ".ruff_cache", "htmlcov", "lib", "sdk", "cache", "..",
        }
        self.included_extensions: Set[str] = {
            ".py", ".pyi", ".xml", ".toml", ".txt", ".example", ".md", ".rst",
            ".ini", ".cfg", ".yml", ".yaml", ".js", ".mjs", ".cjs", ".jsx",
            ".ts", ".tsx", ".html", ".json", ".css", ".scss", ".svg", ".sql",
            ".bat", ".cmd", ".sh", ".ps1",
        }
        self.included_exact_names: Set[str] = {
            "Makefile", "Dockerfile", "LICENSE", "README"
        }
        self.excluded_patterns: Set[str] = set()
        self.primary_encoding: str = "utf-8"
        self.fallback_encoding: str = "latin-1"
        self._load()

    def _parse_csv(self, raw_value: str) -> Set[str]:
        """Convertit une chaîne séparée par des virgules en ensemble nettoyé."""
        return {item.strip() for item in raw_value.split(",") if item.strip()}

    def _normalize_extensions(self, raw_items: Set[str]) -> Set[str]:
        """Normalise chaque extension en minuscules avec un point initial."""
        normalized: Set[str] = set()
        for item in raw_items:
            low: str = item.lower()
            normalized.add(low if low.startswith(".") else f".{low}")
        return normalized
    @staticmethod
    def resolve_export_project_name(target_dir: Path, base_dir: Path) -> str:
        """Construit un nom de projet reflétant les sous-dossiers relatifs."""
        resolved_target: Path = target_dir.resolve()
        resolved_base: Path = base_dir.resolve()
        if resolved_target != resolved_base:
            try:
                rel_parts = resolved_target.relative_to(resolved_base).parts
                if rel_parts:
                    return "_".join(rel_parts)
            except ValueError:
                pass
        return resolved_target.name

    def build_output_filename(self, project_name: str) -> str:
        """Construit le nom final du fichier d'export avec le nom du projet."""
        clean_name: str = (
            re.sub(r"[^\w\-.]", "_", project_name).strip("_") or "project"
        )
        template: str = self.output_filename.strip()
        if "{project_name}" in template:
            return template.replace("{project_name}", clean_name)
        target: Path = Path(template)
        return f"{clean_name}_{target.stem}{target.suffix or '.txt'}"

    def apply_cli_overrides(
        self, includes: List[str], excludes: List[str], no_gitignore: bool
    ) -> None:
        """Applique les surcharges CLI sur la configuration chargée."""
        if includes:
            raw_set: Set[str] = set()
            for entry in includes:
                raw_set.update(self._parse_csv(entry))
            normalized: Set[str] = self._normalize_extensions(raw_set)
            if normalized:
                self.included_extensions = normalized
                self.included_exact_names = set()
                self.logger.debug(
                    "Extensions CLI : %s", ", ".join(sorted(normalized))
                )

        for entry in excludes:
            parsed: Set[str] = self._parse_csv(entry)
            self.excluded_patterns.update(parsed)
            self.logger.debug("Exclusions CLI : %s", ", ".join(sorted(parsed)))

        if no_gitignore:
            self.respect_gitignore = False
            self.logger.info("Prise en compte du .gitignore désactivée via CLI.")

    def _apply_section_lists(self, sec: configparser.SectionProxy) -> None:
        """Charge les listes CSV de la section [export]."""
        if "excluded_dirs" in sec:
            self.excluded_dirs = self._parse_csv(sec["excluded_dirs"])
        if "included_extensions" in sec:
            self.included_extensions = self._normalize_extensions(
                self._parse_csv(sec["included_extensions"])
            )
        if "included_exact_names" in sec:
            self.included_exact_names = self._parse_csv(
                sec["included_exact_names"]
            )
        if "excluded_patterns" in sec:
            self.excluded_patterns = self._parse_csv(sec["excluded_patterns"])

    def _load(self) -> None:
        """Lit la section [export] du fichier config.ini s'il existe."""
        if not self.config_path.is_file():
            self.logger.info(
                "config.ini absent ('%s'), défaut utilisé.", self.config_path
            )
            return

        self.logger.info("Chargement configuration : '%s'", self.config_path)
        self._parser.read(self.config_path, encoding="utf-8")
        if "export" not in self._parser:
            self.logger.warning(
                "Section [export] absente dans '%s'.", self.config_path
            )
            return

        sec = self._parser["export"]
        self.output_filename = sec.get(
            "output_filename", fallback=self.output_filename
        )
        self.respect_gitignore = sec.getboolean(
            "respect_gitignore", fallback=self.respect_gitignore
        )
        self.shared_docs_dir = sec.get(
            "shared_docs_dir", fallback=self.shared_docs_dir
        ).strip()
        self._apply_section_lists(sec)
        self.primary_encoding = sec.get(
            "primary_encoding", fallback=self.primary_encoding
        )
        self.fallback_encoding = sec.get(
            "fallback_encoding", fallback=self.fallback_encoding
        )
