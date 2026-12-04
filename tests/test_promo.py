from array import array
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import promo


class PromoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.ffmpeg = promo.find_ffmpeg()
            cls.ffprobe = promo.find_ffprobe(cls.ffmpeg)
        except ValueError as exc:
            raise unittest.SkipTest(str(exc))
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.folder = Path(cls.temp.name)
        cls.first = cls.folder / "red silent.mp4"
        cls.second = cls.folder / "blue + tone.mp4"
        cls.music = cls.folder / "tone.wav"
        base = [cls.ffmpeg, "-v", "error", "-f", "lavfi", "-i"]
        subprocess.run(base + ["color=c=red:s=120x80:r=30:d=1", "-c:v", "libx264", str(cls.first)],
                       check=True, timeout=15)
        subprocess.run(base + ["color=c=blue:s=140x96:r=30:d=1", "-f", "lavfi", "-i",
                               "sine=frequency=440:duration=1", "-c:v", "libx264", "-c:a", "aac",
                               str(cls.second)], check=True, timeout=15)
        subprocess.run(base + ["sine=frequency=880:duration=0.2", str(cls.music)], check=True, timeout=15)
        cls.shots = [(cls.first, "0.1", "0.4"), (cls.second, "0", "0.4")]

    def pixel(self, path, time, x=540, y=960):
        data = subprocess.check_output([self.ffmpeg, "-v", "error", "-ss", str(time), "-i", str(path),
                                        "-vf", f"crop=2:2:{x}:{y},scale=1:1", "-frames:v", "1", "-f",
                                        "rawvideo", "-pix_fmt", "rgb24", "-"], timeout=15)
        self.assertEqual(len(data), 3)
        return tuple(data)

    def test_actual_eight_edits_and_streams(self):
        for style in promo.STYLES:
            with self.subTest(style=style):
                out = self.folder / (style + ".mp4")
                audio = self.music if style == "instant-replay" else None
                result = promo.render(self.shots, style, out, audio)
                streams = promo.media_streams(self.ffprobe, out)
                video, sound = streams
                self.assertEqual((video["codec_name"], video["width"], video["height"]), ("h264", 1080, 1920))
                self.assertEqual(sound["codec_name"], "aac")
                expected = {"quick-cuts": 16, "slow-finale": 36, "instant-replay": 48}.get(style, 24)
                self.assertAlmostEqual(int(video["nb_frames"]), expected, delta=1)
                self.assertAlmostEqual(float(sound["duration"]), expected / 30, delta=0.05)
                self.assertEqual(result["shots"], 3 if style == "instant-replay" else 2)
                pixel = self.pixel(out, 0.1)
                if style == "payoff-first":
                    self.assertGreater(pixel[2], pixel[0] + 100)
                elif style == "retro":
                    self.assertLess(max(pixel) - min(pixel), 5)
                elif style == "fade-through-black":
                    self.assertLess(max(self.pixel(out, 0)), 12)
                else:
                    self.assertGreater(pixel[0], pixel[2] + 100)
                if style in ("walkthrough", "focus-crop"):
                    corner = self.pixel(out, 0.1, x=10, y=10)
                    self.assertEqual(corner[0] > 150, style == "focus-crop")
                    self.assertGreater(self.pixel(out, 0.55)[2], 150)

    def test_delayed_game_audio_remains_in_sync_and_silent_tail_is_preserved(self):
        source = self.folder / "delayed.mp4"
        subprocess.run([self.ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=s=80x80:r=30:d=2",
                        "-itsoffset", "0.7", "-f", "lavfi", "-i", "sine=frequency=440:duration=0.5",
                        "-c:v", "libx264", "-c:a", "aac", str(source)], check=True, timeout=15)
        out = self.folder / "audio-timing.mp4"
        promo.render([(source, 0.2, 1.3), (source, 1.5, 0.4)], "walkthrough", out)
        data = subprocess.check_output([self.ffmpeg, "-v", "error", "-i", str(out), "-map", "0:a",
                                        "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], timeout=15)
        pcm = array("h")
        pcm.frombytes(data)
        if sys.byteorder != "little":
            pcm.byteswap()
        def peak(a, b):
            return max(abs(sample) for sample in pcm[round(8000*a):round(8000*b)])
        self.assertLess(peak(0.05, 0.4), 100)
        self.assertGreater(peak(0.6, 0.85), 600)
        self.assertLess(peak(1.35, 1.65), 100)

    def test_one_frame_shot_preserved_in_retro(self):
        out = self.folder / "short-retro.mp4"
        result = promo.render([(self.first, 0, 1/30), (self.second, 0, 1/30)], "retro", out)
        self.assertEqual(result["frames"], 2)

    def test_failed_second_shot_preserves_directory(self):
        out = self.folder / "broken.mp4"
        before = set(self.folder.iterdir())
        with self.assertRaisesRegex(ValueError, "Too little video"):
            promo.render([self.shots[0], (self.second, 8, 0.4)], "walkthrough", out)
        self.assertEqual(before, set(self.folder.iterdir()))

    def test_existing_or_concurrently_created_destination_is_preserved(self):
        out = self.folder / "reserved.mp4"
        out.write_bytes(b"original")
        with self.assertRaisesRegex(ValueError, "exists"):
            promo.render(self.shots, "walkthrough", out)
        self.assertEqual(out.read_bytes(), b"original")
        raced = self.folder / "raced.mp4"
        real_link = promo.os.link

        def concurrent_save(source, target):
            target.write_bytes(b"other render")
            real_link(source, target)

        with patch.object(promo.os, "link", side_effect=concurrent_save), self.assertRaises(FileExistsError):
            promo.render(self.shots, "walkthrough", raced)
        self.assertEqual(raced.read_bytes(), b"other render")

    def test_rejects_bad_intervals_and_audio(self):
        for start, length in [(0, -1), (-1, 1), (0, "nan"), ("inf", 1)]:
            with self.subTest(start=start, length=length), self.assertRaises(ValueError):
                promo.edit_list([self.shots[0], (self.second, start, length)], "walkthrough")
        with self.assertRaisesRegex(ValueError, "audio stream"):
            promo.render(self.shots, "walkthrough", self.folder / "bad-audio.mp4", self.first)
