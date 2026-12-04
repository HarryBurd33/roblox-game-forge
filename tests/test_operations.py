from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from scripts import lessons, liveops


class OperationsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def test_lesson_dedup_and_evidence_changes(self):
        source = self.root / "play.txt"
        source.write_text("first run", encoding="utf-8")
        with closing(sqlite3.connect(":memory:")) as db:
            def add():
                lessons.record(db, self.root, "touch controls", "Increase the tap target.", "play.txt")
            add()
            add()
            self.assertEqual(len(lessons.search(db, "target touch")), 1)
            self.assertEqual(lessons.search(db, "unrelated"), [])
            source.write_text("second run", encoding="utf-8")
            add()
            history = lessons.search(db, "")
            self.assertNotEqual(history[0]["digest"], history[1]["digest"])
            with self.assertRaises(ValueError):
                lessons.record(db, self.root, "x", "y", "../outside")

    def test_disjoint_windows_directions_missing_rates(self):
        a = self.root / "a.csv"
        b = self.root / "b.csv"
        header = "date,metric,successes,eligible\n"
        a.write_text(header + "2026-10-01,day1_retention,50,100\n2026-10-01,crashes,1,100\n", encoding="utf-8")
        b.write_text(header + "2026-10-08,day1_retention,10,100\n2026-10-08,crashes,2,100\n2026-10-08,extra,0,0\n", encoding="utf-8")
        rows = liveops.compare(a, b, {"crashes"})["metrics"]
        self.assertEqual([(r["metric"],r["status"],r["delta_pp"]) for r in rows],
                         [("day1_retention","investigate",-40),("crashes","investigate",1),("extra","missing observations",None)])
        with self.assertRaisesRegex(ValueError, "disjoint"):
            liveops.compare(b, b, set())
