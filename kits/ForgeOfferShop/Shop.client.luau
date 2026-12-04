-- An opt-in test shop. Every button uses the private Studio session checkout.
if not game:GetService("RunService"):IsStudio() then return end
local player = game:GetService("Players").LocalPlayer
local storage = game:GetService("ReplicatedStorage")
local bridge = storage:WaitForChild("ForgeOfferShop", 15)
if not bridge then return end
local remote = bridge:WaitForChild("Request")
local gui = Instance.new("ScreenGui")
gui.Name = "ForgeOfferShopUI"
gui.DisplayOrder = 32
gui.ResetOnSpawn = false
gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
gui.Parent = player:WaitForChild("PlayerGui")

local color = {
    ink = Color3.fromRGB(23, 37, 39), paper = Color3.fromRGB(248, 245, 233),
    row = Color3.fromRGB(228, 234, 218), muted = Color3.fromRGB(68, 88, 82),
    dark = Color3.fromRGB(28, 66, 62), mint = Color3.fromRGB(184, 234, 180),
    light = Color3.fromRGB(255, 255, 248), faded = Color3.fromRGB(201, 210, 196),
}
local function frame(parent, name, background)
    local v = Instance.new("Frame")
    v.Name = name
    v.BorderSizePixel = 0
    v.BackgroundColor3 = background
    v.Parent = parent
    return v
end
local function round(object, radius)
    local corner = Instance.new("UICorner")
    corner.CornerRadius = UDim.new(0, radius)
    corner.Parent = object
end
local function label(parent, name, value, size, bold, tint)
    local v = Instance.new("TextLabel")
    v.Name = name
    v.Text = value
    v.BackgroundTransparency = 1
    v.Font = if bold then Enum.Font.GothamBold else Enum.Font.Gotham
    v.TextSize = size
    v.TextColor3 = tint
    v.TextXAlignment = Enum.TextXAlignment.Left
    v.Parent = parent
    return v
end
local function button(parent, name, caption, bg, fg)
    local v = Instance.new("TextButton")
    v.Name = name
    v.Text = caption
    v.BackgroundColor3 = bg
    v.TextColor3 = fg
    v.BorderSizePixel = 0
    v.Font = Enum.Font.GothamBold
    v.TextSize = 15
    v.TextWrapped = true
    round(v, 9)
    v.Parent = parent
    return v
end
local function scroll(parent, name)
    local v = Instance.new("ScrollingFrame")
    v.Name = name
    v.BackgroundTransparency = 1
    v.BorderSizePixel = 0
    v.AutomaticCanvasSize = Enum.AutomaticSize.Y
    v.CanvasSize = UDim2.new()
    v.ScrollBarThickness = 5
    v.ScrollBarImageColor3 = color.muted
    local layout = Instance.new("UIListLayout")
    layout.SortOrder = Enum.SortOrder.LayoutOrder
    layout.Padding = UDim.new(0, 7)
    layout.Parent = v
    v.Parent = parent
    return v
end
local open = button(gui, "OpenShop", "Shop", color.dark, color.light)
open.AnchorPoint = Vector2.new(1, 0.5)
open.Position = UDim2.new(1, -12, 0.42, 0)
open.Size = UDim2.fromOffset(86, 46)
local shade = frame(gui, "Backdrop", color.ink)
shade.Size = UDim2.fromScale(1, 1)
shade.BackgroundTransparency = 0.36
shade.Active = true
local panel = frame(shade, "Panel", color.paper)
panel.AnchorPoint = Vector2.new(0.5, 0.5)
panel.Position = UDim2.fromScale(0.5, 0.5)
panel.Size = UDim2.fromScale(0.94, 0.92)
round(panel, 14)
local limit = Instance.new("UISizeConstraint")
limit.MaxSize = Vector2.new(536, 560)
limit.Parent = panel

local mark = label(panel, "ShopMode", "STUDIO SHOP   /   TEST MODE", 12, true, color.dark)
mark.Position = UDim2.fromOffset(18, 10)
mark.Size = UDim2.new(1, -118, 0, 22)
local title = label(panel, "Heading", "Offers", 25, true, color.ink)
title.Position = UDim2.fromOffset(18, 34)
title.Size = UDim2.new(1, -116, 0, 36)
title.TextTruncate = Enum.TextTruncate.AtEnd
local close = button(panel, "Close", "Close", color.row, color.ink)
close.AnchorPoint = Vector2.new(1, 0)
close.Position = UDim2.new(1, -15, 0, 15)
close.Size = UDim2.fromOffset(66, 44)

local list = scroll(panel, "OffersList")
list.Position = UDim2.fromOffset(16, 78)
list.Size = UDim2.new(1, -32, 1, -135)
local details = scroll(panel, "DetailCopy")
details.Position = list.Position
details.Size = UDim2.new(1, -32, 1, -233)
local function paragraph(name, size, bold)
    local v = label(details, name, "", size, bold, if bold then color.ink else color.muted)
    v.Size = UDim2.new(1, -9, 0, 0)
    v.AutomaticSize = Enum.AutomaticSize.Y
    v.TextWrapped = true
    v.TextYAlignment = Enum.TextYAlignment.Top
    return v
end
local price = paragraph("Price", 16, true)
local benefit = paragraph("Benefit", 16, false)
local free = paragraph("FreeAccess", 14, false)
local preview = paragraph("Fulfillment", 14, true)
local balance = paragraph("Balance", 14, true)
for i, v in ipairs({price, benefit, free, preview, balance}) do v.LayoutOrder = i end

local controls = frame(panel, "Actions", color.paper)
controls.Position = UDim2.new(0, 16, 1, -153)
controls.Size = UDim2.new(1, -32, 0, 94)
local function action(name, caption, primary, right, lower)
    local v = button(controls, name, caption, if primary then color.dark else color.row,
        if primary then color.light else color.ink)
    v.Size = UDim2.new(0.5, -3, 0, 44)
    v.Position = UDim2.new(if right then 0.5 else 0, if right then 3 else 0, 0, if lower then 50 else 0)
    return v
end
local buy = action("Buy", "Try purchase", true, false, false)
local redeem = action("Redeem", "Redeem credit", true, true, false)
local retry = action("RetryReceipt", "Retry receipt", false, true, true)
local back = action("Back", "All offers", false, false, true)
local confirm = action("Confirm", "Confirm test", true, false, false)
local cancel = action("Cancel", "Cancel", false, true, false)

local status = label(panel, "Status", "", 14, true, color.muted)
status.Position = UDim2.new(0, 18, 1, -52)
status.Size = UDim2.new(1, -36, 0, 48)
status.TextWrapped = true
local function announce(msg)
    gui:SetAttribute("Message", msg)
    status.Text = if msg == "" then "Sample prices • No Robux spent • Resets after Play" else msg
end

local catalog, items, buttons = {}, {}, {}
local view, selected, token = "closed", nil, nil
local busy = false
local function call(operation, id, ticket)
    if busy then return nil end
    busy = true
    local ok, result = pcall(function() return remote:InvokeServer(operation, id, ticket) end)
    busy = false
    if not ok or type(result) ~= "table" then
        announce("Shop unavailable. Try again.")
        return nil
    end
    items = result.items
    return result
end
local function setEnabled(v, enabled)
    v.Interactable = enabled
    v.Selectable = enabled
    v.BackgroundColor3 = if enabled then color.dark else color.faded
    v.TextColor3 = if enabled then color.light else color.muted
end
local function show(nextView, msg)
    view = nextView
    gui:SetAttribute("View", view)
    gui:SetAttribute("OfferId", if selected then selected.id else "")
    gui:SetAttribute("TokenPending", token ~= nil)
    shade.Visible = view ~= "closed"
    open.Visible = view == "closed"
    list.Visible = view == "browse"
    local detail, checking = view == "detail", view == "confirm"
    details.Visible = detail or checking
    controls.Visible = details.Visible
    close.Visible = not checking
    buy.Visible = detail
    redeem.Visible = detail and selected ~= nil and selected.kind == "developer_product"
    back.Visible = detail
    retry.Visible = detail and selected ~= nil and items[selected.id].purchases > 0
    confirm.Visible = checking
    cancel.Visible = checking
    if view == "browse" then
        title.Text = "Offers"
        for _, offer in ipairs(catalog) do
            local item = items[offer.id]
            local row = buttons[offer.id]
            row.Price.Text = if item.owned then "Owned" else tostring(offer.sample_price_robux) .. " R$"
        end
    elseif detail or checking then
        local item = items[selected.id]
        local isPass = selected.kind == "pass"
        title.Text = if checking then "Confirm test purchase" else selected.name
        price.Text = string.format("%s  •  %d R$ sample", if isPass then "One-time pass" else "Repeatable product", selected.sample_price_robux)
        benefit.Text = if checking then selected.name .. "\n" .. selected.benefit else selected.benefit
        free.Text = if checking then "Confirming spends zero Robux." else selected.free_player_access
        preview.Text = if checking then "" elseif item.authored then "In-game reward enabled for this test."
            else "Inventory preview only. This game has no reward connected to this offer yet."
        balance.Text = if isPass then (if item.owned then "Pass owned this session" else "Pass available")
            else string.format("Credits: %d   •   Redeemed: %d", item.credits, item.uses)
        buy.Text = if item.owned then "Owned" elseif item.purchases > 0 then "Buy again (test)" else "Try purchase"
        setEnabled(buy, not item.owned)
        setEnabled(redeem, item.credits > 0)
    end
    announce(msg or "")
end
local function makeRow(offer, order)
    local row = button(list, "Offer_" .. offer.id, "", color.row, color.ink)
    row:SetAttribute("OfferId", offer.id)
    row.LayoutOrder = order
    row.Size = UDim2.new(1, -9, 0, 62)
    local name = label(row, "OfferName", offer.name, 16, true, color.ink)
    name.Position = UDim2.fromOffset(13, 6)
    name.Size = UDim2.new(1, -105, 0, 28)
    name.TextTruncate = Enum.TextTruncate.AtEnd
    local kind = label(row, "OfferKind", if offer.kind == "pass" then "One-time pass" else "Repeatable product", 13, false, color.muted)
    kind.Position = UDim2.fromOffset(13, 34)
    kind.Size = UDim2.new(1, -107, 0, 20)
    local cost = label(row, "Price", "", 15, true, color.dark)
    cost.AnchorPoint = Vector2.new(1, 0.5)
    cost.Position = UDim2.new(1, -14, 0.5, 0)
    cost.Size = UDim2.fromOffset(75, 34)
    cost.TextXAlignment = Enum.TextXAlignment.Right
    row.Activated:Connect(function()
        if busy or view ~= "browse" then return end
        selected, token = offer, nil
        details.CanvasPosition = Vector2.zero
        show("detail")
    end)
    return row
end

local function openStore(passId)
    if view ~= "closed" then return end
    local result = call("browse")
    if not result then return end
    catalog = result.catalog
    selected, token = nil, nil
    for i, offer in ipairs(catalog) do
        if not buttons[offer.id] then buttons[offer.id] = makeRow(offer, i) end
        if offer.id == passId and offer.kind == "pass" then selected = offer end
    end
    if selected then details.CanvasPosition = Vector2.zero end
    show(if selected then "detail" else "browse")
end
open.Activated:Connect(function() openStore(nil) end)
local inspectPass = Instance.new("BindableEvent")
inspectPass.Name = "InspectPass"
inspectPass.Event:Connect(function(id)
    if type(id) == "string" then openStore(id) end
end)
inspectPass.Parent = gui
close.Activated:Connect(function()
    if busy or view == "confirm" then return end
    selected, token = nil, nil
    show("closed")
end)
back.Activated:Connect(function()
    if busy or view ~= "detail" then return end
    selected, token = nil, nil
    show("browse")
end)
buy.Activated:Connect(function()
    if view ~= "detail" then return end
    local result = call("begin", selected.id)
    if not result then return end
    if not result.ok then show("detail", result.message) return end
    token = result.token
    show("confirm")
end)
local function finish(operation)
    if view ~= "confirm" then return end
    local result = call(operation, selected.id, token)
    if not result then return end
    token = nil
    show("detail", result.message)
end
confirm.Activated:Connect(function() finish("confirm") end)
cancel.Activated:Connect(function() finish("cancel") end)
local function apply(operation)
    if view ~= "detail" then return end
    local result = call(operation, selected.id)
    if result then show("detail", result.message) end
end
redeem.Activated:Connect(function() apply("use") end)
retry.Activated:Connect(function() apply("retry") end)
show("closed")
