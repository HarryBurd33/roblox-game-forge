# Public release review

Use this workflow when preparing a Roblox experience for public access, updating a released place, changing its audience, or using Publish As. It produces a local review packet for **one saved place, destination universe and proposed listing**. An owner makes the public-release decision separately. For a multi-place experience, review all reachable content in the questionnaire, run QA for each changed place, and attach the other places' review evidence to the release being handed over.

## Prepare the exact candidate

Before authoring, use the [originality review](../skills/roblox-game-forge/references/release-and-offers.md#before-committing-to-a-design)
and the game brief. Repeat that comparison against the actual title, art,
characters, code, sound, branding and promotional materials on this candidate.
Record the evidence in the listing and asset rights reviews. Resolve reported
rights issues and recheck current sources before any public handoff.

The local inventory check applies to listed asset keys, detected asset IDs,
assets with a Studio target, and rows marked `used`, `in use`, `shipping` or
`published`. An unused catalog candidate can stay undecided. A used asset
needs a creator, source, rights basis, date and upload decision. Record
`yes` in `upload_authorized` for verified authorization. The checker also
accepts `approved`, `authorized` and `true`, ignoring case and surrounding spaces.
For reuse without an upload, use `not required` with a specific reason in
`notes`. Verify the actual right to use the item separately. These fields
document review and grant no authority to spend money or upload material.

## Compare review packets

For an update, establish which version actually went live. Preserve the
associated local packet digest in the private handoff. For example, to inspect
changes offline, replace `PRIOR_PACKET` with that 64-character digest.

```sh
python3 scripts/studio.py release --project "My Game" check --since PRIOR_PACKET --json
```

Version 2 receipts retain the relative file names and their hashes alongside
fingerprints of QA, policy observations and the rule list. Inspect `added`,
`modified` and `removed` and check all three status fields. A removed file may
simply have left the review scope. Investigate missing evidence and live changes
separately. An unavailable policy comparison keeps the preflight blocked.
The same option works with `preflight` after its online refresh. It never
reuses the old decision to approve a changed build.

Version 0.7.0 changes the packet digest. Preserve older receipts. They lack
input lists, so compare their original evidence manually and run a fresh
review. The local digest detects inconsistent saved inputs. It cannot
authenticate a human reviewer, monitor a live game, or establish legal clearance.

## Run the review

From this checkout, substitute the real project directory and the project-relative place path.

```sh
python3 scripts/release.py --project "My Game" init --place "builds/Game.rbxlx"
python3 scripts/release.py --project "My Game" refresh
python3 scripts/release.py --project "My Game" check --json
```

`init` preserves existing records. For a new revision, review the changes and update the candidate path and `place_sha256` in `game-forge/release-review.json`. `refresh` retrieves public official sources into `game-forge/policy-sources.json` and reports added, removed or changed pages. An unavailable page blocks the public preflight. Open the links and read the current requirements, including linked terms that apply to the specific game.

1. **Identify the destination.** Fill `game-forge/release-metadata.json` with the Creator Dashboard owner/group, universe and place IDs as strings, broadest intended audience (`kids`, `select`, `16+`, or `18+` for Restricted), assigned Roblox rating (`minimal`, `mild`, `moderate`, `content-may-vary`, or `restricted`), and distribution regions. Record `all available` if that is the actual selection. Compare the place behind those IDs with this file in Studio. An unassigned destination can have a draft, but needs its real identifiers for the public handoff.
2. **Match the listing and shop.** Enter the actual public name and description. List the local paths for the proposed icon, thumbnails and videos in `listing_media`. For dashboard-managed or automatically generated media, save its identifier and a redacted preview as listing evidence. Include localized text, promotional copy and other shipping media as supporting files. `asset_keys` names the assets actually used from `game-forge/assets.csv`. `offers` lists only offers that players can access in this release. Use `[]` when there are none. For each offer record `kind`, `name`, `benefit`, `product_id`, `universe_id`, and booleans `paid_random` and `paid_item_trading`. Use the platform's identifier for its offer type. Review runtime prices and actual entitlements. Declaring a pass or developer product adds its official implementation and regional pricing guidance to the refreshed sources. [Passes](https://create.roblox.com/docs/production/monetization/passes), [developer products and fulfillment](https://create.roblox.com/docs/production/monetization/developer-products), [regional pricing](https://create.roblox.com/docs/production/monetization/regional-pricing). The recommendations in `game-forge/monetization.json` carry local IDs and sample prices.
3. **Bind the QA.** Use the [pipeline](pipeline.md) to record the brief, build, playtest, uncoached first player, repairs/retest, reopen and review. Include the *exact place file* as an individual `--artifact` of both the build and the reopen. For playtest, first-player and reopen evidence, set `place` to that exact relative path, or retain a descriptive Studio place name and add its exact `place_sha256`. Any explicit place file path and hash must both identify the candidate. Reopen the saved file with actual player input, using `mode: "reopen"`. If a stage is stale, repeat the affected observations and record them for the new build revision.
4. **Review each rule.** Edit the generated entries under `rules` in `game-forge/release-review.json`. Use `reviewed` for an applicable rule with passing evidence. Use `absent` for a conditional feature you verified is absent. A pending, failing, unknown or unsupported result keeps the review blocked. Name the reviewer, state the observation, and list one or more project-relative evidence files. A single dated report may cover several rules if its sections identify the specific observations. Use `additional_rules` for game-specific rules with an array of official `sources` as well as the ordinary review fields. Add supporting documents, license texts and external content inventories to `supporting_files`. Record the UTC date when you read the live policies in `policy_read_on`.
5. **Attest and preflight.** Run `check --json`. Inspect its issues, place hash, detected assets and script signals, input files and QA revisions. Resolve each finding. Once the only remaining issue asks for attestation, a named reviewer records their decision against the displayed digest. Run the live preflight immediately before presenting the public action to the owner.

```sh
python3 scripts/release.py --project "My Game" attest --for PACKET_SHA256 --reviewer "Reviewer name"
python3 scripts/release.py --project "My Game" preflight --json
```

`local-review-current` means the indexed local evidence and named review still match this candidate and today's verified policy snapshot. A changed place, policy, review, QA revision, listing, referenced media, signed evidence, asset inventory or monetization draft needs a fresh review. On a later UTC day, refresh, reread the live rules, update the review date and attest again. The same-day requirement is a Forge review convention. Exit 0 indicates success for the requested operation, 1 indicates blocked review, and 2 indicates CLI argument errors. The public handoff uses **preflight**, which fetches current sources. The owner verifies the live destination, moderation, audience and settings immediately before any public action.

## Evidence to collect

The official guidance below was checked **December 4, 2026**. The creator or group owner should review the account and experience in Creator Hub. Record eligibility results and dates. Omit credentials, ID documents, account recovery details and identifiable player data from evidence.

| Review area | What to establish for this candidate |
| --- | --- |
| Terms, community, regions and feature discovery | Identify the creator's jurisdiction, target territories, applicable Creator Terms, linked annexes, Community Standards and regional restrictions. Follow the terms branch for the EEA, UK and Switzerland where applicable. Walk the actual user journey and list game-specific features such as generative AI interaction, free-form creation, voice, social hangouts, off-platform links, subscriptions, virtual commerce or branded content. For each extra feature, add the applicable official source, policy decision, evidence and reviewer. [Terms](https://en.help.roblox.com/hc/en-us/articles/115004647846-Roblox-Terms-of-Use), [EEA, UK and Switzerland terms](https://en.help.roblox.com/hc/en-us/articles/52986395990932-Roblox-Terms-of-Use-for-the-European-Economic-Area-the-United-Kingdom-and-Switzerland), [Community Standards](https://about.roblox.com/community-standards), [regional restrictions](https://en.help.roblox.com/hc/en-us/articles/41116913453844-Regional-Restrictions-on-Features-and-Content), [generative AI example](https://create.roblox.com/docs/generative-AI). |
| Publishing eligibility for 16+ and Trusted Friends | Capture the applicable owner's good standing, account tenure and age-check eligibility, release permission on this specific experience, and dashboard questionnaire result. At source review the baseline was an account at least two days old and an age check. The initial age-restricted-content answer determines the next questionnaire steps. Check Manage Audience for this specific release or update. [Publish games and places](https://create.roblox.com/docs/production/publishing/publish-games-and-places), [audience requirements](https://create.roblox.com/docs/production/publishing/kids-and-select). |
| Roblox Kids and Select | For Kids (ages 5–8) or Select (ages 9–15), verify the owner's additional age-dependent verification, 2-step verification, fee or qualifying subscription and the experience's **completed** evaluation for that audience. At source review, ordinary evaluation used 100 qualifying unique plays within 60 days plus safety review. Subscription eligibility required two consecutive active months. Record the dashboard result, including any expedited route actually used. A pending trial supports only its current audience. Kids accepts Minimal/Mild and Select also accepts Moderate. [Kids and Select](https://create.roblox.com/docs/production/publishing/kids-and-select). |
| Maturity and public presentation | Answer for the strongest content a player can encounter, its frequency, and all accessible places. Review questionnaire changes and assigned regional IARC ratings in Creator Hub, including Roblox's staged assignment/acceptance workflow for eligible Kids and Select games. Restricted content requires the appropriate 18+ verified audience. Review special 16+/18+ rules such as social hangouts, private spaces and extended AI interactions. Public-facing text and imagery for age-restricted experiences must suit general audiences. Compare listing claims, genre, icon, thumbnails and localization to actual gameplay. [Content ratings](https://create.roblox.com/docs/production/promotion/content-ratings), [age-restricted content](https://en.help.roblox.com/hc/en-us/articles/15869919570708-Age-Restricted-Content-on-Roblox), [public listing](https://create.roblox.com/docs/production/publishing/publish-games-and-places). |
| Assets, items and the place | Inventory original and third-party meshes, audio, images, fonts, branding, scripts, accessories and listing media. Establish provenance, exact license, commercial and promotional use where applicable, attribution, derivatives, asset permissions for this universe and moderation outcomes. Inspect Toolbox descendants, scripts and runtime dependencies in Studio. Verify underlying rights where a model embeds third-party work. Record asset IDs/versions, actions and the inspected place hash. [Asset access and moderation](https://create.roblox.com/docs/projects/assets), [Toolbox inspection](https://create.roblox.com/docs/projects/assets/toolbox), [Creator Terms](https://en.help.roblox.com/hc/en-us/articles/115004647846-Roblox-Terms-of-Use). |
| Communication, privacy and ads | Map chat, text fields, names, signs, drawing surfaces and data flows. Exercise required TextChatService routing, direct-chat permissions, filtering and privacy/age settings as applicable. Review analytics, retention, deletion and third-party endpoints against applicable terms. For ads or sponsorships record eligibility, placement, disclosures, targeting and blocked-user behavior, including policy lookup failure. Review the age restrictions for the particular ad format. [Chat guidelines](https://create.roblox.com/docs/chat/guidelines), [privacy policy](https://en.help.roblox.com/hc/en-us/articles/115004630823-Roblox-Privacy-and-Cookie-Policy), [Advertising Standards](https://en.help.roblox.com/hc/en-us/articles/13722260778260-Advertising-Standards). |
| Purchases, randomized items and trading | Verify intended product IDs, owning universe, live price display, benefit, fulfillment and repeat handling. Inspect for misleading urgency, free-Robux claims or undisclosed terms. Include indirect purchases using Robux-funded currency, keys, boosts and modified odds. For paid random items show all possible outcomes and actual numerical odds **before** commitment. Test region/eligibility decisions through PolicyService, including a denied user and unavailable policy response. Check paid-item trading eligibility separately. [Monetization](https://create.roblox.com/docs/production/monetization), [paid random items and trading](https://create.roblox.com/docs/production/monetization/paid-random-items). |

A completed rule can look like this (illustration only).

```json
{
  "result": "reviewed",
  "reviewer": "Release QA",
  "observation": "Compared the private destination's icon, text and gameplay screenshot with the saved build. All three show the shipping first area.",
  "evidence": ["game-forge/evidence/listing-review.md", "media/launch-icon.png"]
}
```

The XML check inventories literal Roblox asset URLs in supported XML properties and embedded scripts and looks for named commerce, trading, chat and ad APIs in embedded source text. A signal can occur in a comment or disabled script. If a flagged feature is absent, record a `signal_explanation` that identifies the call site and why it cannot run in this build. If a literal script asset ID only appears in a comment or unused branch, record each ID and the inspected reason in the top-level `unused_script_asset_ids` object. IDs in actual content properties still require an inventory entry. Assets loaded dynamically, updated packages, linked universes and platform settings require Studio/dashboard inspection. Binary `.rbxl` checks identify the format and hash the file. Set `studio_inventory` to a separate project-relative JSON report. Include `place`, `place_sha256`, `inspector`, `run_id`, `script_observations`, `feature_observations`, `asset_ids` (numeric strings) and `signals` (applicable names from `communication`, `advertising`, `commerce`, `paid-random-or-trading`). Empty lists are valid when the Studio inspection found none. A complete local packet records a reviewer's observations. Roblox evaluates moderation and platform eligibility independently.
