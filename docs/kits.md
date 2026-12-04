# Local production kits

Forge offers seven optional Luau kits for a source-composed project. Choose a mechanic or a visual component, install its editable source, and compose the next local place revision. Installing a package again preserves a matching copy. If you edited a packaged file, the installer reports the difference and keeps your copy.

```sh
python3 scripts/kits.py list
python3 scripts/kits.py suggest --project games/my-game
python3 scripts/kits.py add --project games/my-game --kit shop
python3 scripts/kits.py add --project games/my-game --kit world-event
python3 scripts/kits.py add --project games/my-game --kit models
python3 scripts/kits.py add --project games/my-game --kit effects
python3 scripts/studio.py compose --project games/my-game --open
```

Use `py -3` on Windows. Pick the kits whose player actions fit the brief. `suggest` uses cues in the original idea and requirements; Codex checks the current design and later corrections before installing. The shop and event scripts start during Play. The visual kits expose modules for your game to call when and where the player needs them.

### Pass pads, spin wheels and redeemable codes

These three kits install as separate editable folders under `src/kits/`. Forge maps each kit's `server/` files to ServerScriptService and its `client/` files to StarterPlayerScripts at composition. A change to a kit's configuration is part of the next saved place revision.

| Kit | Choose it when | Configure and verify |
| --- | --- | --- |
| `pass-pads` | Players can inspect a particular perk in the world, such as a pass showroom. | In `ForgePassPads/server/PadsConfig.luau`, set the placement and optional ordered offer IDs. By default up to three selected one-time offers get pads. In Studio, approach a pad, use the prompt, cancel, inspect again and confirm. The pad should show ownership for that player, and the entitlement should be granted once. An unconfigured pad stays unavailable. |
| `spin-wheel` | A fairground, reward station or side activity calls for a free random draw. | Set `Position`, `FreeSpins`, `Currency` and the weighted `Prizes` in `ForgeSpinWheel/server/WheelConfig.luau`. Weights determine both the outcome probabilities and the displayed odds. Compare each visible result with the change in the player's `ForgeWheelSession.Balance` attribute. Use both free spins and check the exhausted state. |
| `codes` | The game needs a creator, event or community code that players can redeem. | Define the public example, code amounts, and optional exclusive UTC expiry timestamps in `ForgeCodes/server/Codebook.luau`. Verify an unknown and an expired code, redeem the example, and retry with changed case. Inspect the player's `ForgeCodeStamps` and `ForgeCodesClaimed` attributes after each attempt. |

```sh
python3 scripts/kits.py add --project games/my-game --kit pass-pads
python3 scripts/kits.py add --project games/my-game --kit spin-wheel
python3 scripts/kits.py add --project games/my-game --kit codes
python3 scripts/studio.py compose --project games/my-game --open
```

Only install the components the game will use. Place each station on accessible ground with enough distance between prompts. Run the tests with avatar movement and real keyboard or touch input. Compare the visible result with server state, close the interface and check that ordinary movement still works.

**Connecting a published pass.** The default `ForgePassPads/server/LiveConfig.luau` contains an empty pad list. To connect an existing pass to its published experience, set `UniverseId` to the experience ID and add a `Pads` entry with `PassId` (the pass asset ID) and `Position` (a Vector3). The player inspects the pad to see their current Robux price, then activates it again to open Roblox’s purchase confirmation. A changed price requires another activation. Studio always uses the simulated catalog in `PadsConfig.luau`. [Roblox passes](https://create.roblox.com/docs/production/monetization/passes) · [Regional pricing](https://create.roblox.com/docs/production/monetization/regional-pricing)

Implement the game-specific perk on the server. Where the perk is used, call `ServerScriptService.ForgePassPads.VerifyEntitlement:Invoke(player, passId)` in the configured published experience. Grant permanent benefits only for `"owned"`. A game that supports trials can grant temporary access for `"trial"` and recheck when the benefit is used. Withhold access for `"inactive"` or `"unavailable"`. The replicated `player.ForgeLivePasses` values are for display.

The wheel and code kit defaults keep rewards and claims for the current player session. Rejoining starts fresh. For a game that promises daily spins or once-per-account codes, implement the promised reset or persistence in its own saved player profile and test it across sessions. Keep a durable reward and its claim in the same save operation. The default free wheel has no purchase path. [Template research](template-patterns.md) · [Roblox paid random item guidance](https://create.roblox.com/docs/production/monetization/paid-random-items)

### Shop and balance

The example gives each player 10 coins for the current session. The green supply station awards 4 coins with a two-second cooldown. Brown stations sell a lantern entitlement for 6 coins and a compass entitlement for 14. Approach a station and use its native proximity prompt. A small HUD reports the balance and the result.

Edit costs and starting coins in `src/server/ForgeShop/Shop.luau`. Position the stations for your own scene in `ShopService.server.luau`. The server owns each wallet, checks proximity and avatar health, and updates the balance and ownership together. Buying an owned item returns a rejection with the same balance. Player attributes expose the result to the HUD or to your own local visual feedback. The example grants session entitlements. Players begin with a new wallet on rejoin. [Shop source](../kits/ForgeShop/Shop.luau)

### Scheduled world events

Edit `Schedule.config` in `src/server/ForgeWorldEvent/Schedule.luau`. The default uses a shared UTC clock and opens a 60-second window every five minutes. Set `StartsAt` to a Unix timestamp, `DurationSeconds` to the active interval, `EverySeconds` to a repeat period or nil for a single occurrence, and optionally `EndsAt` to an exclusive cutoff. An event is active at its start and inactive at the end. Equal duration and period produce continuous activity until the cutoff.

Each running game server evaluates the current time at startup and at subsequent boundaries. `ReplicatedStorage.ForgeWorldEventState` exposes `Active` and `NextChangeUtc`. Read the initial state and listen to attribute changes to drive gameplay or visual effects. The kit runs inside a game server. It needs no external scheduler or Roblox account key. [Schedule calculation](../kits/ForgeWorldEvent/Schedule.luau)

### Models and effects

The original models use anchored Roblox primitives. Choose `lantern` for a lit metal prop, `pine` for a three-tier canopy, or `waypost` for a wooden sign. Pass a base CFrame, scale, parent and optional accent Color3. Put shared scenery in a server script so all players see it. The generated parts have collision disabled. [Model source](../kits/ForgeModels/Models.luau)

```lua
local Models = require(game.ReplicatedStorage.ForgeModels.Models)
Models.make("lantern", CFrame.new(2, 0.5, 8), 1.25, workspace, Color3.fromRGB(255, 210, 130))
```

Run effects from a LocalScript on a gameplay cue. `bloom` expands and fades a turquoise neon sphere. `sparkle` emits 18 rising gold particles from an invisible point. Each call takes a world position, scale and parent. Debris removes the temporary emitter or part after 1.25 seconds. [Effect source](../kits/ForgeEffects/Effects.luau)

```lua
local Effects = require(game.ReplicatedStorage:WaitForChild("ForgeEffects"):WaitForChild("Effects"))
Effects.play("sparkle", Vector3.new(2, 3, 8), 1, workspace)
```

### Verification on Mac Studio

On December 4, 2026, a new local place composed from all four kits ran the following checks in solo Play. The two extra fixture scripts placed the props and triggered the visual cues.

| Check | Observed result |
| --- | --- |
| Shop through normal input | The avatar walked to the stations and pressed E. Its balance went from 10 to 4 for the lantern. A duplicate attempt and an unaffordable compass left 4 coins. Earning supplies raised the balance to 8. A repeat within the cooldown left 8 and the HUD displayed the restock message. |
| Scheduled windows | Eight server-side observations matched expected active state and next boundary across pre-start, opening, last active instant sampled, closing, recurrence, hard cutoff, one-off expiry and continuous recurrence. The live scheduler also exposed its current state and next UTC transition in ReplicatedStorage. |
| Props | The runtime created a three-part lantern with a light, a four-part pine and a two-part waypost. All three appeared in the client viewport. |
| Effects | The client bloom expanded from 0.20 to 3.34 studs during a 0.3-second sample and its transparency rose to 0.74. The sparkle emitter had a maximum lifetime of 0.85 seconds. The viewport showed the gold sparks and turquoise bloom together. Both temporary parts were gone after the cleanup interval. |

These checks cover a single local player, session currency and the supplied presets. A published live event, a physical phone, persistence, multi-client behavior and long-session balance need their own verification. The checkout's kit tests also check source preservation and composition into the correct Roblox script classes.
