import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from ragidx.cli import main


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.notes = root / "notes"
        self.notes.mkdir()
        (self.notes / "cron.md").write_text(
            "# Cron jobs\n\nRun every hour.\n", encoding="utf-8"
        )
        self.db = root / "idx.db"

    def test_build_then_query(self):
        self.assertEqual(main(["build", str(self.notes), "--db", str(self.db)]), 0)
        buffer = StringIO()
        with redirect_stdout(buffer):
            code = main(["query", "cron", "--db", str(self.db)])
        self.assertEqual(code, 0)
        self.assertIn("cron.md", buffer.getvalue())

    def test_query_without_index_exits_two(self):
        self.assertEqual(main(["query", "cron", "--db", str(self.db)]), 2)

    def test_missing_notes_dir_exits_two(self):
        missing = self.notes / "absent"
        self.assertEqual(main(["build", str(missing), "--db", str(self.db)]), 2)

    def test_json_output(self):
        main(["build", str(self.notes), "--db", str(self.db)])
        buffer = StringIO()
        with redirect_stdout(buffer):
            code = main(["query", "cron", "--json", "--db", str(self.db)])
        self.assertEqual(code, 0)
        payload = json.loads(buffer.getvalue())
        self.assertEqual(len(payload), 1)
        self.assertGreater(payload[0]["score"], 0)

    def test_bad_top_k_exits_two(self):
        main(["build", str(self.notes), "--db", str(self.db)])
        self.assertEqual(main(["query", "cron", "-k", "0", "--db", str(self.db)]), 2)
