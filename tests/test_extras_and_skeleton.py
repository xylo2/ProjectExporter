# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires dédiés à extras.py et aux cas limites de skeleton.py."""

import logging
from pathlib import Path
import sys
import tempfile
import unittest

_REPO_ROOT: Path = Path(__file__).resolve().parents[1]
_SRC_DIR: str = str(_REPO_ROOT / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from project_exporter.config import ExporterConfig  # noqa: E402
from project_exporter.exporter import ProjectExporter  # noqa: E402
from project_exporter.skeleton import extract_skeleton  # noqa: E402


class TestExtrasAndSkeleton(unittest.TestCase):
    """Couvre collect_todo_extras et les cas limites de extract_skeleton."""

    def setUp(self) -> None:
        self.logger: logging.Logger = logging.getLogger("test_extras_skeleton")
        self.logger.addHandler(logging.NullHandler())

    def test_collect_todo_extras_root_and_subdirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "TODO.md").write_text("# Root TODO\n", encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs" / "TODO_CORE.md").write_text("# Core\n", encoding="utf-8")
            (root / "docs" / "NOTES.md").write_text("# Notes\n", encoding="utf-8")
            (root / "doc").mkdir()
            (root / "doc" / "todo_ui.md").write_text("# UI\n", encoding="utf-8")
            (root / "app.py").write_text("X = 1\n", encoding="utf-8")

            cfg = ExporterConfig(config_path=root / "missing.ini", logger=self.logger)
            cfg.excluded_patterns.add("*.md")
            cfg.excluded_dirs.add("out")

            out_selected = root / "out" / "out_sel.txt"
            cnt_sel = ProjectExporter(
                root, cfg, out_selected, root / "export_project.py", self.logger,
                include_extras=["docs/TODO_CORE.md"],
            ).export()
            txt_sel = out_selected.read_text(encoding="utf-8")
            self.assertEqual(cnt_sel, 2)
            self.assertIn("--- docs/TODO_CORE.md ---", txt_sel)
            self.assertNotIn("--- TODO.md ---", txt_sel)
            self.assertNotIn("todo_ui.md", txt_sel)

            out_all = root / "out" / "out_all.txt"
            cnt_all = ProjectExporter(
                root, cfg, out_all, root / "export_project.py", self.logger,
                include_extras=["TODO_ALL"],
            ).export()
            txt_all = out_all.read_text(encoding="utf-8")
            self.assertEqual(cnt_all, 4)
            self.assertIn("--- TODO.md ---", txt_all)
            self.assertIn("--- docs/TODO_CORE.md ---", txt_all)
            self.assertIn("--- doc/todo_ui.md ---", txt_all)
            self.assertNotIn("NOTES.md", txt_all)
    def test_extract_skeleton_edge_cases(self) -> None:
        invalid_py = "def broken(:\n    pass\n"
        self.assertEqual(extract_skeleton(".py", invalid_py), invalid_py)

        no_defs_py = "CONST_A = 1\nCONST_B = 2\n"
        self.assertEqual(extract_skeleton(".py", no_defs_py), no_defs_py)

        async_py = (
            "async def fetch_data(url: str) -> str:\n"
            "    return url\n\n"
            "class Service:\n"
            "    async def start(self) -> None:\n"
            "        pass\n"
        )
        skel_py = extract_skeleton(".py", async_py)
        self.assertIn("async def fetch_data(url: str) -> str: ...", skel_py)
        self.assertIn("class Service:", skel_py)
        self.assertIn("    async def start(self) -> None: ...", skel_py)

        no_sigs_js = "console.log('boot');\n"
        self.assertEqual(extract_skeleton(".js", no_sigs_js), no_sigs_js)

        ts_src = (
            "export interface UserPayload {\n  id: string;\n}\n"
            "export type Mode = 'fast' | 'safe';\n"
            "export class Engine {\n  run(): void {}\n}\n"
            "export function build(x: number): number {\n  return x;\n}\n"
            "const helper = (x: number): number => x * 2;\n"
        )
        skel_ts = extract_skeleton(".ts", ts_src)
        self.assertIn("export interface UserPayload {", skel_ts)
        self.assertIn("export type Mode = 'fast' | 'safe';", skel_ts)
        self.assertIn("export class Engine {", skel_ts)
        self.assertIn("export function build(x: number): number {", skel_ts)
        self.assertIn("const helper = (x: number): number => x * 2;", skel_ts)

if __name__ == "__main__":
    unittest.main()
