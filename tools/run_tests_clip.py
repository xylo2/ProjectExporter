# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Lanceur de tests unitaire de ProjectExporter déléguant à tests_runner."""

import os
import sys

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

REPO_ROOT: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR: str = os.path.join(REPO_ROOT, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

try:
    from tests_runner import run_cli
except ModuleNotFoundError:
    _SIBLING_SRC: str = os.path.join(os.path.dirname(REPO_ROOT), "TestsRunner", "src")
    if os.path.isdir(_SIBLING_SRC) and _SIBLING_SRC not in sys.path:
        sys.path.insert(0, _SIBLING_SRC)
    from tests_runner import run_cli


def main() -> int:
    """Exécute le lanceur de tests sur la racine du dépôt ProjectExporter."""
    return run_cli(project_root=REPO_ROOT, argv=sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
