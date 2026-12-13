import tempfile
import unittest
from pathlib import Path

from ragidx.index import build_index, search, tokenize

NOTES = {
    "cron.md": "# Cron jobs\n\nCron jobs run on a schedule. Use crontab -e to edit entries.\n",
    "deploy.txt": "Deploy notes\n\nRestart the service after changing the schedule.\n",
    "python.md": "# Python tips\n\nUse pathlib for file paths instead of string joins.\n",
}


def make_notes(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for name, text in NOTES.items():
        (root / name).write_text(text, encoding="utf-8")
    return root


class TokenizeTest(unittest.TestCase):
    def test_drops_stopwords_and_short_tokens(self):
        self.assertEqual(tokenize("The cron jobs a run"), ["cron", "jobs", "run"])

    def test_splits_punctuation_and_lowercases(self):
        self.assertEqual(tokenize("Cron-Jobs, crontab!"), ["cron", "jobs", "crontab"])


class BuildTest(unittest.TestCase):
    def test_counts_indexed_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            notes = make_notes(Path(tmp) / "notes")
            db = Path(tmp) / "idx.db"
            self.assertEqual(build_index(notes, db), 3)
            self.assertTrue(db.exists())

    def test_missing_directory_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                build_index(Path(tmp) / "absent", Path(tmp) / "idx.db")


class SearchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.notes = make_notes(root / "notes")
        self.db = root / "idx.db"
        build_index(self.notes, self.db)

    def test_ranks_matching_note_first(self):
        hits = search(self.db, "cron schedule", limit=2)
        self.assertTrue(hits)
        self.assertIn("cron.md", hits[0].path)
        self.assertGreater(hits[0].score, 0)

    def test_respects_limit(self):
        self.assertEqual(len(search(self.db, "schedule", limit=1)), 1)

    def test_empty_query_returns_nothing(self):
        self.assertEqual(search(self.db, "   "), [])

    def test_unknown_term_returns_nothing(self):
        self.assertEqual(search(self.db, "kubernetes"), [])
