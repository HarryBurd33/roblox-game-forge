# Mac acceptance, December 4, 2026

**Firefly Trail** began with the idea “Guide a lost firefly home by stepping on two moonlit stones in order.” The starter created a private project, source layout, a unique Workspace marker and a local place. Source composition added server mechanics and a client HUD. We matched the marker and revision inside Studio before Play.

| Check | Observed outcome |
| --- | --- |
| Invalid action and repeat | Walking to the gold destination first left the score at 0. Picking up at the blue stone and returning to gold earned 1. The next complete trip earned 2. |
| Reopen | A second Studio instance opened the saved file with the same identity and both editable scripts. A fresh player completed the route, and the HUD and server both read 1. Server log history contained no error entries in this replay. Studio Output also reported the asset-type warning for ID `203785492` previously seen in Camp Delivery. |
| Independent controls and usability | A separate agent with no access to the solution used A, W and D in a staged, byte-identical copy. The HUD explained the objective. The agent earned 1 and then 2, and observed that the gold pad looked more like a platform than a lantern. This was a desktop agent test. |
| Capturing actual gameplay | Studio captured a complete gameplay video without capture warnings. FFmpeg used two selected ranges and a slow-motion replay to generate a 1080×1920, 30 fps, 240-frame, eight-second MP4. |
| Free asset discovery and runtime | A live refresh counted 3,836 models. The Camping Lantern contains a translucent glass material that the local importer rejected. Forge prepared the compatible Andon Floor Lantern, checked the embedded rights and matched the receipt hash to the rendered MeshPart. During Play it was visible, measured 2 × 3.48 × 2 studs, and reported 404 triangles. [Andon Floor Lantern by Polyfork](https://polyfork.dev/asset/andon-floor-lantern-b1b7ea) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Revision tracking | The initial brief, source, playtest, independent tester record, reopen, review and promo were indexed. Source changes to improve the destination made the previous build evidence stale for the revised game. |
| Phone review | A local test client paired with a temporary server over HTTP loopback and trusted HTTPS loopback. It read stage changes and round-tripped an artifact decision. Wrong tokens and stale decisions were rejected. The phone servers stopped after the tests. Physical-phone and home-network operation depend on the specific device, routing and trusted certificate. |

The original scored place was revision `f3fd3205a76ad8f174a2`, SHA-256 `418a3a5ddd38af711805b1aa75e76b0bce73ca74db9046bdf01441ee10958f9c`. The lantern SHA-256 was `1b5b5623bf67e343cbde052a80037efd9365c8c65f4c99fb14d29cf2b40c3389`. Each creator's local games, captures and review database remain under the ignored game workspace. [One-idea workflow](one-idea.md) · [Asset conversion limits](mesh-import.md) · [Earlier touch test](mac-studio-verification.md)

## Revision after the first-time review

The first tester's feedback led to an actual change. Codex added a lantern post and the attributed Andon Floor Lantern to the gold destination in Firefly. A second, previously unexposed agent played revision `e5057e6ebd81b005f2ed` by keyboard, saw the lantern and completed the route twice. A separate staged copy started at zero, rejected an early destination visit and finished at two on both HUD and server. The staged file matched SHA-256 `dffefc0e3d74cc57f2fc75a715728688130139da155c4d195336ad63b61de193`. A final three-shot cut from the second agent's recording contained 270 frames over nine seconds.

A separate Studio kit test started at 10 soft-currency coins. The first purchase cost 6 and the duplicate and unaffordable purchases left the balance at 4. Earning 4 produced a balance of 8 and an immediate repeat earned zero. The same fixture exercised event boundaries, three procedural prop presets and two native effect presets. [Kit implementation and limits](kits.md)

The controller check found `GamepadEnabled=false`. Sending a key named `ButtonA` through the available keyboard bridge produced `UserInputType.Keyboard`. Genuine gamepad input and physical controller gameplay remain unverified; the editor was returned to Edit and its device simulator to the default profile.
