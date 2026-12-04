-- Each integer ticket in 1..total belongs to exactly one reward.
local Rules = {}

local function whole(value, min, max)
    return type(value) == "number" and value >= min and value <= max and value == math.floor(value)
end

function Rules.validate(config)
    assert(type(config.Title) == "string" and #config.Title > 0, "Wheel title is required")
    assert(type(config.Currency) == "string" and #config.Currency > 0, "Wheel currency is required")
    assert(whole(config.FreeSpins, 1, 10000), "FreeSpins must be a positive integer up to 10000")
    assert(#config.Prizes >= 2 and #config.Prizes <= 8, "Choose two to eight prizes")
    local total = 0
    local names = {}
    for _, prize in ipairs(config.Prizes) do
        assert(type(prize.Name) == "string" and #prize.Name > 0 and not names[prize.Name], "Choose distinct prize names")
        assert(whole(prize.Amount, 1, 1000000), "Prize amounts must be positive integers up to 1000000")
        assert(whole(prize.Weight, 1, 1000000), "Prize weights must be positive integers up to 1000000")
        assert(typeof(prize.Color) == "Color3", "A prize needs a display color")
        names[prize.Name] = true
        total += prize.Weight
    end
    return total
end

function Rules.choose(prizes, ticket)
    for index, prize in ipairs(prizes) do
        ticket -= prize.Weight
        if ticket <= 0 then return index end
    end
    error("Ticket exceeds total weight")
end

return Rules
