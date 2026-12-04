# Use a downloaded GLB in a local Roblox place

Acquire the exact [Polyfork library asset](library.md), then prepare its local Roblox source. Give the visual a tag that you will assign to an authored Workspace Part or Attachment.

```sh
python3 scripts/library.py acquire --project games/my-game --id camp-water-jug-1aba54
python3 scripts/mesh_import.py prepare --project games/my-game --id camp-water-jug-1aba54 --tag ForgeCampJug --scale 3.7
python3 scripts/studio.py compose --project games/my-game
```

`prepare` reads the saved acquisition receipt, verifies the original file, and writes the geometry ModuleScript into `src/shared/` and its renderer into `src/client/`. It preserves existing source edits. `--scale` sets the number of Roblox studs per original model unit. The example makes the jug roughly 1.65 studs tall.

Put the tag on a Workspace BasePart, or on a direct Attachment child of a BasePart. Author the tagged marker in editable game source if it needs to survive every compose. For example, a server setup script can call `marker:AddTag("ForgeCampJug")` after creating and positioning the marker. You can also set the tag in Studio and save the edited local place. The tag's CFrame defines the mesh's original model origin and orientation. The visual follows the marker's carrier. Keep gameplay collision and a usable fallback on the authored carrier. The renderer leaves that carrier visible.

Play the local place in Studio. On the client, expect `[ForgeMesh] Ready camp-water-jug-1aba54 … (694 triangles)` in Output and a `ForgeMesh_camp_water_jug_1aba54` MeshPart under the tagged instance. Check its color and placement from the player view. The MeshPart has the source, SHA-256, and triangle count as attributes. The script builds one EditableMesh per asset per client and shares its geometry across tagged markers. A runtime allocation or permission failure emits a `[ForgeMesh] Fallback` warning and leaves the authored carrier available. For a published experience, check Roblox's EditableMesh settings, permissions, and device memory budget separately. [Roblox EditableMesh documentation](https://create.roblox.com/docs/reference/engine/classes/EditableMesh)

The converter supports self-contained, static Polyfork props with indexed triangle geometry, opaque matte materials, three-component vertex colors, normals, and translation-only node transforms. It bakes the translations and uses Roblox SmoothPlastic for the source matte material. It accepts up to 5,000 triangles and reports unsupported features such as textures, rotation or scale in GLB nodes, skinning, and animations. The source files and geometry run locally without asset uploads or Roblox asset IDs.

The geometry module carries the original creator credit, asset URL, CC BY 4.0 link, and a description of the conversion. Keep those together when sharing adaptations, and record Studio placement and playtest evidence in the game records. [Polyfork mesh terms](https://polyfork.dev/licensing)

## Verified conversion

The downloaded Camp Water Jug (694 triangles) and Camp Cooler (664 triangles) both generated Roblox source. The jug geometry was cross-checked against the original Camp Delivery rebuild. Test the assembled place on your target Studio client to verify the visual and fallback.
