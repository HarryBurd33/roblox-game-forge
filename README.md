# Roblox Game Forge

A reusable Codex skill for turning Roblox game ideas into a clear design, a small playable Studio prototype when connected, and focused feedback/playtest iterations. The Forge code and skill use the MIT license. The [Camp Delivery asset credits](examples/camp-delivery/ASSETS.md) identify the separate CC BY license for the included mesh. Accepts a one-sentence idea, a complete brief, references, existing source, or a saved project.

The interviewer asks one consequential decision at a time, challenges vague mechanics and excessive scope, preserves settled answers, and moves a sufficiently defined brief into implementation. The workflow checks actual tools and the intended Studio place before editing, then links requirements to source and observed tests.

## Run your own Roblox production studio

Start with the [originality check](skills/roblox-game-forge/references/release-and-offers.md#before-committing-to-a-design).
Version 0.7.0 checks upload decisions for used assets and can
[compare an updated candidate with an earlier local review](docs/release-review.md#compare-review-packets).
It does not publish games, monitor accounts or certify legal compliance.

**Open this checkout in Codex and send one original game idea.** Forge creates a private game folder and local Studio place, builds the game, tests it and returns a playable revision. [One-idea workflow](docs/one-idea.md) · [Feature-by-feature RoAutomation comparison](docs/roautomation-comparison.md)

The project [instructions](AGENTS.md) route game ideas into the installed skill and a separate game workspace. New games stay in the ignored local `games/` folder unless you choose another destination. Give Codex a target platform, a first playable goal and any budget constraint. For example:

> Build a cooperative campsite delivery game. Find assets I can legally use for free, build a playable round in a local Studio place, playtest the empty and full delivery paths, and show me the results and a thumbnail for review.

![Camp Delivery game with two deliveries completed on the touch emulator](docs/evidence/camp-delivery-playtest.jpg)

### Install on a Mac

Install Roblox Studio, Python 3.9+ and Codex. Sign into Codex with an existing account and verify your available allowance. From this repository:

```sh
python3 scripts/install_studio.py --upgrade
python3 scripts/probe_studio.py
```

The installer backs up a differing user-level skill and records this checkout as its toolbox. Keep the checkout where you installed it or run the installer again after moving it. For a new machine, clone this repository before installing. Follow the [Windows/Lenovo plan](docs/lenovo-setup.md) for PowerShell commands and a machine acceptance test.

### Start a game from a terminal

```sh
python3 scripts/studio.py start --idea "Grow and deliver herbs at a rooftop greenhouse" --codex
```

You can also open the generated game folder in the Codex desktop app. On a fresh Mac, enable Assistant → Manage MCP Servers → Enable Studio as MCP server. The starter opens its marked local place. Ask Codex to verify that place before building. Each game keeps its requirements, asset sources, test evidence and handoff together.

| Goal | Where to start |
| --- | --- |
| Design, asset sourcing, building, testing, economy and iteration | [Production workflow and capability matrix](docs/production-capabilities.md) |
| Build the recommended-offer shop and exercise a pass and repeat purchase in Studio for zero Robux | [Playable shop and automated playtest](docs/shop-playtest.md) · [Offer design](docs/monetization.md) |
| Add a physical pass display, free prize wheel or code station when it fits the idea | [Editable gameplay kits](docs/kits.md) |
| Search a local asset vault with evidence of usage rights, or adapt a pad, code or wheel pattern | [Local resources and template findings](docs/template-patterns.md) |
| Prepare a public release, change the audience or update a live game | [Release preflight and official Roblox policies](docs/release-review.md) |
| Test a design decision and compare client and server outcomes after a change | [Game design and playtest guide](skills/roblox-game-forge/references/game-craft.md) · [GitHub research and credits](docs/game-skill-foundations.md) |
| Track chosen public games over time and compare original pitches against a rubric | [Local market research](docs/market.md) |
| Render an actual icon, thumbnail or vertical promo, query public game statistics, analyze exported aggregate metrics | [Local production commands](docs/production-tools.md) |
| Send a portable review packet and bring decisions back to the Mac | [Offline phone review](docs/review.md) |
| Rebuild a small example and read the actual Mac checks | [Camp Delivery](examples/camp-delivery/) · [Mac verification](docs/mac-studio-verification.md) |

The toolkit has no required new subscription. Codex and Roblox retain their own usage limits. Local game builds, media exports, and optional public statistics work without an additional model API key. Keep public game releases, purchases, and posts as separately authorized actions.

## Use it

```text
Use $roblox-game-forge to turn my cozy island creature-rescue idea
into a playable Roblox prototype. Grill me one decision at a time.
```

```text
Use $roblox-game-forge. Build a mobile-friendly obby with ten stages,
checkpoints, and no monetization. Use your judgment on visual placeholders.
```

```text
Use $roblox-game-forge to resume this project from game-forge/.
The movement feels slow, and I want cooperative puzzles instead of combat.
```

Say **go deeper** to explore an unclear design decision, **use your judgment** to delegate reversible choices, **build the prototype** to proceed with defined work, or **resume** to restore saved project decisions. Supply the project folder or saved records when continuing in another chat. A complete brief skips repeated introductory questions.

The skill creates project-owned brief, asset, playtest, and handoff records beside editable source. It preserves confirmed decisions, proposed defaults, open questions, and deferred features separately. Narrow Luau questions, Roblox account support, playing Roblox, and other engines do not trigger this full workflow.

## Connect Roblox Studio for live building

Global skill installation supplies instructions; Studio connectivity is a separate dependency. Use the [official built-in MCP setup](https://create.roblox.com/docs/studio/mcp): open the intended place, open Assistant's MCP settings, enable Studio as MCP server, and use the displayed connection instructions for your host. Verify available tools and the intended instance/place with a harmless read. A successful MCP handshake alone does not prove a place or editing tools are connected.

Live prototyping needs inspection, instance/Luau editing, play start/stop, player input, runtime output, viewport observation, and a supported save/reproduction route. Tool schemas and feature availability can change. Read the [setup reference](skills/roblox-game-forge/references/studio-setup.md) for checks and troubleshooting. No Studio binary, account credentials, auto-installer for MCP, or publishing authority is bundled.

For a bounded read-only connection check, run `python3 scripts/probe_studio.py` on the Studio computer. It reports configuration-independent MCP initialization and exposed capability names; zero/partial tools return a nonzero exit status. Even a full tool list leaves intended-place and gameplay verification pending. The [2026-10-27 live test](docs/live-test-2026-10-27.md) subsequently verified the [disposable shell-room fixture](examples/shell-room/README.md) using actual walking, interaction, restart, avatar reset, and clean-baseline reconstruction.

## October 2026 baseline verification

These rows record the earlier shell-room release. The [Mac Camp Delivery receipt](docs/mac-studio-verification.md) covers the current build.

| Capability | What this skill provides | Evidence/status |
| --- | --- | --- |
| Global local installation/discovery | User-level skill installation across projects | All 13 installed files matched published source; native Codex listing returned enabled user scope in two directories |
| Adaptive interview, complete-brief shortcut, corrections, resume | An explicit workflow, examples, and durable templates | Actual model-response trials across 11 scenario cards, plus 3 targeted reruns; small, non-blind sample |
| Requirements, asset provenance, source/test traceability | Four project templates and focused references | Independently inspected; structural checks and negative fixture tests |
| Studio editing and playable prototyping | Tool-driven implementation conditional on a verified live connection | One actual PC/session prototype built, read back, playtested and repaired through official StudioMCP |
| Actual gameplay and failure/restart | Conditional acceptance procedures matched to each brief | Collect/deposit/win/repeat, early/duplicate rejection, R/button restart and avatar-reset recovery passed in the tiny fixture |
| Multiplayer, touch, persistence and performance | Brief-dependent checks | Unrun; the solo desktop result does not establish these branches |
| Save/reopen and reproducible delivery | Explicit verification rules and handoff records | Final source reconstructed from the restored blank baseline and retested in the same instance; separate-place reconstruction and saved-file reopening unrun |
| External assets, Higgsfield, Rojo and Git | Optional verified tools, never mandatory dependencies | No asset generation/import round-trip or paid service is required or claimed tested |

Codex runs the game-building workflow using the skill, local helpers and the available Studio tools. With missing Studio capabilities, it prepares useful design/source and an exact handoff, and labels unexecuted work honestly. Paid purchases, unrelated destructive edits, asset uploads, and game publishing require their own applicable authority.

## Validate and contribute

Python 3.9+ and the standard library are enough for repository checks:

```sh
python3 scripts/validate.py
python3 -m unittest discover -s tests -v
```

CI runs those checks. They validate package structure, license, paths, templates, and rejection of invalid/private exports; they do not run a model or Roblox. [Validation status and the remaining tiny Studio procedure](docs/validation.md) distinguish static checks, actual model responses, authored illustrations, and unavailable live tests. [Scenario cards](tests/cases.json) define expected behavior and are not themselves passed tests. [Illustrative examples](skills/roblox-game-forge/examples.md) are explicitly unexecuted.

For changes, preserve the one-decision interview and complete-brief fast path, add a discriminating case for any new behavior, run the offline checks, and report which live/model tests actually ran. Never add credentials, private project records, raw model logs, or fabricated integrations and test evidence. See the [MIT license](LICENSE). Roblox names and trademarks belong to their respective owners; this is an independent community skill.
