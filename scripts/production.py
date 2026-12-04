#!/usr/bin/env python3
"""Local launch media, public game snapshots and cohort-rate analysis for Roblox."""
import argparse
import csv
from collections import defaultdict
from datetime import date, datetime, timezone
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.request import Request, urlopen


SIZES = {"thumbnail": (1920, 1080), "icon": (512, 512), "promo": (1080, 1920)}
PERCENT_METRICS = {
    "day1_retention": "Test the first session and whether a returning player has a reason to come back.",
    "tutorial_completion": "Observe a first-time player and inspect the first step where players drop off.",
    "play_through": "Compare the thumbnail promise with the first playable moment.",
    "payer_conversion": "Inspect whether the offer and its value are clear during normal play.",
}


def cohort_report(source):
    """Input is daily, disjoint cohort counts. A zero denominator is missing exposure."""
    by_metric = defaultdict(dict)
    with source.open(encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader(handle)
        required = {"date", "metric", "successes", "eligible"}
        if not required.issubset(rows.fieldnames or []):
            raise ValueError("CSV needs date,metric,successes,eligible. See docs/production-tools.md.")
        for i, row in enumerate(rows, 2):
            try:
                day = date.fromisoformat(row["date"].strip())
                metric = row["metric"].strip()
                hits = int(row["successes"])
                eligible = int(row["eligible"])
                if not metric or not 0 <= hits <= eligible or day in by_metric[metric]:
                    raise ValueError("invalid counts, empty metric, or duplicate date/metric")
            except (ValueError, TypeError, AttributeError) as exc:
                raise ValueError(f"CSV row {i}: {exc}") from exc
            by_metric[metric][day] = (hits, eligible)
    if not by_metric:
        raise ValueError("CSV contains no observations.")
    report = []
    for metric, days in sorted(by_metric.items()):
        observations = sorted(days.items())
        hits = sum(pair[0] for _, pair in observations)
        eligible = sum(pair[1] for _, pair in observations)
        measured = [(day, h / n) for day, (h, n) in observations if n]
        change = None
        if len(measured) >= 2:
            change = round(100 * (measured[-1][1] - measured[0][1]), 2)
        report.append({
            "metric": metric, "first_date": str(observations[0][0]),
            "last_date": str(observations[-1][0]), "observations": len(days),
            "successes": hits, "eligible": eligible,
            "pooled_percent": round(hits * 100 / eligible, 2) if eligible else None,
            "first_to_last_observed_pp": change,
            "comparison_dates": [str(measured[0][0]), str(measured[-1][0])] if len(measured) >= 2 else [],
            "suggested_investigation": PERCENT_METRICS.get(metric) if measured else None,
        })
    return {"source": source.name, "metrics": report,
            "interpretation": "Changes are descriptive. Compare cohort sizes and dates before testing a cause."}


def snapshot(universe_id):
    if not 0 < universe_id <= 2**63 - 1:
        raise ValueError("Enter a positive numeric universe ID from Creator Dashboard.")
    url = f"https://games.roblox.com/v1/games?universeIds={universe_id}"
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "Roblox-Game-Forge/1"})
    with urlopen(request, timeout=12) as response:
        data = json.loads(response.read(1_000_000))
    games = data.get("data") if isinstance(data, dict) else None
    if not isinstance(games, list):
        raise ValueError("Roblox returned an unexpected response.")
    game = next((item for item in games if isinstance(item, dict) and item.get("id") == universe_id), None)
    if game is None:
        raise ValueError("No public result for that universe ID.")
    return {"observed_utc": datetime.now(timezone.utc).isoformat(), "source": url,
            "game": {k: game.get(k) for k in ("id", "rootPlaceId", "name", "playing", "visits", "favoritedCount", "updated")}}


def find_ffmpeg(explicit=None):
    if explicit:
        result = shutil.which(explicit)
        if not result:
            raise ValueError("Requested FFmpeg executable was not found.")
        return result
    candidates = [shutil.which("ffmpeg")]
    if sys.platform == "darwin":
        candidates.extend(("/Applications/AutoSubs.app/Contents/MacOS/ffmpeg", "/Applications/krita.app/Contents/MacOS/ffmpeg"))
    for candidate in candidates:
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return candidate
    raise ValueError("Install FFmpeg or pass --ffmpeg PATH. Asset discovery and CSV analysis work without it.")


def render_media(args):
    source, out = args.input.resolve(strict=True), args.out.absolute()
    if not source.is_file():
        raise ValueError("Input must be a local image or recording.")
    if not math.isfinite(args.start) or args.start < 0 or not math.isfinite(args.seconds) or not 0 < args.seconds <= 120:
        raise ValueError("Use a nonnegative start time and a clip length of 0–120 seconds.")
    ext = ".mp4" if args.kind == "promo" else ".png"
    if out.suffix.lower() != ext or not out.parent.is_dir():
        raise ValueError(f"Use an output file ending in {ext} in an existing folder.")
    if out.exists():
        raise ValueError("Output exists. Choose a new filename.")
    w, h = SIZES[args.kind]
    # Preserve all game HUD elements by fitting the source inside the output canvas.
    filters = f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1"
    with tempfile.TemporaryDirectory(dir=out.parent) as scratch:
        tmp = Path(scratch) / ("render" + ext)
        cmd = [find_ffmpeg(args.ffmpeg), "-nostdin", "-v", "error"]
        if args.start > 0:
            cmd.extend(["-ss", str(args.start)])
        cmd += ["-i", str(source),
               "-map", "0:v:0", "-vf", filters, "-map_metadata", "-1"]
        if args.kind == "promo":
            cmd += ["-t", str(args.seconds), "-map", "0:a?", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-movflags", "+faststart"]
        else:
            cmd += ["-frames:v", "1"]
        subprocess.run(cmd + [str(tmp)], check=True, timeout=300)
        if not tmp.is_file() or tmp.stat().st_size == 0:
            raise ValueError("No frame at the requested time.")
        if args.kind == "promo":
            # Some demuxers produce a header-only MP4 and exit zero for a seek beyond EOF.
            probe = subprocess.run([cmd[0], "-nostdin", "-v", "error", "-i", str(tmp), "-map", "0:v:0", "-an", "-frames:v", "1",
                                    "-f", "framehash", "-"], capture_output=True, text=True, timeout=30)
            if probe.returncode or not any(line.strip() and not line.startswith("#") for line in probe.stdout.splitlines()):
                raise ValueError("No video frames in the selected interval.")
        os.link(tmp, out)  # Atomic, no overwrite even when two reviews render to one name.
    return {"file": str(out), "kind": args.kind, "pixels": [w, h], "source": source.name}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    cmd = commands.add_parser("metrics", help="Analyze normalized daily cohort counts")
    cmd.add_argument("--csv", type=Path, required=True)
    cmd = commands.add_parser("snapshot", help="Read a public Roblox game's current statistics once")
    cmd.add_argument("--universe-id", type=int, required=True)
    cmd = commands.add_parser("media", help="Turn a local gameplay capture into launch art or a vertical clip")
    cmd.add_argument("--kind", choices=SIZES, required=True)
    cmd.add_argument("--input", type=Path, required=True)
    cmd.add_argument("--out", type=Path, required=True)
    cmd.add_argument("--start", type=float, default=0)
    cmd.add_argument("--seconds", type=float, default=15)
    cmd.add_argument("--ffmpeg")
    args = parser.parse_args(argv)
    try:
        if args.command == "metrics":
            result = cohort_report(args.csv)
        elif args.command == "snapshot":
            result = snapshot(args.universe_id)
        else:
            result = render_media(args)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Production tool: {exc}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
