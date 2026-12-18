# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Package project_exporter : configuration, filtrage .gitignore et export consolidé."""

from project_exporter.config import ExporterConfig
from project_exporter.exporter import ProjectExporter
from project_exporter.gitignore import GitignoreManager, GitignoreRule
from project_exporter.walker import ProjectTreeWalker

__version__: str = "0.1.0"
__all__ = [
    "__version__",
    "ExporterConfig",
    "GitignoreRule",
    "GitignoreManager",
    "ProjectTreeWalker",
    "ProjectExporter",
]
