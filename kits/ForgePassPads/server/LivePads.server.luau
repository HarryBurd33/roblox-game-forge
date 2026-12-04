if game:GetService("RunService"):IsStudio() then return end
local config = require(script.Parent.LiveConfig)
if #config.Pads == 0 or config.UniverseId <= 0 or config.UniverseId ~= game.GameId then return end

local Players = game:GetService("Players")
local market = game:GetService("MarketplaceService")
local storage = game:GetService("ReplicatedStorage")
local pads = {}
local folder = Instance.new("Folder")
folder.Name = "ForgePassPadsLive"
for _, spec in ipairs(config.Pads) do
    local id = spec.PassId
    assert(type(id) == "number" and id > 0 and id < 2^53 and id == math.floor(id) and not pads[id],
        "Live pass pads require distinct positive pass asset IDs")
    assert(typeof(spec.Position) == "Vector3", "Each live pass needs a pad Position")
    local pad = Instance.new("Part")
    pad.Name = "Pass_" .. tostring(id)
    pad.Shape = Enum.PartType.Cylinder
    pad.Size = Vector3.new(0.45, 6, 6)
    pad.CFrame = CFrame.new(spec.Position) * CFrame.Angles(0, 0, math.pi/2)
    pad.Anchored = true
    pad.CanTouch = false
    pad.Color = Color3.fromRGB(64, 129, 116)
    pad.Material = Enum.Material.SmoothPlastic
    pad:SetAttribute("PassId", id)
    local prompt = Instance.new("ProximityPrompt")
    prompt.Name = "Inspect"
    prompt.ObjectText = "Game pass"
    prompt.ActionText = "Inspect pass"
    prompt.MaxActivationDistance = 8
    prompt.RequiresLineOfSight = false
    prompt.Parent = pad
    local sign = Instance.new("BillboardGui")
    sign.Name = "Sign"
    sign.Size = UDim2.fromOffset(210, 49)
    sign.StudsOffsetWorldSpace = Vector3.new(0, 3, 0)
    sign.MaxDistance = 42
    sign.Parent = pad
    local caption = Instance.new("TextLabel")
    caption.Name = "Caption"
    caption.Size = UDim2.fromScale(1, 1)
    caption.BackgroundColor3 = Color3.fromRGB(26, 49, 49)
    caption.BorderSizePixel = 0
    caption.TextColor3 = Color3.fromRGB(232, 248, 225)
    caption.TextSize = 15
    caption.Font = Enum.Font.GothamBold
    caption.TextWrapped = true
    caption.Text = "Game pass"
    caption.Parent = sign
    pad:AddTag("ForgeLivePassPad")
    pad.Parent = folder
    pads[id] = pad
end

local sessions = {}
local function setup(player)
    if sessions[player] then return sessions[player] end
    local state = Instance.new("Folder")
    state.Name = "ForgeLivePasses"
    local session = {rows = {}, versions = {}, lastCheck = -math.huge}
    for id in pairs(pads) do
        local row = Instance.new("StringValue")
        row.Name = tostring(id)
        row.Value = "checking"
        row.Parent = state
        session.rows[id] = row
        session.versions[id] = 0
    end
    sessions[player] = session
    state.Parent = player
    return session
end

-- A caller applying a privilege must verify it at the point of use. Active
-- trials can expire without a platform event. Permanent grants require "owned".
local function verify(player, id)
    if typeof(player) ~= "Instance" or not player:IsA("Player") or player.Parent ~= Players or not pads[id] then
        return "unavailable"
    end
    local session = setup(player)
    local version = session.versions[id] + 1
    session.versions[id] = version
    local ok, ownership = pcall(function() return market:GetPassOwnershipAsync(player, id) end)
    if session ~= sessions[player] or session.versions[id] ~= version then return "unavailable" end
    local status = "unavailable"
    if ok and type(ownership) == "table" and type(ownership.Owned) == "boolean" and type(ownership.Active) == "boolean" then
        if ownership.Owned then status = "owned"
        elseif ownership.Active then status = "trial"
        else status = "inactive" end
    end
    session.rows[id].Value = status
    return status
end

local function onJoin(player)
    if sessions[player] then return end
    setup(player)
    task.spawn(function()
        for id in pairs(pads) do
            if player.Parent ~= Players then return end
            verify(player, id)
        end
    end)
end
Players.PlayerAdded:Connect(onJoin)
Players.PlayerRemoving:Connect(function(player) sessions[player] = nil end)
for _, player in Players:GetPlayers() do onJoin(player) end

market.PromptGamePassPurchaseFinished:Connect(function(player, id)
    if pads[id] and player.Parent == Players then verify(player, id) end
end)
local authorize = Instance.new("BindableFunction")
authorize.Name = "VerifyEntitlement"
authorize.OnInvoke = verify
authorize.Parent = script.Parent

local check = Instance.new("RemoteFunction")
check.Name = "ForgeLivePassCheck"
check.OnServerInvoke = function(player, id)
    local pad = pads[id]
    local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
    if not pad or not root or (root.Position - pad.Position).Magnitude > pad.Inspect.MaxActivationDistance + 3 then
        return "unavailable"
    end
    local session = setup(player)
    local now = os.clock()
    if now - session.lastCheck < 1 then return "unavailable" end
    session.lastCheck = now
    return verify(player, id)
end
check.Parent = storage
folder.Parent = workspace
