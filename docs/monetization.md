# Optional Robux offers

Forge drafts local Robux recommendations when it creates a game project. The draft lives at `game-forge/monetization.json`. A typical plan contains three one-time passes and three repeatable developer products. Each offer describes its exact cosmetic benefit, a sample Robux price, and what free players can still use. The recommendations keep progression, abilities, matchmaking, competitive outcomes, and the core game loop free.

The generator uses words from the game idea to pick a theme and uses wording from the idea when it has no matching theme. A pass can unlock themed outfits, photo frames or profile-card options while access remains active. A developer product can grant a saved token for a personal celebration, a session of menu wallpaper, or a timed alternate soundtrack. These are design candidates. As the game takes shape, revise the proposals to use actual mechanics and available art, and compare each candidate with the game's earned rewards before selecting one.

An explicit free-only or no-purchases brief produces an empty plan. The generator checks the idea and frozen `--require` criteria for common opt-out wording, excluded offer types, and constraints such as no music or no avatar customization. A brief can specify free-to-play entry and still allow optional cosmetic proposals. Review the full brief and its recorded corrections before keeping any offers, especially for restrictions that require interpretation.

## Existing projects

Run these commands from the Forge checkout. `plan` creates a proposal for a project that lacks one and preserves a saved proposal verbatim. Projects created before the frozen intake use their saved brief and handoff. `report` shows an existing draft and gives an error if the file fails schema validation. Add `--json` to either command to print the validated record.

```sh
python3 scripts/studio.py offers --project "/path/to/game" plan
python3 scripts/studio.py offers --project "/path/to/game" report
```

Edit the saved JSON to refine, add or remove candidates. A draft uses `schema_version: 1` and the status `draft` or `free_only`. A free-only plan has an empty `offers` list. Each offer has an `id` such as `trail-postcard`, a `kind` of `pass` or `developer_product`, a `name`, a `benefit`, a positive integer `sample_price_robux`, and a `free_player_access` description. Offer IDs are unique local design labels. Keep any live product IDs under separate, owner-approved implementation and release records. The full set of required top-level fields is `schema_version`, `status`, `idea`, `theme`, `offers`, `review`, and `references`.

## If the owner chooses to sell an offer

- Use passes for access purchased once. Check the entitlement on the server at the point of use and make ordinary pass benefits depend on active access. `UserOwnsGamePassAsync` can return true during a pass trial. A benefit that persists after access ends requires a confirmed purchase through `GetPassOwnershipAsync().Owned`. Recheck on join and after a server purchase-finished signal. [Roblox passes](https://create.roblox.com/docs/production/monetization/passes)
- Use developer products for repeatable purchases. Use one server `MarketplaceService.ProcessReceipt` callback for the experience. Validate the product against the server's catalog. Atomically persist the player's grant and unique `PurchaseId` in the same durable state update. Return `PurchaseGranted` only once persistence confirms the benefit, including a verified previous grant, and return `NotProcessedYet` on a transient or unresolved failure. Treat `PromptProductPurchaseFinished` as a prompt event. Test duplicate delivery, two servers handling the same receipt, disconnect, rejoin, and a write failure. [Roblox developer products](https://create.roblox.com/docs/production/monetization/developer-products) · [Roblox player data and purchasing](https://create.roblox.com/docs/cloud-services/data-stores/player-data-purchasing)
- In a custom shop, look up the current player-specific `PriceInRobux` at runtime using `MarketplaceService:GetProductInfoAsync` for the correct pass or product type. Display the same price as the platform prompt. Test two simulated prices and a lookup failure. The numbers in the draft are examples for a design discussion. [Roblox regional pricing](https://create.roblox.com/docs/production/monetization/regional-pricing) · [Roblox price optimization](https://create.roblox.com/docs/production/monetization/price-optimization)
- Let players open the shop by choice, read the actual benefit and price, back out without penalties, and continue playing free. Keep promotional language age-appropriate and accurate. These suggestions use fixed rewards. If a future design adds paid random rewards or paid item trading, review the applicable `PolicyService` eligibility checks and the disclosure rules. Buying a virtual currency that can be spent on randomized rewards can also trigger the paid-random-item rules. [Roblox monetization guidance](https://create.roblox.com/docs/production/monetization) · [Roblox paid random items](https://create.roblox.com/docs/production/monetization/paid-random-items)

Creating or revising a recommendation is a local file operation. A playable shop, live product setup, and publication each require work beyond this draft.
