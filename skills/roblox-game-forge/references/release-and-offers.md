# Offers and public releases

## Before committing to a design

Identify the appeal of each reference, then describe how the proposed work
achieves that goal independently. Compare the name, icon, characters, world,
interface, music, scripts and promotion. Check the intended audience, attribution,
permission scope and any restrictions on distribution or paid use. In the brief,
record which elements are original, supported by an identified permission,
replaced, or unresolved. Treat a similar title or logo as a reason to investigate.
Use a distinct working name or original placeholder while that question is open.
Do not promise copyright or trademark clearance.

For example, a reference may teach players to cooperate under time pressure.
An original greenhouse challenge can express that goal through shared watering
and harvest decisions, with its own name, art, map and code. Preserve a short
record of the distinction. Ask for missing evidence only when it affects an
element the owner specifically wants to keep.

## While building

Open `game-forge/monetization.json` with the brief. The starter normally drafts three one-time passes and three repeatable developer products, with a defined benefit, sample Robux price and free-player experience for each. For an older project, run `python3 scripts/studio.py offers --project GAME plan` from the Forge checkout. Preserve the owner's edits. Drop or change unsuitable benefits as the design develops. An explicit no-purchases brief gets an empty catalog. For selected offers, use the checkout's `docs/monetization.md` for current price display, pass access and durable receipt fulfillment. Keep proposed offers separate from actual products and prices in the release listing.

## Build and playtest selected offers

From the checkout, `python3 scripts/studio.py shop --project GAME build --open` embeds the selected recommendations as a Studio-only storefront. Ordinary `start` and `compose` use the same builder. An empty plan omits the storefront. To prototype a subset, save its ordered offer IDs as a JSON array in `game-forge/shop-selection.json`; the complete editable draft stays in place.

Author selected gameplay benefits using the checkout's `docs/shop-playtest.md`. Run `python3 scripts/studio.py shop --project GAME playtest --open` to compose, open the exact revision if needed, and test it. The command enters Play, clicks the same buttons as a player, reads visible copy and separately observes the server inventory, then returns to Edit. Inspect its receipt under `game-forge/shop-tests/`. Resolve failures and exercise the actual visual or gameplay benefit as well. A session-only inventory entry is insufficient evidence for a working game-specific perk. When choosing shop art, sound, or pad/code/wheel patterns from a supplied vault, consult `docs/template-patterns.md` and check each asset's own terms.

## Before any public upload, update or audience expansion

Check every used asset's creator, source, rights basis and date. In
`upload_authorized` write `yes` for verified permission or `not required`
with an explanation in `notes` if no new upload is involved. Blank, unresolved
and denied decisions block a used asset. Check reuse terms independently.
List the actual evidence for naming, branding, similarity and reuse under
the listing and asset rights rules. A recorded decision cannot give a tool
permission to upload a file.

1. Identify the saved place file, destination universe/place, listing, assets, intended audience and actual purchasable products. From the checkout, run `python3 scripts/studio.py release --project GAME init --place builds/Game.rbxlx`, substituting the exact project-relative place. The checkout's `docs/release-review.md` explains the records and fields.
2. Run `python3 scripts/studio.py release --project GAME refresh`. Read the linked official policies. Inspect the actual place, scripts, assets, listing media, shop and playtest evidence. Check feature-specific policies and add applicable official sources for subjects outside the built-in inventory. Record observed facts, evidence files and today's UTC review date. Ask for targeted Creator Dashboard evidence when eligibility, moderation, permissions or the content rating depends on an owner-only view.
3. Run `python3 scripts/studio.py release --project GAME check --json`. Fix or report each issue. After checking the complete packet, record the reviewer who actually performed the review using `attest --for PACKET_SHA256 --reviewer NAME` on the same command and project. Never assign an owner's name to an automated review.
4. Run `python3 scripts/studio.py release --project GAME preflight` immediately before a public handoff, even after a previous pass. If tools, current sources or required evidence are unavailable, leave the public release blocked and identify the missing evidence. Only a successful preflight supports presenting this exact candidate to the owner for their separate publication decision. A changed build, shop, audience or listing requires renewed review.

Roblox makes the final account eligibility and moderation decisions. Someone publishing independently through Studio or Creator Dashboard is outside this local workflow. [Roblox publishing](https://create.roblox.com/docs/production/publishing/publish-games-and-places) · [Community Standards](https://about.roblox.com/community-standards)

## Revisit a published experience

Use the actual released version, owner, place, audience and media as the
baseline. If it has a saved version 2 receipt, use
`python3 scripts/studio.py release --project GAME check --since PRIOR_PACKET --json`.
Substitute the full prior packet digest. Investigate every changed, missing
or new item and any QA or policy changes. Preserve earlier evidence when a
comparison is unavailable. Inspect the live listing separately. Never infer
that the last locally reviewed version went live.

On a complaint, license expiry, moderation notice or material change, record
the issue and affected content privately, identify the owner and preserve
evidence. Recommend a reversible replacement or removal for owner review.
Keep affected updates on hold until resolved. Repeat the current preflight
before any public handoff. This procedure runs on demand and offers no legal
certification or continuing monitoring.
