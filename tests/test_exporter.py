# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de configuration, filtrage et manifeste de ProjectExporter."""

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
from project_exporter.gitignore import GitignoreRule  # noqa: E402


class TestProjectExporter(unittest.TestCase):
    """Vérifie le filtrage .gitignore/.exportignore, les surcharges et le manifeste."""

    def setUp(self) -> None:
        self.logger: logging.Logger = logging.getLogger("test_exporter")
        self.logger.addHandler(logging.NullHandler())

    def test_config_normalizes_extensions_and_cli_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_str:
            ini_file = Path(tmp_str) / "config.ini"
            ini_file.write_text(
                "[export]\nincluded_extensions = py, .json, MD\n"
                "included_exact_names = Makefile\n"
                "shared_docs_dir = D:\\custom_shared\n",
                encoding="utf-8",
            )
            cfg = ExporterConfig(config_path=ini_file, logger=self.logger)
            self.assertEqual(cfg.included_extensions, {".py", ".json", ".md"})
            self.assertEqual(cfg.included_exact_names, {"Makefile"})
            self.assertEqual(cfg.shared_docs_dir, r"D:\custom_shared")

            base_ws = Path(tmp_str) / "ws"
            nested_target = base_ws / "rep1" / "rep2" / "rep3"
            nested_target.mkdir(parents=True)
            resolved_name = ExporterConfig.resolve_export_project_name(
                nested_target, base_ws
            )
            self.assertEqual(resolved_name, "rep1_rep2_rep3")
            self.assertEqual(
                cfg.build_output_filename(resolved_name),
                "rep1_rep2_rep3_export.txt",
            )
            self.assertEqual(
                ExporterConfig.resolve_export_project_name(base_ws, base_ws),
                "ws",
            )

            self.assertEqual(
                cfg.build_output_filename("Mon Projet / v2!"),
                "Mon_Projet___v2_export.txt",
            )
            self.assertEqual(cfg.build_output_filename("///"), "project_export.txt")

            cfg.apply_cli_overrides(
                includes=["ts", ".tsx"], excludes=["*.spec.ts", ".map"], no_gitignore=True
            )
            self.assertEqual(cfg.included_extensions, {".ts", ".tsx"})
            self.assertEqual(cfg.included_exact_names, set())
            self.assertEqual(cfg.excluded_patterns, {"*.spec.ts", ".map"})
            self.assertFalse(cfg.respect_gitignore)

    def test_gitignore_rule_glob_and_char_classes(self) -> None:
        rule_brackets = GitignoreRule("log_[0-9].txt")
        self.assertTrue(rule_brackets.matches("log_1.txt", is_dir=False))
        self.assertTrue(rule_brackets.matches("sub/log_9.txt", is_dir=False))
        self.assertFalse(rule_brackets.matches("log_a.txt", is_dir=False))

        rule_negated_class = GitignoreRule("temp_[!a-c].py")
        self.assertTrue(rule_negated_class.matches("temp_z.py", is_dir=False))
        self.assertFalse(rule_negated_class.matches("temp_b.py", is_dir=False))

        rule_dir = GitignoreRule("build/")
        self.assertTrue(rule_dir.matches("build", is_dir=True))
        self.assertFalse(rule_dir.matches("build", is_dir=False))
    def test_export_negation_fallback_encoding_and_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_str:
            root = Path(tmp_str)

            (root / ".gitignore").write_text("*.log\n!important.log\n", encoding="utf-8")
            (root / "debug.log").write_text("ignored trace\n", encoding="utf-8")
            (root / "important.log").write_text("kept trace\n", encoding="utf-8")

            latin_file = root / "legacy_latin1.py"
            latin_file.write_bytes("# Commentaire café résumé\nx = 1\n".encode("latin-1"))

            sub_dir = root / "subpkg"
            sub_dir.mkdir()
            (sub_dir / ".gitignore").write_text("local_secret.py\n", encoding="utf-8")
            (sub_dir / "local_secret.py").write_text("SECRET = '123'\n", encoding="utf-8")
            long_lines: str = "\n".join(f"VAR_{idx} = {idx}" for idx in range(80)) + "\n"
            (sub_dir / "public.py").write_text(long_lines, encoding="utf-8")

            out_file = root / "out" / "result.txt"
            cfg = ExporterConfig(config_path=root / "missing.ini", logger=self.logger)
            cfg.included_extensions.add(".log")

            exporter = ProjectExporter(
                root_dir=root,
                config=cfg,
                output_file=out_file,
                script_path=root / "export_script.py",
                logger=self.logger,
            )

            count: int = exporter.export()
            self.assertEqual(count, 3)

            exported_text: str = out_file.read_text(encoding="utf-8")
            self.assertIn("=== EXPORT : COMPLET (code + tests) | 3 fichier(s) | 83 lignes | ~", exported_text)
            self.assertIn("- important.log (1l, ~", exported_text)
            self.assertIn("- legacy_latin1.py (2l, ~", exported_text)
            self.assertIn("- subpkg/public.py (80l, ~", exported_text)
            self.assertIn("[>75l]", exported_text)
            self.assertIn("--- important.log ---", exported_text)
            self.assertIn("--- legacy_latin1.py ---", exported_text)
            self.assertIn("café résumé", exported_text)
            self.assertIn("--- subpkg/public.py ---", exported_text)
            self.assertNotIn("debug.log", exported_text)
            self.assertNotIn("local_secret.py", exported_text)

    def test_exportignore_ancestor_without_git_and_no_gitignore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_str:
            repo_root = Path(tmp_str) / "tools"
            sub_proj = repo_root / "ChromeAI"
            sub_proj.mkdir(parents=True)

            (repo_root / ".exportignore").write_text(
                "ChromeAI/ignored_from_parent.py\n*.secret.py\n", encoding="utf-8"
            )
            (sub_proj / ".gitignore").write_text("git_ignored.py\n", encoding="utf-8")
            (sub_proj / "ignored_from_parent.py").write_text("X = 1\n", encoding="utf-8")
            (sub_proj / "token.secret.py").write_text("T = 2\n", encoding="utf-8")
            (sub_proj / "git_ignored.py").write_text("G = 3\n", encoding="utf-8")
            (sub_proj / "keep.py").write_text("OK = 4\n", encoding="utf-8")

            cfg = ExporterConfig(config_path=sub_proj / "missing.ini", logger=self.logger)
            cfg.respect_gitignore = False
            out_file = Path(tmp_str) / "out.txt"

            count = ProjectExporter(
                root_dir=sub_proj,
                config=cfg,
                output_file=out_file,
                script_path=Path(tmp_str) / "export_project.py",
                logger=self.logger,
            ).export()

            txt = out_file.read_text(encoding="utf-8")
            self.assertEqual(count, 2)
            self.assertIn("--- keep.py ---", txt)
            self.assertIn("--- git_ignored.py ---", txt)
            self.assertNotIn("ignored_from_parent.py", txt)
            self.assertNotIn("token.secret.py", txt)


if __name__ == "__main__":
    unittest.main()
