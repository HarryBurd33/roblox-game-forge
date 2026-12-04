# Camp Delivery at Cedar Creek

Walk from the campsite tap to the camp kitchen with a full jug. Each delivery earns one point. Trying the kitchen with an empty jug gives you directions back to the tap. Resetting your avatar empties the jug and preserves your deliveries for the current session.

## Play in Roblox Studio

1. Open [CampDelivery-482f17a6.rbxlx](CampDelivery-482f17a6.rbxlx) in Studio and press **F5** to spawn.
2. Walk to the teal **Campsite Tap** on the left. Press **E** or tap **Fill jug**. The HUD shows **JUG FULL**.
3. Walk to the orange **Camp Kitchen** on the right. Press **E** or tap **Deliver jug**. The HUD adds a delivery and shows **JUG EMPTY**.

The saved place contains editable parts for the trail, tents, trees and counters. The server owns each player's jug contents and score. The Polyfork jug is drawn locally from mesh data bundled in the place.

## Edit or rebuild

| Change | Source | Studio location |
| --- | --- | --- |
| Campsite layout and original fallback jug | [scene.luau](scene.luau) | `ServerStorage.CampScene` |
| Prompts, rewards, carry and respawn | [gameplay.server.luau](gameplay.server.luau) | `ServerScriptService.CampGameplay` |
| Score and guidance | [hud.client.luau](hud.client.luau) | `StarterPlayer.StarterPlayerScripts.CampHUD` |
| Polyfork mesh geometry and display | [mesh converter](assets/mesh_data.py) · [client script](assets/jug.client.luau) | `ReplicatedStorage.PolyforkMeshData` · `StarterPlayer.StarterPlayerScripts.CampJugVisual` |

From this example directory, use Python 3.9 or later and choose a new output filename.

```sh
python3 rebuild.py CedarCreek-Edited.rbxlx
```

Open the generated file and press **F5**. Its server script creates the stage from the scene source. To keep the generated scenery available for editing between play sessions, run the following once in Studio's **Edit** command bar in the newly rebuilt file, then choose **File → Save to File**. The delivered place already contains this scenery.

```lua
require(game.ServerStorage.CampScene)()
```

The code and original scenery use the [MIT license](LICENSE). **Camp Water Jug by Polyfork** and the embedded geometry derived from it use CC BY 4.0. Keep the credits with redistributed copies. [Asset receipts and attribution](ASSETS.md)

The desktop keyboard and emulated phone touch playtests both observed scores of **0 → 1 → 1 → 2**. [Mac verification](../../docs/mac-studio-verification.md) · [Recorded observations](playtest.json)
