# From one sentence to a local playable

Open this checkout in Codex and send the game idea. For example:

> Build a game where players guide a lost firefly home by stepping on two moonlit stones in order.

The existing Codex conversation is the manager. It picks a working title, chooses a first playable loop and steers Studio and the tools below. The terminal equivalent on Mac is:

```sh
python3 scripts/studio.py start --idea "Guide a lost firefly home using two moonlit stones." --codex
```

Use the terminal version when you want a new interactive Codex session. In the desktop chat, Codex runs `start` without `--codex` and continues the work itself. Keep the Mac awake and Studio connected during the build. The toolkit uses local Python and Studio. Codex usage is charged against the account allowance you already have. FFmpeg and FFprobe are needed for media exports.

## What Codex does

1. **Create or resume the game.** `studio.py start` writes the exact idea, makes a private workspace under `games/`, creates an identity-marked baseplate, and requests Studio to open it. Choose `--out` to keep a game elsewhere. Repeating the same idea returns its existing game and saved revisions. Read its current records before deciding which file to edit.
2. **Design a playable slice.** Write down the player's goal, first action, reward, invalid action, restart, device targets and observable acceptance criteria. Codex can choose reversible defaults. Review the [automatic Robux offer draft](monetization.md), including explicit exclusions from the brief. Pick a first-minute player decision and an observable test using the [game design and playtest guide](../skills/roblox-game-forge/references/game-craft.md). Search for relevant earlier lessons with `lessons.py find`. Use [public Charts discovery](charts.md) and the [market tools](market.md) for an idea or pitch that needs research.
3. **Source or create assets.** Search, acquire and credit exact free models using the [local library](library.md). [Prepare supported GLBs](mesh-import.md), place the appropriate game tag and confirm the real mesh in Play. Use original Studio geometry and native effects where they serve the game. A catalog match alone supplies no in-game evidence.
4. **Build the game for this idea.** Place executable server scripts under `src/server/*.server.luau`, client scripts under `src/client/*.client.luau`, and reusable modules under `src/shared/*.luau`. Nested folders work. A plain `.luau` file is a ModuleScript in its corresponding service. Each compose generates a full local Roblox place containing those sources and a spawn floor. Build authored scenes from the game's source, or use the verified Edit model and save a separate local copy of manual Studio edits. Source composition regenerates the source-authored scene.
5. **Play, inspect and fix.** Run `python3 scripts/studio.py compose --project GAME --open`. Match the returned Workspace marker and its revision to the open Studio instance before mutation. Use actual player inputs. Check prompts, score, rejection, reset and replay, inspect client and server output, and test the promised device profiles. Give an independent agent a fresh context and only the correct Studio target for a first-time run. A human tester is optional unless the game brief specifically asks for one. Record what happened in the [pipeline](pipeline.md). When the build includes offers, run the [Studio shop playtest](shop-playtest.md) and exercise each selected perk in gameplay. Rework failed stages and reopen the saved place.
6. **Deliver and iterate.** Return the editable place, observed outcomes, anything still unverified, and the requested local media. For a promo, capture a real play sequence during Play, then use the [multi-shot editor](promo.md). Use [review packets](review.md) or [paired phone review](phone.md) for owner feedback. Record a generalizable, tested lesson and use owner-supplied cohorts for [post-launch investigations](lessons-and-liveops.md). For a public launch, public update or audience change, run the [release preflight](release-review.md) on the exact saved place and proposed listing before the owner publishes.

Codex uses `python3 scripts/pipeline.py --project GAME next` after each completed stage. Its ledger tracks project-relative evidence, hashes and build revisions. If a dependency is unavailable, record what remains and continue the stages that can run. A source build and a successfully observed playtest are recorded separately. For game ideas that call for a shop, physical pass pad, free spin wheel, redeemable code, calendar event, procedural prop or effect, start from the [optional local production kits](kits.md) and tailor them to the brief.

## Existing games and local saves

Start a records-only workspace with `studio.py new --idea "Update the existing game" --out GAME`, then stage a saved place:

```sh
python3 scripts/studio.py stage --project GAME --from "Original place.rbxlx" --open
```

The staging command preserves the original bytes and a separate editable copy under `GAME/staging/`. Retries preserve prior edits to the staging copy. Use that copy for Studio editing and a fresh save for the accepted revision. Generated source revisions under `GAME/builds/` are also preserved. If Studio changes one directly, Forge detects the difference on compose. Give the saved edit its own name or move forward with a new source revision.

The launch command remembers which files it has asked Studio to open. If a place was closed, identify the current working revision and intentionally use `compose --project GAME --reopen` for the composed source or `stage ... --reopen` for the known staging copy. Studio accepts the request asynchronously. Verify the actual open instance in Edit before continuing.

Run `python3 scripts/portfolio.py` from the checkout for the next action across local games. Add `--json` for accepted and stale stages.
