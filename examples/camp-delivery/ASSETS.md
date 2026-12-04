# Camp Delivery assets

## Camp Water Jug

[Camp Water Jug](https://polyfork.dev/asset/camp-water-jug-1aba54) by [Polyfork](https://polyfork.dev/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

| Item | Receipt |
| --- | --- |
| Discovery, 2026-12-04 | Searched `Polyfork jug free low poly 3d model` and `"jug" "polyfork.dev" model camping water jug clay canteen`. Matched `camp-water-jug-1aba54` from the Campground & Lake kit on the [asset page](https://polyfork.dev/asset/camp-water-jug-1aba54) and in the [publisher’s public catalog](https://raw.githubusercontent.com/lucas-martinic/polyfork-catalog/main/catalog.json). |
| File and cost | [Local GLB](assets/camp-water-jug-1aba54.glb), downloaded from the [publisher’s free GLB URL](https://polyfork.dev/cdn/camp-water-jug-1aba54.glb) for $0 without an account. The bundled file is the unmodified download. |
| File verification | GLB 2.0, 81,724 bytes, 694 triangles, three meshes (body, cap and tap lever), zero image dependencies. SHA-256 `f6eb8cb1cd82ba54758c00c7bb3352652a92bf4b323ebb94b448d462f64bfebf`. |
| Redistribution | [Polyfork’s licensing page](https://polyfork.dev/licensing) permits redistribution and adaptation of the free mesh under CC BY 4.0 with attribution and changes indicated. The CC BY grant applies to the mesh. Polyfork licenses its generator source (`.mjs`) and HD edition separately. |

## Rebuild and play

The official Studio Creator Store search for `Polyfork Camp Water Jug` used the free Model filter on December 4, 2026. Its three returned matches were Small Kitchen Set w/ Lantern (113097516543860), Milk Gallon (8610213070), and Jug (8053860168). None identified Polyfork as creator. The build uses Polyfork's own download.

The local build embeds the output of [mesh_data.py](assets/mesh_data.py) as `ReplicatedStorage.PolyforkMeshData`. It merges the three primitives at their authored node positions and centers their combined bounds. The generated data retains the source triangles, corner normals, and vertex color values. The in-game copy is uniformly scaled to 1.65 studs tall and attached to the original carry prop's PrimaryPart.

[The jug LocalScript](assets/jug.client.luau), installed as `StarterPlayerScripts.CampJugVisual`, creates one shared editable mesh per client at play time. Each visible avatar carrying a jug can reference that mesh. The client hides the original parts after the replacement attaches and directs the jug's existing full-state highlight at it. If the local mesh API fails, the original Roblox-parts jug remains visible. This path needs the bundled game source and Roblox Studio to rebuild and play. It has no external mesh URL or asset ID at runtime. Roblox describes baked Data Model Content as scoped to a session, so the build keeps source that regenerates the geometry on every run. [EditableMesh API](https://create.roblox.com/docs/reference/engine/classes/EditableMesh), [Data Model Content scope](https://devforum.roblox.com/t/full-release-introducing-createdatamodelcontent-convert-editable-mesh-and-image-data-into-static-content/4541898)

## Manual mesh editing in Studio

In a local place, choose **File → Import** and select the bundled GLB. In **File General**, turn **Upload to Roblox** off before importing and keep **Import as Package** off. Keep **Add to Workspace** and **Anchored** enabled for static placement. The model uses vertex colors, so leave **Ignore Vertex Colors** off. Save to a local file, reopen it, and confirm the geometry and colors persist before depending on that place file. [Roblox Studio Importer](https://create.roblox.com/docs/studio/importer)

## Original assets

The tents, pines, tap, kitchen, signs, trail and fallback jug were built from native Studio parts in [scene.luau](scene.luau). The HUD uses Studio typography. The original assets and scripts are included under the [MIT license](LICENSE). The exact Polyfork jug rendered on the avatar in the reopened place and the separate rebuild. [Live playtest readbacks](playtest.json)
