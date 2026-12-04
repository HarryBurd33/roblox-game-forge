# Offers and public releases

## While building

Open `game-forge/monetization.json` with the brief. The starter normally drafts three one-time passes and three repeatable developer products, with a defined benefit, sample Robux price and free-player experience for each. For an older project, run `python3 scripts/studio.py offers --project GAME plan` from the Forge checkout. Preserve the owner's edits. Drop or change unsuitable benefits as the design develops. An explicit no-purchases brief gets an empty catalog. For selected offers, use the checkout's `docs/monetization.md` for current price display, pass access and durable receipt fulfillment. Keep proposed offers separate from actual products and prices in the release listing.

## Before any public upload, update or audience expansion

1. Identify the saved place file, destination universe/place, listing, assets, intended audience and actual purchasable products. From the checkout, run `python3 scripts/studio.py release --project GAME init --place builds/Game.rbxlx`, substituting the exact project-relative place. The checkout's `docs/release-review.md` explains the records and fields.
2. Run `python3 scripts/studio.py release --project GAME refresh`. Read the linked official policies. Inspect the actual place, scripts, assets, listing media, shop and playtest evidence. Check feature-specific policies and add applicable official sources for subjects outside the built-in inventory. Record observed facts, evidence files and today's UTC review date. Ask for targeted Creator Dashboard evidence when eligibility, moderation, permissions or the content rating depends on an owner-only view.
3. Run `python3 scripts/studio.py release --project GAME check --json`. Fix or report each issue. After checking the complete packet, record the reviewer who actually performed the review using `attest --for PACKET_SHA256 --reviewer NAME` on the same command and project. Never assign an owner's name to an automated review.
4. Run `python3 scripts/studio.py release --project GAME preflight` immediately before a public handoff, even after a previous pass. If tools, current sources or required evidence are unavailable, leave the public release blocked and identify the missing evidence. Only a successful preflight supports presenting this exact candidate to the owner for their separate publication decision. A changed build, shop, audience or listing requires renewed review.

Roblox makes the final account eligibility and moderation decisions. Someone publishing independently through Studio or Creator Dashboard is outside this local workflow. [Roblox publishing](https://create.roblox.com/docs/production/publishing/publish-games-and-places) · [Community Standards](https://about.roblox.com/community-standards)
