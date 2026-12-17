# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Gestionnaire hiérarchique des règles .gitignore et .exportignore."""

import logging
import re
from pathlib import Path
from typing import Dict, List, Pattern


class GitignoreRule:
    """Représente une règle unitaire d'un fichier d'exclusion."""

    def __init__(self, pattern: str) -> None:
        """Analyse la négation, le ciblage de dossier et compile le motif."""
        self.negated: bool = pattern.startswith("!")
        if self.negated:
            pattern = pattern[1:]

        self.dir_only: bool = pattern.endswith("/")
        if self.dir_only:
            pattern = pattern.rstrip("/")

        anchored: bool = pattern.startswith("/") or ("/" in pattern)
        pattern = pattern.lstrip("/")
        self.regex: Pattern[str] = self._compile_pattern(pattern, anchored)

    @staticmethod
    def _restore_char_classes(escaped: str) -> str:
        """Restaure les classes de caractères [...] après échappement regex."""
        def _replace_class(match: re.Match[str]) -> str:
            """Convertit une classe échappée en classe regex valide."""
            inner: str = match.group(1)
            if inner.startswith(r"\!"):
                inner = "^" + inner[2:]
            elif inner.startswith("!"):
                inner = "^" + inner[1:]
            inner = inner.replace(r"\-", "-")
            return f"[{inner}]"

        return re.sub(r"\\\[((?:\\.|[^\\\]])+)\\\]", _replace_class, escaped)

    def _compile_pattern(self, pattern: str, anchored: bool) -> Pattern[str]:
        """Traduit un motif glob en expression régulière."""
        escaped: str = re.escape(pattern)
        escaped = self._restore_char_classes(escaped)
        escaped = escaped.replace(r"\*\*/", "(?:.+/)?")
        escaped = escaped.replace(r"/\*\*", "(?:/.*)?")
        escaped = escaped.replace(r"\*\*", ".*")
        escaped = escaped.replace(r"\*", "[^/]*")
        escaped = escaped.replace(r"\?", "[^/]")

        prefix: str = "^" if anchored else "(?:^|/)"
        return re.compile(f"{prefix}{escaped}(?:/.*)?\\Z")

    def matches(self, rel_path: str, is_dir: bool) -> bool:
        """Vérifie si un chemin relatif et son type correspondent à la règle."""
        if self.dir_only and not is_dir:
            return False
        return bool(self.regex.search(rel_path))
class GitignoreManager:
    """Charge et évalue hiérarchiquement .gitignore et .exportignore."""

    def __init__(
        self, root_dir: Path, logger: logging.Logger, enabled: bool = True
    ) -> None:
        """Initialise le gestionnaire et charge les règles ancêtres."""
        self.root_dir: Path = root_dir.resolve()
        self.logger: logging.Logger = logger
        self.enabled: bool = enabled
        self._rules_by_dir: Dict[Path, List[GitignoreRule]] = {}
        self._register_ancestors()

    def _find_ancestor_chain(self) -> List[Path]:
        """Remonte jusqu'à .git ou au plus haut .exportignore parent."""
        home_dir: Path = Path.home().resolve()
        chain: List[Path] = []
        current: Path = self.root_dir.parent
        highest_ignore_idx: int = -1

        while current != current.parent and current != home_dir:
            chain.append(current)
            if (current / ".exportignore").is_file():
                highest_ignore_idx = len(chain) - 1
            if (current / ".git").exists():
                return list(reversed(chain))
            current = current.parent

        if highest_ignore_idx >= 0:
            return list(reversed(chain[: highest_ignore_idx + 1]))
        return []

    def _register_ancestors(self) -> None:
        """Enregistre les fichiers d'exclusion des dossiers ancêtres."""
        for ancestor in self._find_ancestor_chain():
            self.register_directory(ancestor)

    def _parse_ignore_file(self, ignore_file: Path) -> List[GitignoreRule]:
        """Lit et compile les règles d'un fichier d'exclusion donné."""
        rules: List[GitignoreRule] = []
        if not ignore_file.is_file():
            return rules
        try:
            raw_txt: str = ignore_file.read_text(
                encoding="utf-8", errors="ignore"
            )
            for raw_line in raw_txt.splitlines():
                line: str = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                rules.append(GitignoreRule(line))
        except Exception as exc:
            self.logger.warning("Impossible de lire %s : %s", ignore_file, exc)
        return rules
    def register_directory(self, current_dir: Path) -> None:
        """Charge les règles .gitignore et .exportignore de current_dir."""
        rules: List[GitignoreRule] = []
        if self.enabled:
            rules.extend(self._parse_ignore_file(current_dir / ".gitignore"))
        rules.extend(self._parse_ignore_file(current_dir / ".exportignore"))
        if rules:
            self._rules_by_dir[current_dir] = rules

    def is_ignored(self, target_path: Path, is_dir: bool = False) -> bool:
        """Évalue séquentiellement toutes les règles applicables."""
        if not self._rules_by_dir:
            return False

        ignored: bool = False
        ordered_dirs = sorted(
            self._rules_by_dir.keys(), key=lambda p: len(p.parts)
        )
        for base_dir in ordered_dirs:
            try:
                rel_path: str = target_path.relative_to(base_dir).as_posix()
            except ValueError:
                continue

            for rule in self._rules_by_dir[base_dir]:
                if rule.matches(rel_path, is_dir):
                    ignored = not rule.negated
        return ignored
