import json
from pathlib import Path
import tempfile
import unittest
from scripts import trace


class TraceTests(unittest.TestCase):
    def test_comparison_distinguishes_state_types_runs_and_missing_checkpoints(self):
        steps = [dict(id="empty", input="Walk onto gold", player={"score": 0}, server={"awarded": False})]
        first = dict(scenario="delivery", input_profile="desktop", revision="A", run_id="1", steps=steps)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"trace.json"
            p.write_text(json.dumps(first), encoding="utf-8")
            second = trace.read_trace(p)
            self.assertEqual(first, second)
            with self.assertRaisesRegex(ValueError, "separately"):
                trace.compare(first,second)
            second.update(run_id="2", revision="B")
            self.assertIsNone(trace.compare(first,second))
            second["steps"][0]["server"]["awarded"] = 0
            self.assertIn("server.awarded", trace.compare(first,second))
            second["steps"][0]["server"].clear()
            p.write_text(json.dumps(second), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unverified server"):
                trace.read_trace(p)
