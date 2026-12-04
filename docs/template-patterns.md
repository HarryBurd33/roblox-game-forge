# Using the vault and Studio templates

## Find an asset in the local vault

Forge can search an extracted Adam Does Roblox Vault by filename, pack and creator. Link the extracted vault once per checkout. Its location stays in the ignored `.forge/vault-source.json` file. A one-off `--vault` argument or `ROBLOX_FORGE_VAULT` environment variable takes precedence. The vault is optional.

```sh
python3 scripts/vault_assets.py --vault "/path/to/Adam Does Roblox Vault" link
python3 scripts/vault_assets.py search "interface click" --kind audio --limit 3
python3 scripts/vault_assets.py describe "13 Assets/Kenney/Interface Sounds/Audio/click_001.ogg"
```

Use `describe` on a chosen result before importing it. Save its creator, path, license evidence and hashes with the game's asset records. A Poly Haven glTF can depend on a buffer and texture files. For the supplied Lantern_01 model the receipt fingerprints the glTF, its binary buffer, three textures, the source manifest and the scope of the license. Keep those companion files together if using that model. Search results can include multiple formats of the same asset. A Studio import, usage permissions in the target experience and a visual or audio playtest are subsequent steps.

The supplied ZIP and extracted vault contained 8,398 matching files by name, size and CRC32. The collection includes 1,484 Markdown files as well as models, interface art and sound. The helper searches supported asset formats in Kenney and RhosGFX packs that carry qualifying local CC0 evidence, and Poly Haven entries with a matching creator manifest and scoped CC0 notice. It also returns the license and creator evidence for inspection. The vault's root license assigns separate terms to the writing: Adam Does Roblox's main notes use CC BY-NC 4.0 with a separate code exception, and the listed adapted LihFolk Vault V2 sections use CC BY 4.0. Its notes on shop menus and receipt delivery informed the original test scenarios below. The vault and third-party scripts remain local. [LihFolk Vault V2](https://github.com/lihfolk-cy/v2-vault) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) · [Kenney Interface Sounds](https://kenney.nl/assets/interface-sounds) · [Poly Haven license](https://polyhaven.com/license)

The [optional gameplay kits](kits.md) implement original pass-pad, free-wheel and code mechanics that Codex can install into a game.

## What the three places contributed

The supplied binary place files were inspected as data. Their configuration, script roles and purchase or redemption paths provided the following design and playtest cases for Forge. The guides inside the templates describe actions for someone deploying those templates.

| Reference | What the place contained | How to use the pattern |
| --- | --- | --- |
| GamePass Pads | Four world models, four pass IDs initialized to zero, a shared pad configuration, a server purchase controller, separate perk logic and client feedback. | Keep the catalog and benefit code separate. In an optional physical shop, approaching a pad can show the offer. Open confirmation from a deliberate action. Test unconfigured, available, canceled and already-owned states. An owned pass should still identify the benefit and cannot grant a second unlock. |
| Spin Wheel | Eight weighted outcomes and three unconfigured spin bundles. Its server checks paid-random-item eligibility, tracks purchase IDs, and saves player spin state. | A repeat purchase has two distinct events: receiving a credit and consuming it. Show the credit count, confirm the spend and test two separate purchases plus a repeated delivery of the same receipt. For Firefly the credit buys a specified celebration. If a future game explicitly asks for paid spins, review the current Roblox rules and test denied and unavailable eligibility checks before enabling that feature. [Paid random items](https://create.roblox.com/docs/production/monetization/paid-random-items) |
| BloxBase Codes System | A client form calls a server redemption function. The private server configuration defines reward amounts and optional UTC expiry. The sample records a claim using a data store and then calls a separate reward function. | For a requested code feature, keep the code table on the server. Exercise an unknown code, an expired code, a valid code twice, and a failed save. Make the claim and reward recoverable together so a player cannot lose a reward between those steps. This same failure case applies when moving a simulated shop to live receipt handling. [Roblox developer products](https://create.roblox.com/docs/production/monetization/developer-products) |

## Run the shop checks in Studio

1. Start in ordinary gameplay. Open the shop, inspect a pass and cancel. Verify the shop still reports it as available, its effect has not activated, and the player can close the shop and move.
2. Buy the pass with the Studio simulation. Reopen the offer, read its owned state and check the actual cosmetic in the game. A second attempt leaves the entitlement count unchanged.
3. Simulate two purchases of the same repeatable product. Verify each distinct purchase adds one credit. Replay the same receipt through the test seam and verify the balance stays fixed. Redeem a credit through the player interface, observe the benefit, and check the new server balance. Redeeming with no balance must leave game state unchanged.
4. On each supported input profile, close and reopen the shop, inspect the longest offer description and make sure confirmation, cancellation and ordinary controls remain reachable. Record the actual Studio target, inputs, visible feedback and server-owned state. A Studio-only receipt can demonstrate a session's behavior. Durable cross-server recovery and live prices require their own tests before selling products. [Passes](https://create.roblox.com/docs/production/monetization/passes) · [Roblox purchase data](https://create.roblox.com/docs/cloud-services/data-stores/player-data-purchasing)
