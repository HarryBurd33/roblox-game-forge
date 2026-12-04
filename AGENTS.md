# Roblox Forge Studio

This checkout is both the tooling repository and a starting point for original Roblox games. When the user gives a game idea, read [Roblox Game Forge](skills/roblox-game-forge/SKILL.md). Execute the workflow with the available local Codex and official Roblox Studio connection. Ask only for missing decisions that affect the game.

For a new idea run `python3 scripts/studio.py new --idea "..." --out "<new game folder>"` (use `py -3` on Windows). By default create a local `games` directory in this checkout, then use a new `games/<game-name>` folder for the idea. The repository ignores this directory so a user game stays private. Use a different user-specified project location when requested. Use the game's own AGENTS.md and records. For an existing game first confirm which project and local Studio place belong to it. Keep actual tests, asset licenses, and save state alongside the game.

For operations beyond the first playable build, use [production capabilities](docs/production-capabilities.md), [market watchlist and pitch comparisons](docs/market.md), [local production tools](docs/production-tools.md), and [review packets](docs/review.md). Draft media and review records stay local until the owner requests sharing or release.
