# Camp Delivery · Mac Studio verification

**Passed on December 4, 2026.** In local Roblox Studio 0.749.0.7491426, both keyboard and emulated touch produced **0 → 1 → 1 → 2**. The avatar carried the exact Polyfork Camp Water Jug. The saved place reopened with its editable stage, and a separate place built from source passed the same loop. [Open the example](../examples/camp-delivery/README.md) · [Timestamped observations](../examples/camp-delivery/playtest.json)

![Two deliveries on the phone emulator, with the empty jug visible next to the avatar](evidence/camp-delivery-playtest.jpg)

## What the player did

| Action | HUD and server score | Jug and feedback |
| --- | ---: | --- |
| Spawn, walk to the tap, then fill | 0 | Empty at spawn, full after using the tap. HUD directs the player to the kitchen. |
| Walk to the kitchen and deliver | 1 | The jug empties. The HUD confirms the delivery. |
| Use the kitchen again | 1 | The HUD says the jug is empty and directs the player back to the tap. |
| Walk back, refill, and deliver again | 2 | The jug empties after the second award. |

The desktop run sent **E** to the native proximity prompts. The saved-file run used Studio's **iPhone 17 Pro landscape** profile, with an 874 × 402 simulator resolution. Both used the official Studio bridge to walk the avatar at normal speed. Each phone station action registered a processed `Touch` event. The phone's on-screen joystick was visible. Physical touchscreen hardware and joystick traversal were outside the exercised path. Client HUD text fit at every sampled state.

A fresh-session check tried the kitchen before filling and left the score at zero. Filling twice then delivering earned exactly one point. In a separate reset check the avatar carried a full jug at score two, used the normal Roblox reset menu, and respawned healthy at camp with an empty jug and score two. [Client and server readbacks](../examples/camp-delivery/playtest.json)

## Place identity and local save

1. The official Studio bridge initially listed no places. The build created `CampDelivery-482f17a6.rbxlx` with an identifying folder, a 130 × 1 × 110 baseplate, and a neutral spawn at (0, 0.2, 10). Opening it triggered Studio's official update from 0.745 to 0.749. Reopening the file after the update selected the intended place.
2. Before the first edit, Studio reported **Edit**, the exact filename, local place ID **0**, marker `Workspace.CampDeliveryFixture_482f17a6`, an empty server script service and no campsite model. The build installed the scripts in Edit and ran the scene builder there. Studio reported **171 stage parts**, two counters at (−9, 2, 0) and (9, 2, 0), and 13 parts in the fallback jug.
3. After the first desktop run, the HUD was moved to the upper right to clear the chat hint. The client mesh attachment was updated to use the generated mesh's bounds. **File → Save to File** confirmed the destination. Reading the XML from disk found all five scripts byte-for-byte equal to the reviewed sources, including the generated Polyfork mesh data.
4. Studio closed and reopened the saved file in a new bridge instance. The marker, both counters and the client script persisted. A fresh player started at zero and passed the touch sequence. Studio stopped the test, restored the default viewport, and closed the delivered file.
5. Running the documented rebuild command twice to fresh paths produced byte-identical place files. A separate instance opened one rebuild with the marker and source scripts. Pressing Play generated the scenery from source. Keyboard input completed **0 → 1 → 1 → 2** again.

| Artifact | SHA-256 |
| --- | --- |
| [Saved editable place](../examples/camp-delivery/CampDelivery-482f17a6.rbxlx) · 902,849 bytes | `67a8ef82b3936544636703f44a86e3af0ecde2f3acdcb0fadf483cfd2546e407` |
| [Rebuild command](../examples/camp-delivery/rebuild.py) output · 82,845 bytes | `175d338e36c56bdcc6348549f15b38aa5f186c76888eea1b6240c10752cfd3c6` |
| [Original Polyfork GLB](../examples/camp-delivery/assets/camp-water-jug-1aba54.glb) · 81,724 bytes | `f6eb8cb1cd82ba54758c00c7bb3352652a92bf4b323ebb94b448d462f64bfebf` |

## Output and asset evidence

Both client and server log histories recorded an asset-type mismatch for `rbxassetid://203785492`. It was present in Edit before gameplay. The saved place and game source contain no reference to this ID. Its origin remains unknown. The inspected runs reported no game-script errors.

The client read back a `PolyforkCampWaterJug` mesh measuring approximately **1.13 × 1.65 × 1.47 studs** on the avatar. The package includes the author's unmodified GLB, a local mesh conversion, and the license attribution. Gameplay, saves and rebuilds used local places. [Asset discovery and rights](../examples/camp-delivery/ASSETS.md)
