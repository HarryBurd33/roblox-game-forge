local Players = game:GetService("Players")
local player = Players.LocalPlayer
local bridge = game:GetService("ReplicatedStorage"):WaitForChild("ForgeCodes")
local open = bridge:WaitForChild("Open")
local redeem = bridge:WaitForChild("Redeem")
local rewardName = bridge:GetAttribute("RewardName")

local gui = Instance.new("ScreenGui")
gui.Name = "ForgeCodesUI"
gui.ResetOnSpawn = false
gui.DisplayOrder = 25
gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
gui.Enabled = false
gui.Parent = player:WaitForChild("PlayerGui")
local paper = Color3.fromRGB(250, 244, 223)
local ink = Color3.fromRGB(33, 60, 57)
local muted = Color3.fromRGB(65, 87, 78)
local amber = Color3.fromRGB(249, 195, 108)

local panel = Instance.new("Frame")
panel.Name = "Panel"
panel.AnchorPoint = Vector2.new(0.5, 0.5)
panel.Position = UDim2.fromScale(0.5, 0.50)
panel.Size = UDim2.fromScale(0.92, 0.84)
panel.BackgroundColor3 = paper
panel.BorderSizePixel = 0
panel.Active = true
panel.Parent = gui
local cap = Instance.new("UISizeConstraint")
cap.MaxSize = Vector2.new(440, 320)
cap.Parent = panel

local function corner(element, radius)
    Instance.new("UICorner", element).CornerRadius = UDim.new(0, radius)
end
corner(panel, 14)
local function textControl(kind, name, text, x, y, w, h, fontSize)
    local control = Instance.new(kind)
    control.Name = name
    control.Position = UDim2.fromScale(x, y)
    control.Size = UDim2.fromScale(w, h)
    control.BackgroundTransparency = 1
    control.BorderSizePixel = 0
    control.Font = Enum.Font.GothamMedium
    control.TextColor3 = ink
    control.Text = text
    control.TextWrapped = true
    control.TextScaled = true
    control.TextXAlignment = if kind == "TextLabel" then Enum.TextXAlignment.Left else Enum.TextXAlignment.Center
    local size = Instance.new("UITextSizeConstraint")
    size.MinTextSize = 9
    size.MaxTextSize = fontSize
    size.Parent = control
    control.Parent = panel
    return control
end
local function fill(control, color)
    control.BackgroundTransparency = 0
    control.BackgroundColor3 = color
    corner(control, 7)
end

local title = textControl("TextLabel", "Heading", "Redeem a code", 0.055, 0.04, 0.69, 0.12, 26)
title.Font = Enum.Font.GothamBold
local close = textControl("TextButton", "Close", "Close", 0.765, 0.04, 0.18, 0.13, 15)
fill(close, Color3.fromRGB(224, 223, 202))
local balance = textControl("TextLabel", "Balance", "", 0.055, 0.19, 0.89, 0.10, 17)
balance.TextColor3 = muted
local hint = textControl("TextLabel", "Hint", "", 0.055, 0.32, 0.89, 0.09, 16)
local input = textControl("TextBox", "CodeInput", "", 0.055, 0.43, 0.89, 0.15, 19)
fill(input, Color3.fromRGB(255, 252, 239))
local border = Instance.new("UIStroke")
border.Color = Color3.fromRGB(147, 157, 135)
border.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
border.Parent = input
input.PlaceholderText = "Enter code"
input.PlaceholderColor3 = muted
input.ClearTextOnFocus = true
input.MultiLine = false
local submit = textControl("TextButton", "Redeem", "Redeem", 0.055, 0.62, 0.89, 0.15, 17)
submit.Font = Enum.Font.GothamBold
fill(submit, ink)
submit.TextColor3 = paper
local status = textControl("TextLabel", "Status", "", 0.055, 0.79, 0.89, 0.16, 16)
local descriptions = {
    invalid = "Code not recognized.",
    expired = "This code has expired.",
    duplicate = "You already claimed this code.",
    too_far = "Move closer to the code station.",
    wait = "Give it a moment, then try again.",
    unavailable = "Could not confirm the result. Try the same code again.",
}

local function updateBalance(value)
    balance.Text = string.format("%s: %d  ·  This session", rewardName, value)
end
player:GetAttributeChangedSignal("ForgeCodeStamps"):Connect(function()
    local stamps = player:GetAttribute("ForgeCodeStamps")
    if gui.Enabled and type(stamps) == "number" then updateBalance(stamps) end
end)
local busy = false
local screenVersion = 0
local function send()
    if busy or not gui.Enabled then return end
    local version = screenVersion
    busy = true
    submit.Text = "Checking…"
    local ok, reply = pcall(function() return redeem:InvokeServer(input.Text) end)
    busy = false
    submit.Text = "Redeem"
    if version ~= screenVersion then return end
    local outcome = if ok and type(reply) == "table" then reply.status else "unavailable"
    gui:SetAttribute("Result", outcome)
    if ok and type(reply) == "table" then updateBalance(reply.balance) end
    if outcome == "redeemed" then
        status.Text = string.format("+%d %s. Reward added.", reply.amount, string.lower(rewardName))
        submit.BackgroundColor3 = amber
        submit.TextColor3 = ink
    else
        status.Text = descriptions[outcome] or descriptions.unavailable
    end
end
local function dismiss()
    screenVersion += 1
    gui.Enabled = false
    input:ReleaseFocus(false)
end
open.OnClientEvent:Connect(function(stamps, example)
    screenVersion += 1
    updateBalance(stamps)
    hint.Text = if example ~= "" then "Try " .. example else "Enter a code from the creator."
    input.Text = ""
    submit.BackgroundColor3 = ink
    submit.TextColor3 = paper
    status.Text = ""
    gui:SetAttribute("Result", "open")
    gui.Enabled = true
end)
submit.Activated:Connect(send)
input.FocusLost:Connect(function(enterPressed) if enterPressed then send() end end)
close.Activated:Connect(dismiss)
player.CharacterRemoving:Connect(dismiss)
