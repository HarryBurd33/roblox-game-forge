# Local Roblox production pipeline

From the Forge checkout, point the pipeline at a game folder created with `studio.py new`, or an older game with a local `game-forge/brief.md` or `game-forge/handoff.md`.

```bash
python3 scripts/pipeline.py --project "games/My Game" next
python3 scripts/pipeline.py --project "games/My Game" status
python3 scripts/pipeline.py --project "games/My Game" status --json
```

`next` is the default. It shows the first required action and other checks whose prerequisites are satisfied. `status` shows pending, accepted, failed, unavailable, and stale evidence. Read-only commands work before the first write. Existing games can index past evidence after confirming the place, build, and observations. An unfinished scaffold starts at `brief`.

The pipeline uses Python's standard library and a local SQLite file. It makes no network, Studio, or model calls. Run the game and its checks in Studio through the normal project workflow. Keep the living brief, asset inventory, playtest log, and handoff authoritative. The pipeline stores a dated index of specific evidence snapshots and artifacts in `game-forge/pipeline.sqlite3`. Keep that file and its referenced evidence with the game when moving or backing up the project.

## Record evidence

Write one JSON file for each actual check or stage observation, for example under `game-forge/evidence/`. Use unique filenames for different runs. Each record needs a `result` of `pass`, `fail`, `inconclusive`, or `unavailable`, plus a short `summary`. On a non-pass, describe what happened or state the missing capability and the exact remaining check. For an observed `playtest` or `first-player` failure, include a `findings` object keyed by stable defect IDs. Use `findings` for defects that require a repair before this milestone can be accepted. Describe nonblocking issues in the log and review limitations.

```bash
python3 scripts/pipeline.py --project "games/My Game" record brief \
  --evidence game-forge/evidence/brief-01.json
python3 scripts/pipeline.py --project "games/My Game" record build \
  --evidence game-forge/evidence/build-01.json --artifact src
python3 scripts/pipeline.py --project "games/My Game" record playtest \
  --for-build 2 --evidence game-forge/evidence/playtest-01.json
```

Use the build revision shown by `status` before running a check. The third command uses revision `2` as an example. Every observation from `playtest` through `review` needs `--for-build` for the build actually examined. `accept` is an alias for `record`. A recorded non-pass stays visible and leaves its dependent stages pending. Working prerequisites such as a save/reopen can proceed while an independent tester is unavailable.

Pass project-relative paths with `/`. Attach additional files with repeated `--artifact` options. Attach the editable source directory where practical so additions and removals invalidate earlier evidence as well as edits. Folder snapshots include visible regular files, excluding hidden files/directories and Studio place locks. Related place files, project configuration, and dependencies outside the tracked tree should be attached individually. Use a stable run file or dated copy when the living record will continue to change. A nonempty local file and a valid report establish that the evidence was recorded and remains current by hash. The checks and their conclusions come from observed inputs, outputs, and review.

## Required observations by stage

The table gives the additional fields for a pass. Field values are nonempty strings unless a different format is specified. Preserve precise expected and observed results, artifact links, setup, timestamps, and any device limits in the run records.

| Stage | Prerequisites | Evidence for a pass |
| --- | --- | --- |
| `brief` | Existing intake or legacy brief | `loop` describes the playable slice. `acceptance` maps IDs to observable checks. `targets` maps input profiles such as `keyboard-mouse`, `touch`, or `gamepad` to `studio`, `emulated`, or `hardware`. Preserve all frozen intake IDs in `acceptance` or the optional `deferred` object. Set `first_player_kind` to `human` if the brief requires a firsthand human playtest. The default `either` also allows an independent agent. |
| `build` | `brief` | `builder` identifies the actor who implemented the build. `edit_location`, `recovery_point`, and `asset_basis` identify editable work, the pre-edit recovery plan, and original or rights-verified assets. Attach a directory or file containing an actual editable Lua, Luau, Roblox place, or Roblox model artifact. |
| `playtest` | `build` | `evidence_type` is `live-studio`. Record `observer`, `place`, `run_id`, `onboarding`, `core_loop`, `failure_or_invalid_input`, `restart_and_repeat`, `client_output`, and `server_output`. Map each active criterion ID to its observed result in `acceptance`. `controls` maps each target to an object with `mode`, `input`, and `observed`. A hardware requirement needs hardware evidence. Actual hardware also satisfies an emulated target. |
| `first-player` | `build` | `evidence_type` is `live-studio`. Record `observer`, `place`, `tester`, `run_id`, `input_profile`, `first_action`, `input_sequence`, `confusion`, and `outcome`. Set `tester_kind` to `human` or `independent-agent`. Use a tester identity distinct from the builder. Set `built_game`, `previously_played`, and `received_hints` to `false`. For an agent, set `prior_game_context` to `false` after handing off only the Studio target and ordinary testing scope. |
| `retest` | `playtest`, `first-player` | Set `repairs` to an object keyed by the recorded defect IDs. Each entry has `change`, `run_id`, and `observed` for an actual affected-path rerun. Set `evidence_type` to `live-studio` when documenting repairs. Use an empty `repairs` object when neither observation stage recorded a blocking defect. |
| `reopen` | `build` | `evidence_type` is `live-studio`. Record `observer`, `place`, `run_id`, `procedure`, and `observed` for reopening or rebuilding and replaying the core interaction. Set `mode` to `reopen` and attach the local `.rbxl` or `.rbxlx`, or use `rebuild` and attach the editable artifacts used in the clean rebuild. |
| `review` | `retest`, `reopen` | `reviewer` identifies who reviewed the current evidence. Describe `scope_match`, `limitations`, and `handoff` with the location and instructions for resuming. A reviewed playable milestone refers to its recorded scope and device evidence. |
| `production` | `brief` | Optional local work such as market notes, polish, a review packet, or media. Use the standard `result` and `summary` and attach relevant work. A brief requirement stays in its required stage even if optional production is skipped. |

An independent observer can collect a new player's observations or index a clearly attributed user report. An independent agent uses a separate context and discovers the game through the live viewport and player input. Describe that run as an agent observation in the review. If no eligible tester is available, record `unavailable` and complete the available checks. Keep other unavailable environments and unrun paths explicit, including real hardware, multiple clients, and persistence where the brief requires them. Publishing, sharing, and new paid services are outside the local pipeline.

This example is a JSON template for an independent-agent pass. Fill it with observations from a completed live run and use its actual build revision when recording it.

```json
{
  "result": "pass",
  "summary": "<what the tester discovered and completed>",
  "evidence_type": "live-studio",
  "observer": "<observer identity>",
  "place": "<verified Studio place>",
  "tester": "<tester identity>",
  "tester_kind": "independent-agent",
  "run_id": "<unique run ID>",
  "input_profile": "<profile from the brief>",
  "built_game": false,
  "previously_played": false,
  "received_hints": false,
  "prior_game_context": false,
  "first_action": "<what the tester tried first>",
  "input_sequence": "<actual inputs and the actions they performed>",
  "confusion": "<what caused uncertainty or how the route was clear>",
  "outcome": "<what the game displayed or did in response>"
}
```

## Revise and resume

```bash
python3 scripts/pipeline.py --project "games/My Game" rework build \
  --reason "Fix duplicate shelter rewards before rerunning input checks"
python3 scripts/pipeline.py --project "games/My Game" history
python3 scripts/pipeline.py --project "games/My Game" history --json
python3 scripts/pipeline.py --project "games/My Game" skip production \
  --reason "Launch media is outside this prototype milestone"
```

Changes to tracked bytes or artifacts, replacement prerequisite records, and explicit rework make dependent results stale. An unchanged retry preserves its existing revision. Use `rework` when a meaningful decision or place change occurs outside the tracked files. Put the correction in the living brief or handoff, record the stage again, and follow the new `next` result. Repeat live checks against the revised build. Keep historical failures and their retests even after fixing them. `history` retains prior entries and `history --json` includes their captured observations and hashes.
