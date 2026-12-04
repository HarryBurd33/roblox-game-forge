local Players = game:GetService("Players")
local Shop = require(script.Parent.Shop)
local wallets = {}
local nextEarning = {}

local function walletFor(player)
	if not wallets[player] then
		wallets[player] = Shop.newWallet()
		player:SetAttribute("ForgeCoins", wallets[player].coins)
	end
	return wallets[player]
end

local stations = Instance.new("Folder")
stations.Name = "ForgeShopStations"
stations.Parent = workspace

local function station(name, x, color, action, onUse)
	local part = Instance.new("Part")
	part.Name = name
	part.Anchored = true
	part.Size = Vector3.new(3, 2, 3)
	part.Position = Vector3.new(x, 1.5, 8)
	part.Color = color
	part.Parent = stations
	local prompt = Instance.new("ProximityPrompt")
	prompt.ObjectText = name
	prompt.ActionText = action
	prompt.RequiresLineOfSight = false
	prompt.MaxActivationDistance = 7
	prompt.Parent = part
	prompt.Triggered:Connect(function(player)
		local avatar = player.Character
		local root = avatar and avatar:FindFirstChild("HumanoidRootPart")
		local humanoid = avatar and avatar:FindFirstChildOfClass("Humanoid")
		if not root or not humanoid or humanoid.Health <= 0 then return end
		if (root.Position - part.Position).Magnitude > prompt.MaxActivationDistance + 1 then return end
		local wallet = walletFor(player)
		local message = onUse(player, wallet)
		player:SetAttribute("ForgeCoins", wallet.coins)
		player:SetAttribute("ForgeShopFeedback", message)
	end)
end

station("Deliver supplies", -8, Color3.fromRGB(89, 165, 97), "Earn 4 coins", function(player, wallet)
	local now = time()
	if now < (nextEarning[player] or 0) then return "Supplies are being restocked" end
	nextEarning[player] = now + 2
	wallet.coins += 4
	return "Earned 4 coins"
end)

for index, item in ipairs({"Lantern", "Compass"}) do
	station(item, (index - 1) * 8, Color3.fromRGB(184, 126, 69), "Buy for " .. Shop.prices[item], function(player, wallet)
		local bought, message = Shop.purchase(wallet, item)
		if bought then player:SetAttribute("ForgeOwns" .. item, true) end
		return message
	end)
end

local function showBalance(player)
	walletFor(player)
	local playerGui = player:WaitForChild("PlayerGui", 10)
	if not playerGui or playerGui:FindFirstChild("ForgeShopHUD") then return end
	local gui = Instance.new("ScreenGui")
	gui.Name = "ForgeShopHUD"
	gui.ResetOnSpawn = false
	local text = Instance.new("TextLabel")
	text.Size = UDim2.new(0.62, 0, 0, 38)
	text.AnchorPoint = Vector2.new(0.5, 1)
	text.Position = UDim2.fromScale(0.5, 0.9)
	text.BackgroundColor3 = Color3.fromRGB(36, 46, 42)
	text.TextColor3 = Color3.fromRGB(255, 244, 215)
	text.TextSize = 16
	text.TextWrapped = true
	text.Parent = gui
	gui.Parent = playerGui
	local function refresh()
		text.Text = tostring(player:GetAttribute("ForgeCoins")) .. " coins   " .. (player:GetAttribute("ForgeShopFeedback") or "")
	end
	player:GetAttributeChangedSignal("ForgeCoins"):Connect(refresh)
	player:GetAttributeChangedSignal("ForgeShopFeedback"):Connect(refresh)
	refresh()
end
Players.PlayerAdded:Connect(showBalance)
for _, player in Players:GetPlayers() do task.spawn(showBalance, player) end
Players.PlayerRemoving:Connect(function(player)
	wallets[player] = nil
	nextEarning[player] = nil
end)
