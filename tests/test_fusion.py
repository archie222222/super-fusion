"""Outline tests for the merge. Run with: python -m unittest discover tests"""

import os
import sys
import tempfile
import threading
from pathlib import Path
import unittest
from unittest.mock import patch

import fitz

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from superfusion.fusion import fuse


class OutlineTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def outline(self, *rows, missing=()):
        """Merge one-page PDFs described by (title, level, ticked) rows and
        return the outline as (level, title, page)."""
        entries = []
        for i, (title, level, ticked) in enumerate(rows):
            path = os.path.join(self.dir, f"{title}.pdf")
            if title not in missing:
                with fitz.open() as doc:
                    doc.new_page()
                    doc.save(path)
            entries.append({"seq": str(i), "path": path, "level": level,
                            "bookmark": ticked, "title": title})
        output = os.path.join(self.dir, "out.pdf")
        fuse(entries, output, threading.Event(), lambda tag, msg: None)
        with fitz.open(output) as doc:
            return [tuple(item) for item in doc.get_toc()]

    def test_outline_follows_nesting(self):
        self.assertEqual(
            self.outline(("A", 1, True), ("B", 2, True), ("C", 3, True), ("D", 1, True)),
            [(1, "A", 1), (2, "B", 2), (3, "C", 3), (1, "D", 4)])

    def test_child_of_unticked_parent_moves_up(self):
        self.assertEqual(
            self.outline(("A", 1, False), ("B", 2, True), ("C", 2, True)),
            [(1, "B", 2), (1, "C", 3)])

    def test_unticked_middle_level_is_skipped(self):
        self.assertEqual(
            self.outline(("A", 1, True), ("B", 2, False), ("C", 3, True)),
            [(1, "A", 1), (2, "C", 3)])

    def test_child_of_unticked_row_does_not_join_previous_branch(self):
        self.assertEqual(
            self.outline(("A", 1, True), ("B", 1, False), ("C", 2, True)),
            [(1, "A", 1), (1, "C", 3)])

    def test_child_of_missing_file_moves_up(self):
        self.assertEqual(
            self.outline(("A", 1, True), ("B", 2, True), missing=("A",)),
            [(1, "B", 1)])


class OutputTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "source.pdf"
        self.output = self.root / "merged.pdf"
        for path in (self.source, self.output):
            with fitz.open() as doc:
                doc.new_page().insert_text((40, 50), path.stem)
                doc.save(str(path))
        self.original = self.output.read_bytes()
        self.entries = [{"seq": "1", "path": str(self.source), "level": 1,
                         "bookmark": True, "title": "Sheet"}]
        self.cancel = threading.Event()

    def merge(self):
        return fuse(self.entries, str(self.output), self.cancel, lambda tag, msg: None)

    def assert_unchanged(self):
        self.assertEqual(self.output.read_bytes(), self.original)
        self.assertCountEqual(self.root.iterdir(), [self.source, self.output])

    def test_output_is_an_unticked_input(self):
        self.entries.append({"seq": "2", "path": str(self.output), "level": 1,
                             "bookmark": False, "title": ""})
        with self.assertRaisesRegex(ValueError, "input"):
            self.merge()
        self.assert_unchanged()

    def test_cancel_during_save_keeps_previous_output(self):
        self.entries[0]["bookmark"] = False  # no in-memory save for the outline
        save = fitz.Document.save

        def cancel_after_write(doc, path):
            save(doc, path)
            self.cancel.set()

        with patch.object(fitz.Document, "save", cancel_after_write):
            self.assertIsNone(self.merge())
        self.assert_unchanged()

    def test_failed_write_keeps_previous_output(self):
        self.entries[0]["bookmark"] = False

        def fail(doc, path):
            Path(path).write_bytes(b"partial")
            raise OSError("disk full")

        with patch.object(fitz.Document, "save", fail):
            with self.assertRaisesRegex(OSError, "disk full"):
                self.merge()
        self.assert_unchanged()

    def test_completed_merge_replaces_previous_output(self):
        self.assertEqual(self.merge(), 1)
        with fitz.open(str(self.output)) as doc:
            self.assertIn("source", doc[0].get_text())
            self.assertEqual(doc.get_toc(), [[1, "Sheet", 1]])
        self.assertCountEqual(self.root.iterdir(), [self.source, self.output])


if __name__ == "__main__":
    unittest.main()
