from argparse import Namespace
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.production import cohort_report, find_ffmpeg, render_media, snapshot


class ProductionTests(unittest.TestCase):
    def report(self, rows):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.csv"
            path.write_text("date,metric,successes,eligible\n" + rows, encoding="utf8")
            return cohort_report(path)["metrics"][0]

    def test_pool_counts_and_skip_zero_opportunity(self):
        metric = self.report("2026-01-03,step,0,0\n2026-01-02,step,1,2\n2026-01-01,step,8,10\n")
        self.assertEqual(metric["pooled_percent"], 75)
        self.assertEqual(metric["first_to_last_observed_pp"], -30)
        self.assertEqual(metric["comparison_dates"], ["2026-01-01", "2026-01-02"])

    def test_no_data_and_duplicate_rows(self):
        self.assertIsNone(self.report("2026-01-01,step,0,0\n")["pooled_percent"])
        with self.assertRaises(ValueError):
            self.report("2026-01-01,step,0,0\n2026-01-01,step,0,0\n")
        with self.assertRaises(ValueError):
            self.report("2026-01-01,step,5,4\n")

    def test_public_snapshot_rejects_different_universe(self):
        with patch("scripts.production.urlopen", return_value=io.BytesIO(b'{"data":[{"id":1}]}')):
            with self.assertRaisesRegex(ValueError, "No public"):
                snapshot(2)

    def test_public_snapshot_minimizes_fields(self):
        with patch("scripts.production.urlopen", return_value=io.BytesIO(b'{"data":[{"id":2,"playing":0,"other":4}]}')):
            game = snapshot(2)["game"]
        self.assertEqual(game["playing"], 0)
        self.assertIsNone(game["visits"])
        self.assertNotIn("other", game)

    def test_audio_tail_cannot_be_exported_as_gameplay(self):
        try:
            ffmpeg = find_ffmpeg()
        except ValueError:
            self.skipTest("Optional media encoder unavailable")
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "mixed.mp4"
            output = Path(folder) / "promo.mp4"
            subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=size=96x64:rate=10:duration=0.4",
                            "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "2",
                            "-c:v", "libx264", "-c:a", "aac", str(source)], check=True, timeout=30)
            args = Namespace(input=source, out=output, start=1.0, seconds=0.4, kind="promo", ffmpeg=ffmpeg)
            with self.assertRaisesRegex(ValueError, "No video frames"):
                render_media(args)
            self.assertFalse(output.exists())

    def test_studio_screenshot_renders_without_seeking_away_its_only_frame(self):
        try:
            ffmpeg = find_ffmpeg()
        except ValueError:
            self.skipTest("Optional media encoder unavailable")
        screenshot = Path(__file__).resolve().parents[1] / "docs/evidence/camp-delivery-playtest.jpg"
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "thumb.png"
            args = Namespace(input=screenshot, out=output, start=0, seconds=15, kind="thumbnail", ffmpeg=ffmpeg)
            self.assertEqual(render_media(args)["pixels"], [1920, 1080])
            self.assertEqual(output.read_bytes()[:8], bytes.fromhex("89504e470d0a1a0a"))
