-- Ownership and checkout come from the shop. Each player sees their own pad labels.
if not game:GetService("RunService"):IsStudio() then return end
local tags = game:GetService("CollectionService")
local player = game:GetService("Players").LocalPlayer
local playerGui = player:WaitForChild("PlayerGui")
local active = {}

local function detach(pad)
    local links = active[pad]
    if not links then return end
    active[pad] = nil
    for _, connection in ipairs(links) do connection:Disconnect() end
end

local function attach(pad)
    local id = pad:GetAttribute("OfferId")
    if active[pad] or not pad:IsA("BasePart") or type(id) ~= "string" or id == "" then return end
    local links = {}
    active[pad] = links
    local prompt = pad:WaitForChild("Inspect", 15)
    local sign = pad:WaitForChild("Sign", 15)
    local status = sign and sign:WaitForChild("Status", 15)
    if active[pad] ~= links or not prompt or not status then return end
    local shop = playerGui:WaitForChild("ForgeOfferShopUI", 15)
    local inspect = shop and shop:WaitForChild("InspectPass", 15)
    local session = player:WaitForChild("ForgeShopSession", 15)
    local entry = session and session:WaitForChild(id, 15)
    if active[pad] ~= links then return end
    if not inspect or not entry then
        status.Text = "Test shop unavailable"
        return
    end

    local function refresh()
        local owned = entry:GetAttribute("Owned") == true
        status.Text = if owned then "Owned this session" else tostring(pad:GetAttribute("SamplePrice")) .. " R$ sample"
        prompt.ActionText = if owned then "View owned pass" else "View test pass"
        prompt.Enabled = shop:GetAttribute("View") == "closed"
    end
    table.insert(links, entry:GetAttributeChangedSignal("Owned"):Connect(refresh))
    table.insert(links, shop:GetAttributeChangedSignal("View"):Connect(refresh))
    table.insert(links, prompt.Triggered:Connect(function(who)
        if who == player then inspect:Fire(id) end
    end))
    refresh()
end

tags:GetInstanceAddedSignal("ForgeOfferPassPad"):Connect(attach)
tags:GetInstanceRemovedSignal("ForgeOfferPassPad"):Connect(detach)
for _, pad in ipairs(tags:GetTagged("ForgeOfferPassPad")) do task.spawn(attach, pad) end
