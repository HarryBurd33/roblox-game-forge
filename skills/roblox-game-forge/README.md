# Roblox Game Forge 0.2.0

A reusable Codex skill for original Roblox production from an idea or existing project. It covers a focused design interview, no-cost asset discovery and import, actual Studio prototyping and playtesting when connected, evidence-based iteration, and local launch preparation.

## Files and dependencies

`SKILL.md` is the entry point. Five focused references support interviewing, Studio setup, engineering and testing, record continuity, and the [production workflow](references/production.md). Four project templates make decisions, assets, tests, and handoffs durable. `examples.md` contains authored illustrations. All package text is original MIT material; no upstream code is vendored. The skill can run with its templates and Studio tools. The optional Roblox Forge Studio checkout adds Python workspace helpers. A desktop installer can set the checkout path in `tooling.local.json` beside the installed skill. Game files remain in their own project directories. Rojo remains optional.

For live building, use Roblox Studio, an MCP-compatible AI host with a working Studio connection and appropriate inspect/edit/play/observe/input capabilities, documentation access, and local file access. Source preparation remains useful when the live connection is absent. Optional tools/assets require separate capability, rights, cost, and import verification. See [Studio setup](references/studio-setup.md).

## Install for any local Codex chat

From the Roblox Forge Studio checkout, run the installer for your desktop.

```sh
python3 scripts/install_studio.py --upgrade   # macOS
py -3 scripts/install_studio.py --upgrade     # Windows
```

The installer updates the user-level skill, records the checkout path, and backs up an earlier customized package. Start a new Codex chat after installation so it can discover the updated skill. Roblox Studio and its MCP connection are configured separately. Follow [Studio setup](references/studio-setup.md) to verify the host and target place.

For project-only setup, copy the complete folder into the selected project's `.agents/skills/roblox-game-forge/`. Preserve its relative resource paths. Use the optional checkout helpers from an accessible repository on the desktop.

Try:

- “Use $roblox-game-forge to turn my cozy island creature-rescue idea into a playable prototype. Grill me one decision at a time.”
- “Use $roblox-game-forge. Build a mobile-friendly obby with ten stages, checkpoints, and no monetization.”
- “Resume this Game Forge project from game-forge/; movement feels slow and I want cooperative puzzles instead of combat.”
- “Gameplay is ready for review. Test the phone controls, finish the original icon and two thumbnails, and cut a 15-second local promo from real gameplay.”

“What is a Vector3?”, “Reset my Roblox password,” and a Unity prototype request should use a direct answer or another workflow.

## Validation and limitations

The packaged [validation summary](validation.md) records the original prototype outcomes, evidence limits, and the remaining live Studio procedure. The production workflow added in 0.2.0 requires project-specific checks for each used capability. The public repository also contains a standalone validator, fixture tests, and CI checks. Raw model outputs and private checkpoint state are excluded. Examples inside this skill are illustrative.

Test host: Codex desktop on macOS. The initial 2026-10-26 checks used Python 3.15.0 and 3.9.6. On 2026-10-27 the official StudioMCP tools connected to Studio 0.745.0.7451137; one solo PC/session fixture passed actual collect/deposit/win/repeat, early/duplicate rejection, R/button restart and avatar-reset recovery. Replication and HUD clipping defects were fixed, and final persistent source was reconstructed from the restored blank baseline in the same instance and replayed. See the [public live report](https://github.com/HarryBurd33/roblox-game-forge/blob/main/docs/live-test-2026-10-27.md).

Saved-file reopening, a distinct new place, multiplayer, touch/controller, cloud persistence, external asset import and measured performance remain unrun. Exact inherited model/version/effort remains unverified. Run checks relevant to each new brief and host; this small result does not guarantee every conditional capability. The skill does not guarantee subjective perfection, commercial outcomes, or access to any third-party service.
