-- Configure the published experience only after its owner has created and reviewed
-- its real passes. Use the pass asset ID, not the developer product or place ID.
-- Studio always uses the separate PadsConfig / simulated shop.
return {
    UniverseId = 0,
    Pads = {
        -- Each entry requires PassId (positive integer) and Position (Vector3).
    },
}
