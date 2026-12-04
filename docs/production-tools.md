# Local production tools

Run these commands from the Forge checkout. In Windows PowerShell use `py -3` in place of `python3`. Output from metrics and snapshot is JSON on standard output. Redirect it to a new dated file in the game project if you need a historical record.

## Look up a published experience

Copy the **universe ID** from Creator Dashboard, then run `python3 scripts/production.py snapshot --universe-id 383310974` (replace the example). The public API returns the game name, people playing at that moment, total visits, favorites and update time when available. You can collect snapshots from several comparable games at the same time of day and ask Codex to compare them alongside the [Roblox Charts](https://www.roblox.com/charts). Record the timestamp and source for every pitch. Private retention and revenue are available only from the owner's data. No key is needed for this public call. [Roblox games API](https://create.roblox.com/docs/cloud/reference/domains/games)

## Understand where players leave

Export your own experience's data from [Creator Analytics](https://create.roblox.com/docs/production/analytics). For a percentage metric normalize the source to these columns. Counts in a row must use the same cohort, and each daily cohort must be disjoint from the others. Preserve the original export. If only a percentage is available, report that value with its date and leave the pooled calculation out.

```csv
date,metric,successes,eligible
2026-01-01,tutorial_completion,20,50
2026-01-02,tutorial_completion,36,60
```

`python3 scripts/production.py metrics --csv cohorts.csv` yields a pooled completion rate of 50.91% (56 of 110) and a first-to-last movement of +20 percentage points in this illustrative dataset. Zero eligible players count as missing exposure. For day-one retention, successes are returning members of the original eligible cohort. For a funnel use a distinct metric name for each transition, and preserve consistent upstream and downstream event definitions. Use the observations to choose a playtest or experiment. The tool accepts aggregate counts and requires no player identifiers.

## Make launch art and promo clips

Capture your own actual gameplay with Studio, an OS screen recorder or [OBS](https://obsproject.com/). Pick a frame where the action and goal are legible. These commands fit the full frame into each canvas and use padding when the aspect ratio differs. For a full-height vertical result, record a phone-shaped viewport. Use voices and music you have permission to distribute.

```sh
python3 scripts/production.py media --kind thumbnail --input round.mp4 --start 2 --out thumbnail.png
python3 scripts/production.py media --kind icon --input action.png --out icon.png
python3 scripts/production.py media --kind promo --input round.mp4 --start 1 --seconds 12 --out vertical.mp4
```

The output folder must exist and the output must be a new file. PNG sizes are 1920×1080 and 512×512. Promo MP4 is 1080×1920 H.264 with source audio when present. The optional media dependency is [FFmpeg](https://ffmpeg.org/download.html). Add it to PATH or supply `--ffmpeg PATH`. On Mac the helper also recognizes existing AutoSubs and Krita installations that bundle FFmpeg. For a multi-shot or beat-synced edit, use [Shotcut](https://shotcut.org/) and assemble a hook, a successful action, and its reward from the captures. Review final art at thumbnail size and transfer it through the review queue. [Roblox thumbnail guidance](https://create.roblox.com/docs/production/publishing/thumbnails)

## Mac verification

A Mac run on December 4, 2026 exercised the following entry points:

| Check | Observed result |
| --- | --- |
| Project intake | Created a fresh greenhouse project from an idea and an explicit scoring requirement, selected the Polyfork jug, read back the provisional rights status, and resolved the locally installed Codex launcher. |
| Media export | FFmpeg 7.1.1 rendered a 512×512 icon, a 1920×1080 thumbnail and a one-second H.264 vertical clip at 1080×1920 from a test recording. An audio-only tail was rejected. The actual Studio [Camp Delivery screenshot](evidence/camp-delivery-playtest.jpg) also rendered as a thumbnail and exported in an offline review packet. |
| Market data | The watchlist collected timestamped concurrent players and cumulative visits for two public Roblox universes through the Roblox games API. Disjoint daily cohort calculations were verified against known counts. An owner's private Creator Dashboard export was not supplied. |
| Review | A local HTML packet generated a decision document in a browser-script test. The desktop importer checked the project, version and artifact digest. The physical phone transfer remains a device check. |

See [the gameplay receipt](mac-studio-verification.md) for actual controls, scores, and save/reopen results. The launch commands use the existing signed-in Codex account. The project and offline tools require no paid API key.
