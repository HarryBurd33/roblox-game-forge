# Edit a gameplay promo

Pick the moments from your own recording that show the player’s goal, action and payoff. The promo command cuts those ranges, applies one of eight editing presets, and joins the result into a local 1080×1920 MP4 with H.264 video at 30 fps and AAC stereo audio. It needs FFmpeg with libx264 and FFprobe. It works with an existing recording from Studio, an OS recorder or OBS. [FFmpeg downloads](https://ffmpeg.org/download.html)

From the checkout, this example opens with the player delivering an item, then shows the approach. Replace the filename and times with those from your actual recording. Each `--shot` takes a file, start in seconds and length in seconds. The same file may appear more than once.

```sh
python3 scripts/promo.py --style payoff-first --shot "camp capture.mp4" 2 3 --shot "camp capture.mp4" 9 2 --out camp-delivery.mp4
```

| Preset | What changes in the edit |
| --- | --- |
| `walkthrough` | Shows each shot at normal speed in the supplied order. Fits the whole game frame on screen. |
| `payoff-first` | Opens with the last selected shot, then shows the preceding shots in order. Each plays once. |
| `quick-cuts` | Speeds all shots and their gameplay sound up to 1.5×. |
| `slow-finale` | Keeps the lead-in at normal speed and slows the last shot and its audio to half speed. |
| `focus-crop` | Crops around the center to fill the vertical screen. Check HUD elements near the edges. |
| `fade-through-black` | Fades the picture up from black and down again for every shot. Short shots get shorter fades. |
| `instant-replay` | Plays the sequence normally, then shows the last shot again at half speed. |
| `retro` | Converts the picture to grayscale and holds frames for a 12 fps appearance. Audio plays at normal speed. |

The default keeps game sound. Silent shots get silence. Add `--audio "licensed music.wav"` for a replacement music track or recorded narration starting at zero. Long tracks stop at the end of the edit and short tracks end in silence. Check that your captured music and any replacement audio can be used in the promo. No post or upload occurs.

Choose a new output filename in an existing folder. Rendering happens in a temporary directory beside the output. The tool checks stream codecs, dimensions and frame count, then publishes the completed file with a hard link. Use a local filesystem that supports hard links, such as NTFS or APFS. A concurrent render cannot replace the file. Total edited length is limited to two minutes. The tool prints the shot count, frame count and duration so you can check the result against your cut list.

On Windows use `py -3` in place of `python3`. Put FFmpeg and FFprobe on PATH, install them together or pass `--ffmpeg PATH --ffprobe PATH`. The Mac helper also recognizes the FFmpeg bundled with AutoSubs and Krita.

## Check the output

Play the file end to end at phone size. Check that the goal stays visible, transitions land on the selected actions, and the audio lasts as intended. For the automated regression check, run:

```sh
python3 -m unittest discover -s tests -p test_promo.py -v
```

The integration tests use generated red and blue recordings with and without audio. They render all eight presets, inspect the output with FFprobe and sample decoded frames for shot order, crop, fades and color. Their results describe the encoder and edit, independent of the quality of the supplied gameplay footage.
