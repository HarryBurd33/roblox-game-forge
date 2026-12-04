# Roblox Forge Studio

This checkout is both the tooling repository and a starting point for original Roblox games. When the user gives a game idea, read [Roblox Game Forge](skills/roblox-game-forge/SKILL.md). Execute the workflow with the available local Codex and official Roblox Studio connection. Ask only for missing decisions that affect the game.

Treat a new game idea as a request to build. Within this Codex chat run `python3 scripts/studio.py start --idea "..."` (use `py -3` on Windows). Pass the idea as literal data. The command chooses a private game folder, writes a marked place and opens Studio. Continue in this chat with the returned game directory and marker. From a terminal, `--codex` starts the interactive builder. A user-specified location takes precedence. The older `new --out` entry remains available for a records-only workspace.

Follow the returned project's instructions. Run `python3 scripts/pipeline.py --project "<game directory>" next`, carry out that work and record its evidence. Choose reversible design defaults and keep working through source, asset integration, gameplay, independent first-player testing, repairs, reopening and local delivery. Use the [one-idea guide](docs/one-idea.md) for source composition, asset imports, official Studio input, footage and optional production passes. For an existing game first confirm the intended target and stage its local file before editing.

For operations beyond the first playable build, use [production capabilities](docs/production-capabilities.md), [market watchlist and pitch comparisons](docs/market.md), [local production tools](docs/production-tools.md), and [review packets](docs/review.md). Draft media and review records stay local until the owner requests sharing or release.
