-- Free session currency. Clients request a spin number; only this server chooses the reward.
local Players = game:GetService("Players")
local storage = game:GetService("ReplicatedStorage")
local config = require(script.Parent.WheelConfig)
local rules = require(script.Parent.WheelRules)
local total = rules.validate(config)
assert(typeof(config.Position) == "Vector3", "Position must be a Vector3")
local rng = Random.new()

local station = Instance.new("Model")
station.Name = "ForgeSpinWheelStation"
local function part(name, size, position, color, shape)
    local p = Instance.new("Part")
    p.Name = name
    p.Anchored = true
    p.CanCollide = false
    p.CanTouch = false
    p.Size = size
    p.Position = config.Position + position
    p.Color = color
    p.Material = Enum.Material.SmoothPlastic
    if shape then p.Shape = shape end
    p.Parent = station
    return p
end
local navy = Color3.fromRGB(25, 49, 55)
local gold = Color3.fromRGB(245, 208, 120)
local plate = part("Approach", Vector3.new(5.4, 0.18, 4.3), Vector3.zero, navy)
local prompt = Instance.new("ProximityPrompt")
prompt.Name = "OpenWheel"
prompt.ActionText = "Open free wheel"
prompt.ObjectText = config.Title
prompt.RequiresLineOfSight = false
prompt.MaxActivationDistance = 8
prompt.Parent = plate
part("Post", Vector3.new(0.48, 3.4, 0.5), Vector3.new(0, 1.7, 2.35), gold)
local face = part("Face", Vector3.new(0.48, 4.6, 4.6), Vector3.new(0, 4.3, 2.35), navy, Enum.PartType.Cylinder)
face.Orientation = Vector3.new(0, 90, 0)
local rim = part("BrassRim", Vector3.new(0.25, 4.84, 4.84), Vector3.new(0, 4.3, 2.47), gold, Enum.PartType.Cylinder)
rim.Orientation = face.Orientation
part("Hub", Vector3.new(0.65, 0.65, 0.65), Vector3.new(0, 4.3, 2.03), gold, Enum.PartType.Ball)
for i = 0, 23 do
    local angle = 2 * math.pi * i / 24
    local prize = config.Prizes[rules.choose(config.Prizes, math.floor(i * total / 24) + 1)]
    local lamp = part("Lamp", Vector3.one * 0.29, Vector3.new(1.88 * math.sin(angle),
        4.3 + 1.88 * math.cos(angle), 2.02), prize.Color, Enum.PartType.Ball)
    lamp.Material = Enum.Material.Neon
end
local sign = Instance.new("BillboardGui")
sign.Name = "Sign"
sign.Size = UDim2.fromOffset(150, 29)
sign.StudsOffsetWorldSpace = Vector3.new(0, 2.9, 0)
sign.MaxDistance = 45
sign.Parent = face
local caption = Instance.new("TextLabel")
caption.Size = UDim2.fromScale(1, 1)
caption.BackgroundColor3 = navy
caption.BorderSizePixel = 0
caption.Font = Enum.Font.GothamBold
caption.TextColor3 = gold
caption.TextSize = 16
caption.Text = config.Title
caption.Parent = sign
station.PrimaryPart = plate

local bridge = Instance.new("Folder")
bridge.Name = "ForgeSpinWheel"
local opened = Instance.new("RemoteEvent")
opened.Name = "Opened"
opened.Parent = bridge
local request = Instance.new("RemoteFunction")
request.Name = "Request"
request.Parent = bridge
local sessions = {}
local function setup(player)
    if sessions[player] then return sessions[player] end
    local folder = Instance.new("Folder")
    folder.Name = "ForgeWheelSession"
    folder:SetAttribute("SpinsRemaining", config.FreeSpins)
    folder:SetAttribute("Balance", 0)
    folder:SetAttribute("SpinsUsed", 0)
    folder:SetAttribute("LastPrize", "")
    local session = {folder = folder, readyAt = 0}
    sessions[player] = session
    folder.Parent = player
    return session
end
Players.PlayerAdded:Connect(setup)
Players.PlayerRemoving:Connect(function(player) sessions[player] = nil end)
for _, player in Players:GetPlayers() do setup(player) end

local function near(player)
    local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
    return root and (root.Position - plate.Position).Magnitude <= prompt.MaxActivationDistance + 3
end
local function snapshot(folder, status)
    return {status = status, used = folder:GetAttribute("SpinsUsed"), left = folder:GetAttribute("SpinsRemaining"),
        balance = folder:GetAttribute("Balance"), index = folder:GetAttribute("LastIndex")}
end
prompt.Triggered:Connect(function(player)
    if not near(player) then return end
    local state = snapshot(setup(player).folder, "open")
    opened:FireClient(player, config.Title, config.Currency, config.Prizes, state)
end)
request.OnServerInvoke = function(player, sequence)
    local session = setup(player)
    local folder = session.folder
    if not near(player) then return snapshot(folder, "far") end
    local used = folder:GetAttribute("SpinsUsed")
    if type(sequence) ~= "number" or sequence ~= used + 1 then return snapshot(folder, "stale") end
    local left = folder:GetAttribute("SpinsRemaining")
    if left == 0 then return snapshot(folder, "empty") end
    local now = os.clock()
    if now < session.readyAt then return snapshot(folder, "busy") end

    local index = rules.choose(config.Prizes, rng:NextInteger(1, total))
    local prize = config.Prizes[index]
    -- These writes never yield. A replay cannot consume or grant a second time.
    session.readyAt = now + 1.4
    folder:SetAttribute("SpinsUsed", used + 1)
    folder:SetAttribute("SpinsRemaining", left - 1)
    folder:SetAttribute("Balance", folder:GetAttribute("Balance") + prize.Amount)
    folder:SetAttribute("LastIndex", index)
    folder:SetAttribute("LastPrize", prize.Name)
    return snapshot(folder, "won")
end
bridge.Parent = storage
station.Parent = workspace
