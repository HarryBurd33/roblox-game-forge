-- These world previews use the same session checkout as the Studio offer shop.
if not game:GetService("RunService"):IsStudio() then return end

local config = require(script.Parent.PadsConfig)
local shop = game:GetService("ServerScriptService"):FindFirstChild("ForgeOfferShop")
local module = shop and shop:FindFirstChild("OfferCatalog")
local catalog = if module then require(module) else {}
local byId = {}
local automatic = {}
for _, offer in ipairs(catalog) do
    if offer.kind == "pass" then
        byId[offer.id] = offer
        if #automatic < 3 then table.insert(automatic, {OfferId = offer.id}) end
    end
end
if #automatic == 0 then table.insert(automatic, {}) end

local folder = Instance.new("Folder")
folder.Name = "ForgePassPads"

local function disk(parent, name, position, diameter, height, color, material)
    local part = Instance.new("Part")
    part.Name = name
    part.Anchored = true
    part.Shape = Enum.PartType.Cylinder
    part.Size = Vector3.new(height, diameter, diameter)
    part.CFrame = CFrame.new(position) * CFrame.Angles(0, 0, math.pi / 2)
    part.Material = material
    part.Color = color
    part.CanTouch = false
    part.Parent = parent
    return part
end

local function textLine(sign, name, top, height, size, color, caption)
    local line = Instance.new("TextLabel")
    line.Name = name
    line.Position = UDim2.fromOffset(8, top)
    line.Size = UDim2.new(1, -16, 0, height)
    line.BackgroundTransparency = 1
    line.Font = Enum.Font.GothamBold
    line.TextSize = size
    line.TextColor3 = color
    line.TextStrokeTransparency = 0.35
    line.TextTruncate = Enum.TextTruncate.AtEnd
    line.Text = caption
    line.Parent = sign
end

for i, spec in ipairs(if #config.Pads > 0 then config.Pads else automatic) do
    local offer = byId[spec.OfferId]
    local position = spec.Position or config.Origin + config.Spacing * (i - 1)
    local model = Instance.new("Model")
    model.Name = string.format("Pad%02d", i)
    model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
    local tint = if offer then Color3.fromRGB(153, 236, 199) else Color3.fromRGB(134, 146, 153)
    disk(model, "Base", position - Vector3.new(0, 0.30, 0), 6.4, 0.60,
        Color3.fromRGB(34, 53, 58), Enum.Material.Slate)
    disk(model, "LightRing", position + Vector3.new(0, 0.04, 0), 6.05, 0.10, tint, Enum.Material.Neon)
    local top = disk(model, "Landing", position + Vector3.new(0, 0.11, 0), 5.5, 0.12,
        Color3.fromRGB(62, 99, 93), Enum.Material.SmoothPlastic)
    model.PrimaryPart = top
    top:SetAttribute("OfferId", if offer then offer.id else "")
    top:SetAttribute("CatalogState", if offer then "available" else "unconfigured")
    top:SetAttribute("SamplePrice", if offer then offer.sample_price_robux else nil)

    local sign = Instance.new("BillboardGui")
    sign.Name = "Sign"
    sign.Size = UDim2.fromOffset(190, 53)
    sign.StudsOffsetWorldSpace = Vector3.new(0, 4.6, 0)
    sign.MaxDistance = 42
    sign.AlwaysOnTop = true
    textLine(sign, "Title", 0, 27, 17, Color3.new(1, 1, 1), if offer then offer.name else "Pass pad")
    textLine(sign, "Status", 27, 23, 14, tint, if offer then "Connecting to test shop" else "No pass configured")
    sign.Parent = top

    local prompt = Instance.new("ProximityPrompt")
    prompt.Name = "Inspect"
    prompt.ActionText = "View test pass"
    prompt.ObjectText = if offer then offer.name else ""
    prompt.HoldDuration = 0
    prompt.MaxActivationDistance = 8
    prompt.RequiresLineOfSight = false
    -- The client enables inspection once its shop and server ledger have arrived.
    prompt.Enabled = false
    prompt.Parent = top
    top:AddTag("ForgeOfferPassPad")
    model.Parent = folder
end
folder.Parent = workspace
