# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests complémentaires couvrant modes d'export, TODO, contrats et CLI."""

import importlib.util
import logging
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

_REPO_ROOT: Path = Path(__file__).resolve().parents[1]
_SRC_DIR: str = str(_REPO_ROOT / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from project_exporter.config import ExporterConfig  # noqa: E402
from project_exporter.exporter import ProjectExporter  # noqa: E402
from project_exporter.gitignore import GitignoreManager  # noqa: E402
from project_exporter.skeleton import extract_paths_from_log  # noqa: E402


class TestExporterExtra(unittest.TestCase):
    """Tests complémentaires couvrant les modes d'export et contrats frères."""

    def setUp(self) -> None:
        self.logger: logging.Logger = logging.getLogger("test_exporter_extra")
        self.logger.addHandler(logging.NullHandler())

    def test_config_missing_section_and_custom_template(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            ini_path = Path(tmp_dir) / "bad.ini"
            ini_path.write_text("[other]\nkey = val\n", encoding="utf-8")
            cfg = ExporterConfig(config_path=ini_path, logger=self.logger)
            cfg.output_filename = "archive.txt"
            self.assertEqual(cfg.build_output_filename("demo"), "demo_archive.txt")

    def test_export_includes_sibling_interface_docs(self) -> None:
        with tempfile.TemporaryDirectory() as ws_str:
            ws = Path(ws_str)
            proj_a = ws / "AnonVault"
            proj_a.mkdir()
            (proj_a / "main.py").write_text("x = 1\n", encoding="utf-8")

            lib_b = ws / "ContactsNormalizer"
            (lib_b / "docs").mkdir(parents=True)
            (lib_b / "docs" / "CONTACTS_NORMALIZER_INTERFACE.md").write_text(
                "# Contrat Contacts\n", encoding="utf-8"
            )
            (lib_b / "docs" / "OTHER.md").write_text("# Ignoré\n", encoding="utf-8")

            lib_c = ws / "AudioTranscriber"
            (lib_c / "doc").mkdir(parents=True)
            (lib_c / "doc" / "audio_interface.md").write_text(
                "# Contrat Audio\n", encoding="utf-8"
            )

            cfg = ExporterConfig(config_path=ws / "missing.ini", logger=self.logger)
            out_file = ws / "export.txt"
            cnt = ProjectExporter(
                proj_a, cfg, out_file, ws / "export_project.py", self.logger,
                export_mode="skeleton", path_prefix="AnonVault",
            ).export()
            txt = out_file.read_text(encoding="utf-8")
            self.assertEqual(cnt, 3)
            self.assertIn("--- AnonVault/main.py ---", txt)
            self.assertIn(
                "--- AnonVault/../ContactsNormalizer/docs/CONTACTS_NORMALIZER_INTERFACE.md ---",
                txt,
            )
            self.assertIn("# Contrat Contacts", txt)
            self.assertIn(
                "--- AnonVault/../AudioTranscriber/doc/audio_interface.md ---", txt
            )
            self.assertNotIn("OTHER.md", txt)

    def test_export_modes_code_tests_skeleton_and_root_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            out_dir = root / "out"
            (root / "launch.bat").write_text("@echo off\npython app.py\n", encoding="utf-8")
            (root / "run.sh").write_text("#!/usr/bin/env bash\npython3 app.py\n", encoding="utf-8")
            (root / "setup.ps1").write_text("Write-Host 'setup'\n", encoding="utf-8")
            (root / "pyproject.toml").write_text("[project]\nname = 'demo'\n", encoding="utf-8")
            (root / "app.py").write_text(
                "import os\n\nclass Demo:\n    def run(self):\n        return 1\n",
                encoding="utf-8",
            )
            (root / "script.js").write_text(
                "function hello(a) {\n  return a;\n}\n", encoding="utf-8"
            )
            (root / "pkg_sub").mkdir()
            (root / "pkg_sub" / "worker.py").write_text("def work():\n    return 2\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_app.py").write_text("assert True\n", encoding="utf-8")
            cfg = ExporterConfig(config_path=root / "missing.ini", logger=self.logger)

            out_code = out_dir / "code_only.txt"
            cnt_code = ProjectExporter(
                root, cfg, out_code, root / "export_project.py", self.logger,
                export_mode="code", include_subpaths=["pkg_sub"],
            ).export()
            txt_code = out_code.read_text(encoding="utf-8")
            self.assertEqual(cnt_code, 1)
            self.assertIn("PARTIEL — CODE UNIQUEMENT", txt_code)
            self.assertIn("--- pkg_sub/worker.py ---", txt_code)
            self.assertNotIn("--- tests/test_app.py ---", txt_code)

            out_tests = out_dir / "tests_only.txt"
            cnt_tests = ProjectExporter(
                root, cfg, out_tests, root / "export_project.py", self.logger,
                export_mode="tests",
            ).export()
            txt_tests = out_tests.read_text(encoding="utf-8")
            self.assertEqual(cnt_tests, 7)
            self.assertIn("PARTIEL — TESTS UNIQUEMENT", txt_tests)
            for root_name in ("launch.bat", "run.sh", "setup.ps1", "pyproject.toml"):
                self.assertIn(f"--- {root_name} ---", txt_tests)
            self.assertIn("--- tests/test_app.py ---", txt_tests)
            self.assertNotIn("--- pkg_sub/worker.py ---", txt_tests)
            out_skel = out_dir / "skel.txt"
            cnt_skel = ProjectExporter(
                root, cfg, out_skel, root / "export_project.py", self.logger,
                export_mode="skeleton",
            ).export()
            txt_skel = out_skel.read_text(encoding="utf-8")
            self.assertIn("--- launch.bat ---", txt_skel)
            self.assertIn("--- run.sh ---", txt_skel)
            self.assertIn("def run(self): ...", txt_skel)
            self.assertIn("function hello(a) {", txt_skel)
            self.assertGreaterEqual(cnt_skel, 7)

    def test_extract_paths_from_log_resolves_src_and_filters_strictly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "README.md").write_text("# Root\n", encoding="utf-8")
            (root / "src" / "demo").mkdir(parents=True)
            (root / "src" / "demo" / "alpha.py").write_text("x = 1\n", encoding="utf-8")
            (root / "src" / "demo" / "beta.py").write_text("y = 2\n", encoding="utf-8")
            log_file = root / "summary.log"
            log_file.write_text(
                "Fonctions à surveiller :\n"
                "  - demo/alpha.py::fn_a (36 lignes)\n"
                "  - demo/alpha.py::fn_b (40 lignes)\n",
                encoding="utf-8",
            )
            paths = extract_paths_from_log(log_file, root_dir=root)
            self.assertEqual(paths, ["src/demo/alpha.py"])
            cfg = ExporterConfig(config_path=root / "missing.ini", logger=self.logger)
            out_file = root / "out.txt"
            cnt = ProjectExporter(
                root, cfg, out_file, root / "export_project.py", self.logger,
                export_mode="code", include_subpaths=paths, include_extras=[],
            ).export()
            txt = out_file.read_text(encoding="utf-8")
            self.assertEqual(cnt, 1)
            self.assertIn("--- src/demo/alpha.py ---", txt)
            self.assertNotIn("--- README.md ---", txt)
            self.assertNotIn("--- src/demo/beta.py ---", txt)

    def test_exporter_includes_script_path_when_inside_project(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            script_file = root / "export_project.py"
            script_file.write_text("X = 1\n", encoding="utf-8")
            cfg = ExporterConfig(config_path=root / "missing.ini", logger=self.logger)
            out_file = root / "out.txt"
            cnt = ProjectExporter(
                root, cfg, out_file, script_file, self.logger
            ).export()
            self.assertEqual(cnt, 1)
            self.assertIn(
                "--- export_project.py ---", out_file.read_text(encoding="utf-8")
            )

    def test_exporter_exclusions_and_gitignore_wildcards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / ".gitignore").write_text(
                "# comment\ndocs/**\n**/cache_dir/\n?temp.py\n", encoding="utf-8"
            )
            (root / "docs").mkdir()
            (root / "docs" / "readme.md").write_text("ignored\n", encoding="utf-8")
            (root / "pkg" / "cache_dir").mkdir(parents=True)
            (root / "pkg" / "cache_dir" / "item.py").write_text(
                "ignored\n", encoding="utf-8"
            )
            (root / "atemp.py").write_text("ignored\n", encoding="utf-8")
            (root / "keep.py").write_text("OK = 1\n", encoding="utf-8")
            (root / "skip.tmp").write_text("skip\n", encoding="utf-8")

            out_file = root / "demo_export.txt"
            out_file.write_text("stale\n", encoding="utf-8")
            cfg = ExporterConfig(config_path=root / "missing.ini", logger=self.logger)
            cfg.excluded_patterns.add(".tmp")

            exp = ProjectExporter(
                root_dir=root, config=cfg, output_file=out_file,
                script_path=root / "export_project.py", logger=self.logger,
            )
            self.assertFalse(exp.is_target_file(Path(tmp_dir).parent / "outside.py"))
            self.assertEqual(exp.export(), 1)
            self.assertIn("--- keep.py ---", out_file.read_text(encoding="utf-8"))

            gi_disabled = GitignoreManager(root_dir=root, logger=self.logger, enabled=False)
            gi_disabled.register_directory(root)
            self.assertFalse(gi_disabled.is_ignored(root / "atemp.py"))

    def test_export_project_cli_nested_path_and_include_shared(self) -> None:
        cli_script = _REPO_ROOT / "export_project.py"
        if not cli_script.is_file():
            self.skipTest("export_project.py absent")
        with tempfile.TemporaryDirectory() as tmp_dir:
            ws = Path(tmp_dir)
            shared_dir = ws / "shared"
            (shared_dir / "nested_sub").mkdir(parents=True)
            (shared_dir / "INSTRUCTIONS_IA.md").write_text(
                "# Regles IA\n", encoding="utf-8"
            )
            (shared_dir / "nested_sub" / "IGNORED.md").write_text(
                "# Sous-dossier ignore\n", encoding="utf-8"
            )
            (shared_dir / "script.ps1").write_text("Write-Host 1\n", encoding="utf-8")

            proj = ws / "rep1" / "rep2"
            (proj / "sub_a").mkdir(parents=True)
            (proj / "sub_b").mkdir(parents=True)
            (proj / "sub_a" / "main.py").write_text("x = 42\n", encoding="utf-8")
            (proj / "sub_b" / "other.py").write_text("y = 99\n", encoding="utf-8")

            ini_path = ws / "config.ini"
            ini_path.write_text(
                f"[export]\nshared_docs_dir = {shared_dir}\n", encoding="utf-8"
            )

            argv_ok = [
                "export_project.py", "rep1/rep2", "--config", str(ini_path),
                "-m", "full", "--subpaths", "sub_a", "--include-shared",
                "-i", "py", "-e", "*.bak", "--no-gitignore", "-v",
            ]
            old_cwd = os.getcwd()
            os.chdir(ws)
            try:
                with patch.object(sys, "argv", argv_ok):
                    spec = importlib.util.spec_from_file_location("__main__", str(cli_script))
                    assert spec and spec.loader
                    mod = importlib.util.module_from_spec(spec)
                    try:
                        spec.loader.exec_module(mod)
                    except SystemExit as exc:
                        self.assertIn(exc.code, (0, None))
            finally:
                os.chdir(old_cwd)

            auto_out = ws / "rep1_rep2_export.txt"
            self.assertTrue(auto_out.is_file())
            txt = auto_out.read_text(encoding="utf-8")
            self.assertIn("--- sub_a/main.py ---", txt)
            self.assertNotIn("--- sub_b/other.py ---", txt)
            self.assertIn("--- ../../shared/INSTRUCTIONS_IA.md ---", txt)
            self.assertIn("# Regles IA", txt)
            self.assertNotIn("IGNORED.md", txt)
            self.assertNotIn("script.ps1", txt)


if __name__ == "__main__":
    unittest.main()
