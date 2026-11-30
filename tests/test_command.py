"""Тесты чистой логики QuickRsync (без GUI)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from quickrsync.core.command import (
    SyncOptions,
    build_command,
    describe_exit_code,
    validate_paths,
    with_trailing_slash,
)


class TrailingSlashTests(unittest.TestCase):
    def test_adds_slash(self) -> None:
        self.assertEqual(with_trailing_slash("/tmp/foo"), "/tmp/foo/")

    def test_keeps_existing_slash(self) -> None:
        self.assertEqual(with_trailing_slash("/tmp/foo/"), "/tmp/foo/")

    def test_root(self) -> None:
        self.assertEqual(with_trailing_slash("/"), "/")


class BuildCommandTests(unittest.TestCase):
    def test_default_command(self) -> None:
        command = build_command("/tmp/source", "/tmp/target")
        self.assertEqual(command.args, ("-avc", "/tmp/source/", "/tmp/target/"))
        self.assertEqual(command.display, "rsync -avc /tmp/source/ /tmp/target/")

    def test_dry_run_flag(self) -> None:
        command = build_command(
            "/tmp/source", "/tmp/target", SyncOptions(dry_run=True)
        )
        self.assertEqual(command.args[0], "-avnc")

    def test_optional_flags(self) -> None:
        command = build_command(
            "/tmp/source",
            "/tmp/target",
            SyncOptions(delete=True, progress=True),
        )
        self.assertEqual(
            command.args,
            (
                "-avc",
                "--delete",
                "--info=progress2",
                "/tmp/source/",
                "/tmp/target/",
            ),
        )

    def test_quotes_paths_with_spaces_in_preview(self) -> None:
        command = build_command("/tmp/исходная папка", "/tmp/целевая папка")
        self.assertEqual(command.args[-2], "/tmp/исходная папка/")
        self.assertIn("'/tmp/исходная папка/'", command.display)

    def test_keeps_cyrillic_paths_readable(self) -> None:
        command = build_command("/home/user/Документы", "/mnt/backup/Документы")
        self.assertNotIn("'", command.display)
        self.assertIn("/home/user/Документы/", command.display)

    def test_expands_home(self) -> None:
        command = build_command("~/source", "~/target")
        self.assertTrue(command.args[-2].startswith("/"))
        self.assertFalse(command.args[-2].startswith("~"))


class ValidationTests(unittest.TestCase):
    def test_empty_paths(self) -> None:
        self.assertIsNotNone(validate_paths("", ""))

    def test_missing_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target"
            target.mkdir()
            message = validate_paths(str(Path(tmp) / "missing"), str(target))
            self.assertIsNotNone(message)
            self.assertIn("не найдена", message or "")

    def test_source_is_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "file.txt"
            source.write_text("hello", encoding="utf-8")
            target = Path(tmp) / "target"
            target.mkdir()
            message = validate_paths(str(source), str(target))
            self.assertIsNotNone(message)
            self.assertIn("не является папкой", message or "")

    def test_same_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            message = validate_paths(tmp, tmp + "/")
            self.assertIsNotNone(message)
            self.assertIn("совпадают", message or "")

    def test_nested_destination(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            target = source / "backup"
            target.mkdir(parents=True)
            message = validate_paths(str(source), str(target))
            self.assertIsNotNone(message)
            self.assertIn("внутри исходной", message or "")

    def test_nested_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target"
            source = target / "source"
            source.mkdir(parents=True)
            message = validate_paths(str(source), str(target))
            self.assertIsNotNone(message)
            self.assertIn("внутри целевой", message or "")

    def test_valid_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            target = Path(tmp) / "target"
            source.mkdir()
            target.mkdir()
            self.assertIsNone(validate_paths(str(source), str(target)))


class ExitCodeTests(unittest.TestCase):
    def test_known_code(self) -> None:
        self.assertIn("частичный", describe_exit_code(23))

    def test_unknown_code(self) -> None:
        self.assertIn("неизвестная", describe_exit_code(99))


if __name__ == "__main__":
    unittest.main()
