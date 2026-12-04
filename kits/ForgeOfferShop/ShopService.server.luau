-- Simulated checkout for a single Studio Play session.
local RunService = game:GetService("RunService")
if not RunService:IsStudio() then return end

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")
local HttpService = game:GetService("HttpService")

local catalog = require(script.Parent:WaitForChild("OfferCatalog"))
if #catalog == 0 then return end

local rewardsModule = ServerScriptService:FindFirstChild("ForgeShopRewards")
local rewards = if rewardsModule then require(rewardsModule) else {}
local offers = {}
for _, offer in ipairs(catalog) do
    offers[offer.id] = offer
end

local sessions = {}
local function setup(player)
    if sessions[player] then return sessions[player] end
    local folder = Instance.new("Folder")
    folder.Name = "ForgeShopSession"
    local entries = {}
    for _, offer in ipairs(catalog) do
        local entry = Instance.new("Folder")
        entry.Name = offer.id
        entry:SetAttribute("Owned", false)
        entry:SetAttribute("Credits", 0)
        entry:SetAttribute("Purchases", 0)
        entry:SetAttribute("Uses", 0)
        entry.Parent = folder
        entries[offer.id] = entry
    end
    local state = { entries = entries, receipts = {}, last = {}, redeeming = {} }
    sessions[player] = state
    folder.Parent = player
    return state
end
Players.PlayerAdded:Connect(setup)
Players.PlayerRemoving:Connect(function(player) sessions[player] = nil end)
for _, player in ipairs(Players:GetPlayers()) do setup(player) end

local function snapshot(state, message, ok)
    local items = {}
    for id, entry in pairs(state.entries) do
        items[id] = {
            owned = entry:GetAttribute("Owned"), credits = entry:GetAttribute("Credits"),
            purchases = entry:GetAttribute("Purchases"), uses = entry:GetAttribute("Uses"),
            authored = if offers[id].kind == "pass" then rewards[id] == true else type(rewards[id]) == "function",
        }
    end
    return {ok = ok == true, message = message, items = items}
end

local function deliver(state, id, token)
    if type(token) ~= "string" then return snapshot(state, "Choose the offer again.", false) end
    if state.receipts[token] == id then
        return snapshot(state, "Receipt already delivered. Your inventory is unchanged.", true)
    end
    if not state.pending or state.pending.token ~= token or state.pending.id ~= id then
        return snapshot(state, "This confirmation has expired. Choose the offer again.", false)
    end
    state.pending = nil
    local entry = state.entries[id]
    if offers[id].kind == "pass" then
        if entry:GetAttribute("Owned") then return snapshot(state, "You already own this test pass.", false) end
        entry:SetAttribute("Owned", true)
    else
        entry:SetAttribute("Credits", entry:GetAttribute("Credits") + 1)
    end
    entry:SetAttribute("Purchases", entry:GetAttribute("Purchases") + 1)
    state.receipts[token] = id
    state.last[id] = token
    return snapshot(state, if offers[id].kind == "pass" then "Pass unlocked for this Play session." else "One test credit added.", true)
end

local function request(player, action, id, token)
    local state = setup(player)
    if action == "browse" then
        local response = snapshot(state, "", true)
        response.catalog = catalog
        return response
    end
    if type(id) ~= "string" or not offers[id] then return snapshot(state, "Unknown offer.", false) end
    local entry = state.entries[id]
    if action == "begin" then
        if entry:GetAttribute("Owned") then return snapshot(state, "You already own this test pass.", false) end
        local fresh = HttpService:GenerateGUID(false)
        state.pending = {token = fresh, id = id}
        local response = snapshot(state, "", true)
        response.token = fresh
        return response
    elseif action == "cancel" then
        if state.pending and state.pending.id == id and state.pending.token == token then state.pending = nil end
        return snapshot(state, "Canceled. Your inventory is unchanged.", true)
    elseif action == "confirm" then
        return deliver(state, id, token)
    elseif action == "retry" and state.last[id] then
        return deliver(state, id, state.last[id])
    elseif action == "use" then
        if offers[id].kind ~= "developer_product" or entry:GetAttribute("Credits") < 1 then
            return snapshot(state, "You need one test credit to redeem.", false)
        end
        if state.redeeming[id] then return snapshot(state, "Redemption pending.", false) end
        local message = "Test credit redeemed."
        local check = rewards[id]
        if check then
            -- Game-authored preconditions are synchronous and side-effect free.
            state.redeeming[id] = true
            local called, accepted, note = pcall(check, player)
            state.redeeming[id] = nil
            if not called then
                warn("Forge shop redemption check failed for", id, accepted)
                return snapshot(state, "The reward is unavailable. Your credit was kept.", false)
            end
            if accepted ~= true then
                return snapshot(state, if type(note) == "string" then note else "Your credit was kept.", false)
            end
            if type(note) == "string" then message = note end
        end
        entry:SetAttribute("Credits", entry:GetAttribute("Credits") - 1)
        entry:SetAttribute("Uses", entry:GetAttribute("Uses") + 1)
        return snapshot(state, message, true)
    end
    return snapshot(state, "Action unavailable.", false)
end

local bridge = Instance.new("Folder")
bridge.Name = "ForgeOfferShop"
local remote = Instance.new("RemoteFunction")
remote.Name = "Request"
remote.OnServerInvoke = request
remote.Parent = bridge
bridge.Parent = ReplicatedStorage
