# Production workflow and capability boundaries

Roblox Forge Studio is a local toolkit for a Codex-led Roblox project. Start with an idea or an existing project, then ask for one playable milestone, a production pass, or a targeted change. The [Game Forge skill](../skills/roblox-game-forge/SKILL.md) reads the project records and handles the work. Its [production reference](../skills/roblox-game-forge/references/production.md) gives the implementation and verification steps.

For a one-sentence build, use the [one-idea workflow](one-idea.md). The [RoAutomation comparison](roautomation-comparison.md) maps each specialist and service to current local capabilities and evidence.

## Start or resume

Run these from the Roblox Forge Studio checkout, using a writable path for the game.

```sh
python3 scripts/studio.py new --idea 'Players race to return runaway wind-up toys' --out /path/to/toy-race
python3 scripts/studio.py status --project /path/to/toy-race
python3 scripts/studio.py assets --project /path/to/toy-race --query 'wind-up key prop'
python3 scripts/studio.py launch --project /path/to/toy-race
```

Create the output path's parent directory first. The asset helper searches a local catalog and returns discovery links. Use `--select KEY` to record a provisional candidate, then check the actual item and license before integrating it. Launch starts an interactive Codex CLI session with the game as its working directory. Use `launch --dry-run` to inspect the command and directory. Open Roblox Studio separately on the desktop. On a connected host, select the intended place, read back its identity and check editing, Play, player input, output and viewport observation independently. The [Studio connection guide](../skills/roblox-game-forge/references/studio-setup.md) describes the supported setup and fallback. The CLI and skill can still initialize records and prepare source while a Studio dependency is unresolved.

## Production work and evidence

| Work | What to do | Evidence and fallback |
| --- | --- | --- |
| Game design and specifications | Translate the idea into one player loop, a first minute, controls, failure/restart, then a milestone with traceable criteria | Editable brief, requirement IDs and accepted decisions. A complete brief goes straight to work |
| Market research | Review a dated set of public Roblox listings, search and Charts, with direct gameplay observations where available | Sourced comparison and original design hypotheses. Undisclosed performance stays unknown. [Roblox Discovery](https://create.roblox.com/docs/discovery) |
| Asset discovery and import | Search the Creator Store/Toolbox, inspect terms and candidate files, and import one verified asset into the intended place before scaling | Source/owner, cost, rights, import path, actual ID if available and Play evidence. Use original placeholders when rights, cost, permission or compatibility are unresolved. [Toolbox](https://create.roblox.com/docs/projects/assets/toolbox), [Importer](https://create.roblox.com/docs/studio/importer) |
| World, controls, UI, audio and VFX | Build and test a critical path, real UI states, original or authorized audio, and native effects on observable events | Editable scene/Luau, viewport images, cue sheet and checks under the target controls. [Roblox cross-platform development](https://create.roblox.com/docs/projects/cross-platform) |
| Engineering and playtest | Use the verified Studio instance and actual avatar input. Exercise start, objective, rewards, failure, recovery and repeat. Test two clients, device behavior, persistence and measured load where relevant | Test log with build, input sequence, outcomes, visual/output evidence and defects. With missing live capability, deliver source and precise Studio steps |
| Progression, balance and shops | Parameterize rewards, prices and unlocks, model pacing and build/test the requested flow with server-owned state | Tunable values, pacing assumptions and before/after evidence, including rejected and duplicate transactions. Keep real purchases outside local testing |
| Launch icons and thumbnails | Export original or gameplay-based images and review the icon at small scale and thumbnails in 16:9 | Editable source, dimension-checked local exports, alt text and preview. [Roblox icons](https://create.roblox.com/docs/production/publishing/experience-icons), [thumbnails](https://create.roblox.com/docs/production/publishing/thumbnails) |
| Optional short promo | Capture a real loop locally, or use user-supplied footage, then trim, add any necessary titles and review the export | Shot list, capture and edit files, reviewed local MP4. An unavailable recorder leaves a shot list or cut of supplied clips. [OBS Studio](https://obsproject.com/kb/quick-start-guide), [FFmpeg](https://ffmpeg.org/ffmpeg.html) |
| Conditional live analytics | Analyze a supplied Creator Dashboard CSV and compare equivalent time windows or segments | Metrics, source/date range, actual sample sizes when available, limitations and a measurable next experiment. Without live data, use an instrumentation plan or labeled playtest counts. [Roblox analytics export](https://create.roblox.com/docs/production/analytics/analytics-dashboard) |
| Iteration and approvals | Prioritize specific findings, fix and rerun the relevant test, and record one requested decision at a time | Versioned notes, evidence paths, decision source and checked handoff. Phone chat can review available material. Studio editing and testing run on the connected desktop. [Roblox Studio setup](https://create.roblox.com/docs/studio/setup) |

## Local media, metrics and review commands

```sh
python3 scripts/production.py media --kind icon --input /path/to/capture.png --out /path/to/icon.png
python3 scripts/production.py media --kind thumbnail --input /path/to/capture.png --out /path/to/thumbnail.png
python3 scripts/production.py media --kind promo --input /path/to/playtest.mp4 --out /path/to/promo.mp4 --start 4 --seconds 15
python3 scripts/production.py metrics --csv /path/to/daily-cohorts.csv
python3 scripts/production.py snapshot --universe-id 123456789
python3 scripts/review.py --project /path/to/toy-race --help
```

Use existing output folders and available FFmpeg for media. The render command fits a single source in the export canvas. Inspect readability and framing, and assemble a multi-shot promo in a local editor when requested. For `metrics`, provide actual daily disjoint cohort counts with columns `date,metric,successes,eligible`. For `snapshot`, substitute the real universe ID for a publicly accessible listing. Public snapshot statistics and issued Creator Dashboard exports have different coverage. Use the review helper's `add`, `list`, `export` and `import` commands for portable asynchronous phone review, with a project/revision and decision source recorded before applying any change.

The project records are the durable handoff. Keep scope and approvals, the exact artifact paths and open/play steps, rights and pending import outcomes, and the next work item with its acceptance check. Reconcile current state before retries and preserve concurrent edits. Native Studio files, any shared notes and a phone chat may be on different hosts. Use an accessible copy or an existing authorized shared location if they cannot see the same files. Local development and media preparation use no paid tools. Public game publishing is outside this workflow. Asset import that uploads to Roblox needs separate authority for the exact target and owner.

The [recorded shell-room test](live-test-2026-10-27.md) established a bounded solo PC loop in Studio. This guide describes the wider workflow and its evidence requirements. Each project still needs to record its own completed, failed, blocked and unrun checks.
