# Build and playtest a shop in Studio

Give Forge a game idea. It drafts optional offers, selects those that fit the game, builds a Studio storefront and tests checkout. Sample prices are visible alongside the simulation label. Each player starts a Play session with an empty test inventory. The local server handles purchase confirmation, pass ownership, replay of the same receipt, repeatable credits and redemption. Both generated scripts exit outside Studio. No product IDs, Robux, cloud saves or API Services permission are required.

## Run on an existing Forge game

From the Forge checkout, substitute the game's folder. On Windows use `py -3`.

```sh
python3 scripts/studio.py shop --project GAME playtest --open
```

This one command composes the shop, opens the place if needed, waits for Edit and runs the test. To build and explore it yourself, run `python3 scripts/studio.py shop --project GAME build --open`. The playtest matches its filename, project marker and revision before starting Play. If multiple identical copies are open, supply the intended `--studio-id`. Forge uses Studio's official local MCP bridge, actual mouse input and a separate server observation for each inventory change. A route in `game-forge/shop-playtest-route.json` can provide gameplay prerequisites as an ordered JSON array of Workspace paths. The runner walks the avatar to them before opening the shop. A different prerequisite can be exercised separately during game testing and needs its own evidence.

The playtest selects every included offer, cancels once and buys it. It checks that a pass becomes owned and its purchase button disables. For a repeatable product it buys twice, replays a receipt and redeems a credit. It records the displayed price, description, balance, result and server inventory. Failed interactions produce a failed receipt with observations up to the failure. Read the path in the result under `game-forge/shop-tests/`. A game with no selected offers skips this test.

## Connect the actual rewards

The default storefront includes the current rows from `game-forge/monetization.json`. Use `game-forge/shop-selection.json` to restrict the demonstration to the IDs whose rewards you are implementing. For example, `["firefly-trails", "lantern-salute"]` keeps two offers in Firefly's storefront and preserves its six recommendations. Editing a selection, price or benefit and recomposing creates a new local revision.

Implement perks in the project's own editable source. Create `src/server/ForgeShopRewards.luau` returning a table keyed by the draft IDs. For a pass, set its entry to `true` once the game actually applies the benefit from the player's server-owned `ForgeShopSession[offerId].Owned` attribute. For a developer product, provide a synchronous eligibility function taking the player and returning `true, message` or `false, message`. A rejection keeps the credit. Apply the reward on a successful change to `Uses`. The shop owns `Purchases`, `Credits`, `Uses` and `Owned`. A client-only cosmetic can listen for replicated changes. Keep any Studio-only reward listeners guarded with `RunService:IsStudio()`. An offer without a reward connection is explicitly labeled as an inventory preview.

For Firefly, the pass enables two carrying trails. The repeatable product banks a lantern salute which can be redeemed after a successful delivery. Prove these benefits in gameplay as well as checking the shop receipt. The Studio simulation uses session memory. Real sales, Roblox receipt delivery across servers, persistent grants and publication have separate requirements. [Offer design and production guidance](monetization.md) · [Public release checks](release-review.md) · [Roblox developer products](https://create.roblox.com/docs/production/monetization/developer-products)
