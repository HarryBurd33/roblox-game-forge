#!/usr/bin/env python3
"""Edit local gameplay shots into a 1080 × 1920 vertical MP4."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

if __package__:
    from .production import find_ffmpeg, SIZES
else:
    from production import find_ffmpeg, SIZES

STYLES = {
    "walkthrough": "Keep the order, pacing and complete frame of each shot.",
    "payoff-first": "Open on the last shot, then show the shots that led up to it.",
    "quick-cuts": "Play the sequence at 1.5× speed, including gameplay audio.",
    "slow-finale": "Play the last shot at half speed to linger on the result.",
    "focus-crop": "Center-crop every shot to fill the vertical screen.",
    "fade-through-black": "Fade each shot in and out through black.",
    "instant-replay": "Repeat the last shot at half speed after the normal sequence.",
    "retro": "Use monochrome and a stepped 12 fps look on a 30 fps timeline.",
}
FPS = 30


def find_ffprobe(ffmpeg, explicit=None):
    name = "ffprobe.exe" if os.name == "nt" else "ffprobe"
    candidates = [shutil.which(explicit)] if explicit else [Path(ffmpeg).with_name(name), shutil.which(name)]
    for candidate in candidates:
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    raise ValueError("Install FFprobe alongside FFmpeg or supply --ffprobe PATH.")


def media_streams(ffprobe, path):
    result = subprocess.run([ffprobe, "-v", "error", "-protocol_whitelist", "file", "-show_streams",
                             "-of", "json", str(path)], check=True, capture_output=True, text=True, timeout=30)
    return json.loads(result.stdout)["streams"]


def edit_list(shots, style):
    if len(shots) < 2:
        raise ValueError("Give at least two --shot selections. They can use the same recording.")
    selections = []
    for name, start, length in shots:
        path = Path(name).resolve(strict=True)
        start, length = float(start), float(length)
        if not path.is_file() or not math.isfinite(start) or start < 0:
            raise ValueError("Each shot needs a local recording and a nonnegative start time.")
        if not math.isfinite(length) or length < 1 / FPS or length > 120:
            raise ValueError("Shot length must be between one frame and 120 seconds.")
        selections.append((path, start, length, 1.0))
    if style == "payoff-first":
        selections.insert(0, selections.pop())
    elif style == "quick-cuts":
        selections = [(path, start, length, 1.5) for path, start, length, _ in selections]
    elif style in ("slow-finale", "instant-replay"):
        last = (*selections[-1][:3], 0.5)
        if style == "slow-finale":
            selections[-1] = last
        else:
            selections.append(last)
    if sum(length / speed for _, _, length, speed in selections) > 120:
        raise ValueError("The edited promo exceeds 120 seconds.")
    return selections


def video_filter(style, speed, seconds):
    w, h = SIZES["promo"]
    filters = [f"setpts=(PTS-STARTPTS)/{speed}"]
    if style == "retro":
        filters.extend(["hue=s=0", "fps=12:eof_action=pass"])
    filters.append(f"fps={FPS}:start_time=0")
    # Square up non-square source pixels before fitting or cropping.
    filters.extend(["scale='max(2,trunc(iw*if(gt(sar,0),sar,1)/2)*2)':ih", "setsar=1"])
    if style == "focus-crop":
        filters.extend([f"scale={w}:{h}:force_original_aspect_ratio=increase:force_divisible_by=2",
                        f"crop={w}:{h}"])
    else:
        filters.extend([f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2",
                        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"])
    filters.append("setsar=1")
    if style == "fade-through-black":
        fade = min(0.25, seconds / 3)
        filters.extend([f"fade=t=in:d={fade:.6f}", f"fade=t=out:st={seconds-fade:.6f}:d={fade:.6f}"])
    return ",".join(filters)


def encode_shot(ffmpeg, dest, selection, style, streams):
    path, start, length, speed = selection
    if not any(s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic") for s in streams):
        raise ValueError(f"No gameplay video stream in {path.name}.")
    frames = max(1, round(FPS * length / speed))
    seconds = frames / FPS
    cmd = [ffmpeg, "-nostdin", "-v", "error", "-progress", "pipe:1", "-ss", str(start),
           "-t", str(length), "-protocol_whitelist", "file", "-i", str(path)]
    cmd += ["-map", "0:V:0", "-an", "-vf", video_filter(style, speed, seconds),
            "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-map_metadata", "-1", str(dest)]
    proc = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, text=True, timeout=300)
    actual = [int(line[6:]) for line in proc.stdout.splitlines() if line.startswith("frame=")]
    if not actual or actual[-1] == 0 or actual[-1] < frames - 1:
        raise ValueError(f"Too little video at {start:g}s in {path.name}. Shorten the shot or move its start.")
    return actual[-1]


def encode_audio(ffmpeg, dest, selection, frames, streams):
    path, start, length, speed = selection
    seconds = frames / FPS
    cmd = [ffmpeg, "-nostdin", "-v", "error"]
    if any(s["codec_type"] == "audio" for s in streams):
        cmd += ["-ss", str(start), "-t", str(length), "-protocol_whitelist", "file", "-i", str(path),
                "-map", "0:a:0", "-af", f"aresample=48000:async=1:first_pts=0,atempo={speed},apad=whole_dur={seconds:.9f}"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    cmd += ["-vn", "-t", f"{seconds:.9f}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(dest)]
    subprocess.run(cmd, check=True, timeout=300)


def render(shots, style, out, audio=None, ffmpeg=None, ffprobe=None):
    out = Path(out).absolute()
    if out.suffix.lower() != ".mp4" or not out.parent.is_dir():
        raise ValueError("Choose a new .mp4 in an existing folder.")
    if os.path.lexists(out):
        raise ValueError("Output exists. Choose a new filename.")
    plan = edit_list(shots, style)
    ffmpeg = find_ffmpeg(ffmpeg)
    ffprobe = find_ffprobe(ffmpeg, ffprobe)
    if audio:
        audio = Path(audio).resolve(strict=True)
        if not audio.is_file() or not any(s["codec_type"] == "audio" for s in media_streams(ffprobe, audio)):
            raise ValueError("The replacement soundtrack needs a local audio stream.")
    with tempfile.TemporaryDirectory(dir=out.parent) as scratch:
        folder = Path(scratch)
        manifest = []
        audio_manifest = []
        total_frames = 0
        sources = {}
        for index, selection in enumerate(plan):
            path = selection[0]
            if path not in sources:
                sources[path] = media_streams(ffprobe, path)
            dest = folder / f"shot-{index}.mkv"
            frames = encode_shot(ffmpeg, dest, selection, style, sources[path])
            total_frames += frames
            if not audio:
                sound_file = folder / f"sound-{index}.wav"
                encode_audio(ffmpeg, sound_file, selection, frames, sources[path])
                audio_manifest.append(f"file {sound_file.name}")
            manifest.extend([f"file {dest.name}", f"duration {frames / FPS:.9f}"])
        playlist = folder / "shots.ffconcat"
        playlist.write_text("\n".join(manifest) + "\n", encoding="ascii")
        tmp = folder / "render.mp4"
        cmd = [ffmpeg, "-nostdin", "-v", "error", "-f", "concat", "-safe", "1", "-i", str(playlist)]
        if audio:
            cmd += ["-protocol_whitelist", "file", "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0",
                    "-af", f"asetpts=PTS-STARTPTS,apad=whole_dur={total_frames/FPS:.9f}"]
        else:
            sound_list = folder / "audio.ffconcat"
            sound_list.write_text("\n".join(audio_manifest) + "\n", encoding="ascii")
            cmd += ["-f", "concat", "-safe", "1", "-i", str(sound_list), "-map", "0:v:0", "-map", "1:a:0"]
        cmd += ["-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-ac", "2", "-t", f"{total_frames/FPS:.9f}",
                "-map_metadata", "-1", "-movflags", "+faststart", str(tmp)]
        subprocess.run(cmd, check=True, timeout=300)
        streams = media_streams(ffprobe, tmp)
        video = next((s for s in streams if s["codec_type"] == "video"), {})
        if (video.get("codec_name") != "h264" or (video.get("width"), video.get("height")) != SIZES["promo"]
                or int(video.get("nb_frames", 0)) != total_frames
                or not any(s["codec_name"] == "aac" for s in streams)):
            raise ValueError("The completed MP4 failed its stream or frame-count check.")
        os.link(tmp, out)  # Publish complete bytes only, without replacing another writer's file.
    return {"file": str(out), "style": style, "shots": len(plan), "frames": total_frames,
            "seconds": round(total_frames / FPS, 3), "audio": "replacement" if audio else "gameplay"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog="Presets\n" + "\n".join(f"  {k:19} {v}" for k, v in STYLES.items()))
    parser.add_argument("--style", choices=STYLES, default="walkthrough")
    parser.add_argument("--shot", nargs=3, action="append", required=True, metavar=("FILE", "START", "SECONDS"))
    parser.add_argument("--audio", type=Path, help="Replace gameplay sound with a local recording or music file")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ffmpeg")
    parser.add_argument("--ffprobe")
    args = parser.parse_args(argv)
    try:
        result = render(args.shot, args.style, args.out, args.audio, args.ffmpeg, args.ffprobe)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Promo: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
