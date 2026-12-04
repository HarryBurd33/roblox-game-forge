from contextlib import redirect_stdout
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import market


def snapshot(identifier, timestamp, playing, visits):
    return {
        "observed_utc": timestamp,
        "source": f"https://games.roblox.com/v1/games?universeIds={identifier}",
        "game": {"id": identifier, "name": "Public test \x1b[0m🐦", "playing": playing, "visits": visits},
    }


class FixedClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 1, 1, 4, tzinfo=timezone.utc).astimezone(tz)


class MarketTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.database = self.folder / "watch #1" / "history.sqlite3"

    def test_record_reports_partial_errors_and_deduplicates_input(self):
        samples = [snapshot(2, "2026-01-01T03:00:00Z", 0, 100), OSError("test outage"),
                   snapshot(4, "2026-01-01T03:01:00+00:00", True, 0)]
        stream = io.StringIO()
        with patch.object(market, "snapshot", side_effect=samples) as read, redirect_stdout(stream):
            status = market.main(["record", "--db", str(self.database), "2", "3", "2", "4"])
        self.assertEqual(status, 1)
        self.assertEqual([call.args for call in read.call_args_list], [(2,), (3,), (4,)])
        self.assertNotIn("\x1b", stream.getvalue())
        self.assertTrue(stream.getvalue().isascii())
        attempts = json.loads(stream.getvalue())["attempts"]
        self.assertEqual([attempt["outcome"] for attempt in attempts], ["sampled", "failed", "incomplete"])
        self.assertEqual(attempts[0]["concurrent_players"], 0)
        self.assertEqual(attempts[1]["error"], "OSError: test outage")
        self.assertEqual(attempts[2]["missing_metrics"], ["concurrent_players"])
        report = market.history(self.database, [4, 9, 9])
        self.assertEqual(report["unrecorded_universe_ids"], [9])
        self.assertEqual(report["games"][0]["attempts"], attempts[2:])

    def test_history_reports_exact_per_metric_intervals_and_missing_attempts(self):
        start = snapshot(2, "2026-01-01T05:00:00.123456+02:00", 7, 100)
        middle = snapshot(2, "2026-01-01T04:30:00Z", None, 125)
        end = snapshot(2, "2026-01-01T05:00:00.123456Z", 12, 122)
        with patch.object(market, "snapshot", side_effect=[start, OSError("busy"), middle, end]), \
                patch.object(market, "datetime", FixedClock):
            for _ in range(4):
                market.record(self.database, [2])
        game = market.history(self.database, [])["games"][0]
        concurrent = game["concurrent_players"]
        self.assertEqual(concurrent["omitted_attempts"], 2)
        self.assertEqual(concurrent["intervals"], [{
            "from_utc": "2026-01-01T03:00:00.123456+00:00", "to_utc": "2026-01-01T05:00:00.123456+00:00",
            "elapsed_seconds": 7200.0, "from_value": 7, "to_value": 12, "delta": 5,
            "omitted_attempts_between": 2, "counter_decreased": False,
        }])
        visits = game["total_visits"]["intervals"]
        self.assertEqual([item["delta"] for item in visits], [25, -3])
        self.assertEqual([item["omitted_attempts_between"] for item in visits], [1, 0])
        self.assertTrue(visits[-1]["counter_decreased"])

    def test_no_intervals_before_two_distinct_sample_times(self):
        with self.assertRaisesRegex(ValueError, "does not exist"):
            market.history(self.database, [])
        self.assertFalse(self.database.exists())
        with patch.object(market, "snapshot", return_value=snapshot(2, "2026-01-01T03:00:00Z", 0, 3)):
            market.record(self.database, [2])
            self.assertEqual(market.history(self.database, [])["games"][0]["total_visits"]["intervals"], [])
            market.record(self.database, [2])
        visits = market.history(self.database, [])["games"][0]["total_visits"]
        self.assertEqual(visits["sample_count"], 2)
        self.assertEqual(visits["same_timestamp_pairs_omitted"], 1)
        self.assertEqual(visits["intervals"], [])

    def test_pitches_keep_reason_and_evidence_and_tie_by_name(self):
        first = self.pitch("Canopy", 3, 2, 2)
        second = self.pitch("Brook", 0, 4, 3)
        report = self.compare([first, second])
        first_placed, second_placed = report["pitches"]
        self.assertEqual((first_placed["name"], second_placed["name"]), ("Brook", "Canopy"))
        self.assertEqual((first_placed["score"], second_placed["score"]), (7, 7))
        self.assertEqual(second_placed["ratings"]["evidence"], first["evidence"])
        self.assertEqual(second_placed["evidence_references"], first["evidence_references"])
        self.assertEqual(second_placed["uncertainty"], first["uncertainty"])

    def test_pitches_reject_unsupported_evidence_and_invalid_ratings(self):
        first = self.pitch("Canopy", 2, 3, 2)
        second = self.pitch("Brook", 0, 4, 3)
        first["evidence_references"] = []
        with self.assertRaisesRegex(ValueError, "evidence reference"):
            self.compare([first, second])
        first["evidence"]["rating"] = True
        with self.assertRaisesRegex(ValueError, "integer from 0 to 4"):
            self.compare([first, second])

    @staticmethod
    def pitch(name, evidence, feasibility, clarity):
        return {
            "name": name, "pitch": "Deliver parcels through a shifting canyon.",
            "evidence": {"rating": evidence, "reason": "Two first-session tests."},
            "feasibility": {"rating": feasibility, "reason": "One route planned."},
            "clarity": {"rating": clarity, "reason": "The goal is visible from spawn."},
            "evidence_references": ["playtest-notes.md, 2026-01-01"] if evidence else [],
            "uncertainty": "Return play is untested.", "next_test": "Observe a first-time player.",
        }

    def compare(self, pitches):
        source = self.folder / "pitches.json"
        source.write_text(json.dumps(pitches), encoding="utf-8-sig")
        return market.compare_pitches(source)
