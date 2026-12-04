local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local config = require(script.Parent.Codebook)

local function normalize(value)
    if type(value) ~= "string" or #value > 96 then return nil end
    local code = string.upper(string.match(value, "^%s*(.-)%s*$"))
    if #code > 32 or not string.match(code, "^[A-Z0-9%-]+$") then return nil end
    return code
end

for code, entry in pairs(config.Codes) do
    assert(normalize(code) == code, "Codebook keys must be canonical uppercase codes")
    assert(type(entry) == "table" and type(entry.Amount) == "number" and entry.Amount > 0
        and entry.Amount <= 1000000 and entry.Amount % 1 == 0, "Check the stamp count for " .. code)
    assert(entry.ExpiresAt == nil or (type(entry.ExpiresAt) == "number" and entry.ExpiresAt % 1 == 0),
        "Check the expiry for " .. code)
end

local station = Instance.new("Model")
station.Name = "ForgeCodesStation"
local function part(name, size, offset, color, material)
    local block = Instance.new("Part")
    block.Name = name
    block.Anchored = true
    block.CanCollide = false
    block.Size = size
    block.Position = config.Position + offset
    block.Color = color
    block.Material = material
    block.Parent = station
    return block
end
local wood = Color3.fromRGB(86, 65, 52)
local enamel = Color3.fromRGB(45, 114, 114)
local brass = Color3.fromRGB(248, 189, 97)
local base = part("Base", Vector3.new(4.5, 0.45, 3.4), Vector3.zero, wood, Enum.Material.Wood)
local post = part("Post", Vector3.new(0.65, 3.2, 0.65), Vector3.new(0, 1.7, 0), wood, Enum.Material.Wood)
part("Letterbox", Vector3.new(3.3, 1.55, 1.45), Vector3.new(0, 3.5, 0), enamel, Enum.Material.SmoothPlastic)
part("Lid", Vector3.new(3.55, 0.24, 1.66), Vector3.new(0, 4.28, 0), brass, Enum.Material.Metal)
part("MailSlot", Vector3.new(2.35, 0.15, 0.08), Vector3.new(0, 3.72, -0.74), wood, Enum.Material.SmoothPlastic)
station.PrimaryPart = base

local sign = Instance.new("BillboardGui")
sign.Name = "Sign"
sign.Adornee = post
sign.StudsOffsetWorldSpace = Vector3.new(0, 3.5, 0)
sign.Size = UDim2.fromOffset(140, 30)
sign.MaxDistance = 55
sign.Parent = post
local caption = Instance.new("TextLabel")
caption.Size = UDim2.fromScale(1, 1)
caption.BackgroundColor3 = Color3.fromRGB(31, 59, 57)
caption.BackgroundTransparency = 0.1
caption.BorderSizePixel = 0
caption.Font = Enum.Font.GothamBold
caption.TextColor3 = Color3.fromRGB(255, 231, 183)
caption.TextSize = 16
caption.Text = "Code station"
caption.Parent = sign
Instance.new("UICorner", caption).CornerRadius = UDim.new(0, 7)

local prompt = Instance.new("ProximityPrompt")
prompt.Name = "RedeemPrompt"
prompt.ActionText = "Enter code"
prompt.ObjectText = "Code station"
prompt.RequiresLineOfSight = false
prompt.MaxActivationDistance = 8
prompt.Parent = post

local bridge = Instance.new("Folder")
bridge.Name = "ForgeCodes"
bridge:SetAttribute("RewardName", config.RewardName)
local opened = Instance.new("RemoteEvent")
opened.Name = "Open"
opened.Parent = bridge
local redeem = Instance.new("RemoteFunction")
redeem.Name = "Redeem"
redeem.Parent = bridge

local sessions = {}
local function session(player)
    if not sessions[player] then
        sessions[player] = {claimed = {}, stamps = 0, count = 0, lastAttempt = -math.huge}
        player:SetAttribute("ForgeCodeStamps", 0)
        player:SetAttribute("ForgeCodesClaimed", 0)
    end
    return sessions[player]
end
local function nearby(player)
    local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
    return root ~= nil and (root.Position - post.Position).Magnitude <= prompt.MaxActivationDistance + 2
end
local function expired(entry)
    return entry.ExpiresAt ~= nil and os.time() >= entry.ExpiresAt
end
local function result(status, state)
    return {status = status, balance = state.stamps, claimed = state.count}
end

-- The stamp balance and claim marker change together inside one non-yielding server callback.
redeem.OnServerInvoke = function(player, text)
    local state = session(player)
    if not nearby(player) then return result("too_far", state) end
    local now = os.clock()
    if now - state.lastAttempt < 0.3 then return result("wait", state) end
    state.lastAttempt = now
    local code = normalize(text)
    local entry = code and config.Codes[code]
    if not entry then return result("invalid", state) end
    if state.claimed[code] then return result("duplicate", state) end
    if expired(entry) then return result("expired", state) end

    state.claimed[code] = true
    state.stamps += entry.Amount
    state.count += 1
    player:SetAttribute("ForgeCodeStamps", state.stamps)
    player:SetAttribute("ForgeCodesClaimed", state.count)
    local receipt = result("redeemed", state)
    receipt.amount = entry.Amount
    return receipt
end

prompt.Triggered:Connect(function(player)
    if not nearby(player) then return end
    local state = session(player)
    local example = config.PublicExample
    local entry = example and config.Codes[example]
    opened:FireClient(player, state.stamps, if entry and not expired(entry) then example else "")
end)
Players.PlayerAdded:Connect(session)
Players.PlayerRemoving:Connect(function(player) sessions[player] = nil end)
for _, player in Players:GetPlayers() do session(player) end
bridge.Parent = ReplicatedStorage
station.Parent = workspace
