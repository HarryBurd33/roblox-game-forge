if game:GetService("RunService"):IsStudio() then return end
local tags = game:GetService("CollectionService")
local player = game:GetService("Players").LocalPlayer
local storage = game:GetService("ReplicatedStorage")
local market = game:GetService("MarketplaceService")
local active = {}
local pendingId

local function draw(item)
    local status = item.row.Value
    local note, action
    if status == "owned" then note, action = "Owned", "Check ownership"
    elseif status == "trial" then note, action = "Trial active", "Check access"
    elseif status ~= "inactive" then note, action = "Checking access", "Retry"
    elseif item.price then note, action = tostring(item.price) .. " Robux", "View purchase"
    else note, action = item.notice, "Check availability" end
    item.caption.Text = item.name .. "\n" .. note
    item.prompt.ObjectText = item.name
    item.prompt.ActionText = action
end

local function price(item)
    local ok, info = pcall(function() return market:GetProductInfoAsync(item.id, Enum.InfoType.GamePass) end)
    item.price = nil
    item.notice = "Price unavailable"
    if ok and type(info) == "table" then
        if type(info.Name) == "string" then item.name = info.Name end
        if info.IsForSale == false then item.notice = "Off sale"
        elseif info.IsForSale == true and type(info.PriceInRobux) == "number" and info.PriceInRobux > 0 then
            item.price = info.PriceInRobux
        end
    end
end

local function detach(pad)
    local item = active[pad]
    if not item then return end
    active[pad] = nil
    for _, connection in ipairs(item.connections) do connection:Disconnect() end
end
local function attach(pad)
    if active[pad] or not pad:IsA("BasePart") then return end
    local id = pad:GetAttribute("PassId")
    if type(id) ~= "number" then return end
    local item = {id=id, name="Game pass", notice="Inspect for price", connections={}}
    active[pad] = item
    local state = player:WaitForChild("ForgeLivePasses", 15)
    local sign = pad:WaitForChild("Sign", 15)
    item.row = state and state:WaitForChild(tostring(id), 15)
    item.caption = sign and sign:WaitForChild("Caption", 15)
    item.prompt = pad:WaitForChild("Inspect", 15)
    local check = storage:WaitForChild("ForgeLivePassCheck", 15)
    if active[pad] ~= item or not check or not item.row or not item.caption or not item.prompt then return end
    table.insert(item.connections, item.row.Changed:Connect(function() draw(item) end))
    draw(item)
    table.insert(item.connections, item.prompt.Triggered:Connect(function()
        if item.busy or pendingId then return end
        item.busy = true
        local displayed = item.price
        local ok, status = pcall(function() return check:InvokeServer(id) end)
        if active[pad] ~= item then return end
        if not ok or status == "unavailable" then
            item.caption.Text = item.name .. "\nAccess unavailable · retry"
            item.prompt.ActionText = "Retry"
        elseif status == "inactive" then
            price(item)
            if active[pad] ~= item then return end
            draw(item)
            -- A new or changed quote requires another deliberate activation.
            if item.price and displayed == item.price and not pendingId then
                pendingId = id
                local prompted = pcall(function() market:PromptGamePassPurchase(player, id) end)
                if not prompted then
                    pendingId = nil
                    item.caption.Text = item.name .. "\nPurchase prompt unavailable · retry"
                end
            end
        else
            draw(item)
        end
        item.busy = false
    end))
end

market.PromptGamePassPurchaseFinished:Connect(function(buyer, id)
    if buyer == player and pendingId == id then pendingId = nil end
end)
tags:GetInstanceAddedSignal("ForgeLivePassPad"):Connect(attach)
tags:GetInstanceRemovedSignal("ForgeLivePassPad"):Connect(detach)
for _, pad in tags:GetTagged("ForgeLivePassPad") do task.spawn(attach, pad) end
