local Players = game:GetService("Players")
local ServerStorage = game:GetService("ServerStorage")

local camp = workspace:FindFirstChild("CampDelivery")
if not camp then
	require(ServerStorage.CampScene)()
	camp = workspace:WaitForChild("CampDelivery")
end

local jugTemplate = ServerStorage:WaitForChild("CampJug")
local reach = 8
local fillHint = "Fill your jug at the campsite tap."
local fullHint = "Jug full. Walk to the camp kitchen."
local emptyHint = "Your jug is empty. Fill it at the campsite tap."
local successHint = "Delivered! Head back to the tap for another fill."

local function updateJug(player, full, status)
	player:SetAttribute("JugFull", full)
	player:SetAttribute("CampStatus", status)

	local character = player.Character
	local jug = character and character:FindFirstChild("CarriedCampJug")
	if jug then
		jug.FullHighlight.Enabled = full
		local water = jug:FindFirstChild("Water", true)
		if water and water:IsA("BasePart") then
			water.Transparency = full and 0.25 or 1
		end
	end
end

local function mountJug(player, character)
	updateJug(player, false, fillHint)
	local root = character:WaitForChild("HumanoidRootPart", 10)
	if not root or player.Character ~= character then
		return
	end

	local jug = jugTemplate:Clone()
	jug.Name = "CarriedCampJug"
	local handle = assert(jug.PrimaryPart, "CampJug needs a PrimaryPart")
	jug:PivotTo(root.CFrame * CFrame.new(1.15, -0.45, -0.7))

	for _, descendant in jug:GetDescendants() do
		if descendant:IsA("BasePart") then
			descendant.Anchored = false
			descendant.Massless = true
			descendant.CanCollide = false
			descendant.CanTouch = false
			descendant.CanQuery = false
			if descendant ~= handle then
				local weld = Instance.new("WeldConstraint")
				weld.Part0 = handle
				weld.Part1 = descendant
				weld.Parent = descendant
			end
		elseif descendant:IsA("LuaSourceContainer") or descendant:IsA("ProximityPrompt")
			or descendant:IsA("ClickDetector") then
			descendant:Destroy()
		end
	end

	local highlight = Instance.new("Highlight")
	highlight.Name = "FullHighlight"
	highlight.DepthMode = Enum.HighlightDepthMode.Occluded
	highlight.FillColor = Color3.fromRGB(62, 193, 212)
	highlight.OutlineColor = Color3.fromRGB(133, 229, 236)
	highlight.FillTransparency = 0.84
	highlight.OutlineTransparency = 0.55
	highlight.Enabled = false
	highlight.Parent = jug

	local carryWeld = Instance.new("WeldConstraint")
	carryWeld.Part0 = root
	carryWeld.Part1 = handle
	carryWeld.Parent = handle
	jug.Parent = character
	updateJug(player, player:GetAttribute("JugFull"), player:GetAttribute("CampStatus"))
end

local function setupPlayer(player)
	if player:GetAttribute("Deliveries") ~= nil then
		return
	end
	player:SetAttribute("Deliveries", 0)
	updateJug(player, false, fillHint)
	player.CharacterAdded:Connect(function(character)
		mountJug(player, character)
	end)
	if player.Character then
		task.spawn(mountJug, player, player.Character)
	end
end

local function addPrompt(station, name, objectText, actionText, onUse)
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = name
	prompt.ObjectText = objectText
	prompt.ActionText = actionText
	prompt.KeyboardKeyCode = Enum.KeyCode.E
	prompt.GamepadKeyCode = Enum.KeyCode.ButtonX
	prompt.ClickablePrompt = true
	prompt.RequiresLineOfSight = false
	prompt.HoldDuration = 0
	prompt.MaxActivationDistance = reach
	prompt.Triggered:Connect(function(player)
		local character = player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart")
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if root and humanoid and humanoid.Health > 0 and player:GetAttribute("Deliveries") ~= nil
			and (root.Position - station.Position).Magnitude <= reach + 1 then
			onUse(player)
		end
	end)
	prompt.Parent = station
end

Players.PlayerAdded:Connect(setupPlayer)
for _, player in Players:GetPlayers() do
	setupPlayer(player)
end

addPrompt(camp:WaitForChild("Tap"), "FillPrompt", "Campsite Tap", "Fill jug", function(player)
	updateJug(player, true, fullHint)
end)

addPrompt(camp:WaitForChild("Kitchen"), "DeliverPrompt", "Camp Kitchen", "Deliver jug", function(player)
	if not player:GetAttribute("JugFull") then
		updateJug(player, false, emptyHint)
		return
	end

	updateJug(player, false, successHint)
	player:SetAttribute("Deliveries", player:GetAttribute("Deliveries") + 1)
end)
