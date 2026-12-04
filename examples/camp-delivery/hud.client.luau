local Players = game:GetService("Players")

local player = Players.LocalPlayer
local gui = Instance.new("ScreenGui")
gui.Name = "CampHUD"
gui.ResetOnSpawn = false
gui.ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets

local panel = Instance.new("Frame")
panel.Name = "Panel"
panel.AnchorPoint = Vector2.new(1, 0)
panel.Position = UDim2.new(1, -14, 0, 12)
panel.Size = UDim2.new(1, -28, 0, 104)
panel.BackgroundColor3 = Color3.fromRGB(25, 42, 37)
panel.BackgroundTransparency = 0.06
panel.BorderSizePixel = 0
panel.Parent = gui

local panelCap = Instance.new("UISizeConstraint")
panelCap.MaxSize = Vector2.new(340, 104)
panelCap.Parent = panel

local panelCorner = Instance.new("UICorner")
panelCorner.CornerRadius = UDim.new(0, 12)
panelCorner.Parent = panel

local panelStroke = Instance.new("UIStroke")
panelStroke.Color = Color3.fromRGB(173, 205, 182)
panelStroke.Transparency = 0.72
panelStroke.Parent = panel

local function addLabel(name, position, size, face, textSize)
	local label = Instance.new("TextLabel")
	label.Name = name
	label.Position = position
	label.Size = size
	label.BackgroundTransparency = 1
	label.Font = face
	label.TextSize = textSize
	label.TextColor3 = Color3.fromRGB(245, 246, 232)
	label.TextXAlignment = Enum.TextXAlignment.Left
	label.Parent = panel
	return label
end

local score = addLabel("Score", UDim2.fromOffset(15, 12), UDim2.new(1, -132, 0, 28), Enum.Font.GothamBold, 17)
score.TextColor3 = Color3.fromRGB(248, 216, 150)
score.TextTruncate = Enum.TextTruncate.AtEnd

local jugState = addLabel("JugState", UDim2.new(1, -109, 0, 13), UDim2.fromOffset(94, 26), Enum.Font.GothamBold, 13)
jugState.BackgroundTransparency = 0
jugState.BorderSizePixel = 0
jugState.TextXAlignment = Enum.TextXAlignment.Center

local chipCorner = Instance.new("UICorner")
chipCorner.CornerRadius = UDim.new(1, 0)
chipCorner.Parent = jugState

local status = addLabel("Status", UDim2.fromOffset(15, 44), UDim2.new(1, -30, 0, 47), Enum.Font.GothamMedium, 16)
status.TextWrapped = true
status.TextYAlignment = Enum.TextYAlignment.Center

local function refresh()
	local full = player:GetAttribute("JugFull") == true
	score.Text = "DELIVERIES  " .. tostring(player:GetAttribute("Deliveries") or 0)
	jugState.Text = full and "JUG FULL" or "JUG EMPTY"
	jugState.BackgroundColor3 = full and Color3.fromRGB(40, 99, 94) or Color3.fromRGB(63, 80, 68)
	jugState.TextColor3 = full and Color3.fromRGB(195, 244, 229) or Color3.fromRGB(231, 230, 198)
	status.Text = player:GetAttribute("CampStatus") or "Fill your jug at the campsite tap."
end

for _, attribute in { "Deliveries", "JugFull", "CampStatus" } do
	player:GetAttributeChangedSignal(attribute):Connect(refresh)
end
refresh()
gui.Parent = player:WaitForChild("PlayerGui")
