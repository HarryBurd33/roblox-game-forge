-- Server configuration. Only PublicExample may appear on the code station.
return {
    Position = Vector3.new(-13, 1, 10),
    RewardName = "Journal stamps",
    PublicExample = "FIRSTLIGHT",
    -- Keys are uppercase ASCII letters, digits or hyphens, up to 32 characters.
    -- Expiry is an exclusive UTC Unix timestamp; omit it for an evergreen code.
    Codes = {
        FIRSTLIGHT = {Amount = 3},
        LASTSEASON = {Amount = 2, ExpiresAt = 1577836800}, -- 2020-01-01 UTC
    },
}
