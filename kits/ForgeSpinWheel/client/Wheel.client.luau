local player = game:GetService("Players").LocalPlayer
local bridge = game:GetService("ReplicatedStorage"):WaitForChild("ForgeSpinWheel")
local opened = bridge:WaitForChild("Opened")
local request = bridge:WaitForChild("Request")
local tweens = game:GetService("TweenService")

local ink = Color3.fromRGB(24, 48, 55)
local dark = Color3.fromRGB(16, 41, 49)
local mint = Color3.fromRGB(169, 221, 177)
local gold = Color3.fromRGB(251, 218, 134)
local paper = Color3.fromRGB(249, 246, 231)
local muted = Color3.fromRGB(68, 93, 91)
local gui = Instance.new("ScreenGui")
gui.Name = "ForgeSpinWheelUI"
gui.DisplayOrder = 37
gui.ResetOnSpawn = false
gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
gui.Enabled = false
gui.Parent = player:WaitForChild("PlayerGui")

local function frame(parent, name, color, x, y, w, h)
    local f = Instance.new("Frame")
    f.Name = name
    f.BorderSizePixel = 0
    f.Position = UDim2.fromOffset(x,y)
    f.Size = UDim2.fromOffset(w,h)
    f.BackgroundColor3 = color
    f.Parent = parent
    return f
end
local function round(object, value)
    local corner = Instance.new("UICorner")
    corner.CornerRadius = value
    corner.Parent = object
end
local function label(parent, name, text, size, color, x, y, w, h)
    local t = Instance.new("TextLabel")
    t.Name = name
    t.Position = UDim2.fromOffset(x,y)
    t.Size = UDim2.fromOffset(w,h)
    t.BackgroundTransparency = 1
    t.Font = Enum.Font.GothamMedium
    t.TextColor3 = color
    t.TextSize = size
    t.Text = text
    t.TextXAlignment = Enum.TextXAlignment.Left
    t.Parent = parent
    return t
end
local function button(parent, name, text, color, bg, x, y, w)
    local b = Instance.new("TextButton")
    b.Name = name
    b.Position = UDim2.fromOffset(x,y)
    b.Size = UDim2.fromOffset(w,44)
    b.BorderSizePixel = 0
    b.BackgroundColor3 = bg
    b.Font = Enum.Font.GothamBold
    b.Text = text
    b.TextColor3 = color
    b.TextSize = 16
    round(b, UDim.new(0,10))
    b.Parent = parent
    return b
end
local shade = frame(gui,"Shade",dark,0,0,10,10)
shade.Size = UDim2.fromScale(1,1)
shade.BackgroundTransparency = 0.23
shade.Active = true
local panel = frame(gui,"Panel",paper,0,0,510,394)
panel.AnchorPoint = Vector2.new(0.5,0.5)
panel.Position = UDim2.fromScale(0.5,0.5)
round(panel, UDim.new(0,18))
local scale = Instance.new("UIScale")
scale.Parent = panel
local function fit()
    local available = shade.AbsoluteSize
    scale.Scale = math.max(0.1, math.min(1, (available.X - 12)/510, (available.Y - 12)/394))
end
shade:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit)

local title = label(panel,"Heading","",27,ink,18,12,390,38)
title.Font = Enum.Font.GothamBold
local close = button(panel,"Close","Close",paper,ink,429,10,64)
local dial = frame(panel,"Dial",gold,19,71,219,219)
round(dial, UDim.new(0.5,0))
local inner = frame(dial,"Inner",dark,4,4,211,211)
round(inner, UDim.new(0.5,0))
local rotor = frame(dial,"Rotor",dark,6,6,207,207)
round(rotor, UDim.new(0.5,0))
local pointer = label(dial,"Index","▼",23,paper,99,-11,24,24)
pointer.TextXAlignment = Enum.TextXAlignment.Center
pointer.ZIndex = 4
local legend = frame(panel,"Prizes",paper,254,64,237,220)
legend.BackgroundTransparency = 1
local result = label(panel,"Result","",16,ink,20,294,470,37)
result.Font = Enum.Font.GothamBold
result.TextWrapped = true
local balance = label(panel,"Balance","",15,muted,20,338,267,44)
local spin = button(panel,"Spin","Spin free",dark,mint,300,338,191)
local prizes, currency, state, midpoints
local busy = false
local generation = 0
local animation

local function draw()
    for _, child in rotor:GetChildren() do
        if child:IsA("GuiObject") then child:Destroy() end
    end
    legend:ClearAllChildren()
    local weight = 0
    for _, p in ipairs(prizes) do weight += p.Weight end
    midpoints = {}
    local first = 0
    -- Colored ticks occupy the same share of the ring as their prize's draw weight.
    for i, p in ipairs(prizes) do
        local last = first + p.Weight
        local middle = (first + p.Weight/2)/weight * 360
        midpoints[i] = middle
        local firstTick = math.ceil(first/weight * 72)
        local endTick = math.ceil(last/weight * 72) - 1
        for tick = firstTick, endTick do
            local degrees = tick * 5
            local angle = math.rad(degrees)
            local mark = frame(rotor,"Tick",p.Color,103.5+91*math.sin(angle),103.5-91*math.cos(angle),4,14)
            mark.AnchorPoint = Vector2.new(0.5,0.5)
            mark.Rotation = degrees
            round(mark, UDim.new(0.5,0))
        end
        if p.Weight/weight >= 0.08 then
            local angle = math.rad(middle)
            local number = label(rotor,"Amount",tostring(p.Amount),17,p.Color,103.5+65*math.sin(angle),103.5-65*math.cos(angle),42,28)
            number.AnchorPoint = Vector2.new(0.5,0.5)
            number.TextXAlignment = Enum.TextXAlignment.Center
            number.Rotation = middle
        end
        local top = (i-1) * math.min(42, math.floor(212 / #prizes))
        local dot = frame(legend,"Color",p.Color,0,top+7,10,10)
        round(dot, UDim.new(0.5,0))
        local reward = label(legend,"Prize"..i,p.Name.."  +"..p.Amount,15,ink,16,top,153,24)
        reward.TextTruncate = Enum.TextTruncate.AtEnd
        local odds = label(legend,"Chance"..i,string.format("%.3g%%",100*p.Weight/weight),14,muted,169,top,68,24)
        odds.TextXAlignment = Enum.TextXAlignment.Right
        first = last
    end
    local hub = frame(rotor,"Hub",mint,83.5,83.5,40,40)
    round(hub, UDim.new(0.5,0))
    local center = frame(hub,"Center",ink,11,11,18,18)
    round(center, UDim.new(0.5,0))
end
local function showState(message)
    balance.Text = string.format("%d %s  ·  %d free spins left",state.balance,currency,state.left)
    result.Text = message
    spin.Text = if state.left == 0 then "No spins left" else "Spin free"
    spin.Interactable = state.left > 0 and not busy
    spin.BackgroundColor3 = if spin.Interactable then mint else Color3.fromRGB(201, 211, 200)
end
local function winnings()
    local prize = prizes[state.index]
    return string.format("%s  ·  +%d %s",prize.Name,prize.Amount,currency)
end
opened.OnClientEvent:Connect(function(wheelTitle,money,options,current)
    if gui.Enabled then return end
    generation += 1
    currency, prizes, state = money, options, current
    busy = false
    title.Text = wheelTitle
    draw()
    rotor.Rotation = if state.index then -midpoints[state.index] else 0
    showState(if state.index then winnings() else "Choose a free spin.")
    gui.Enabled = true
    fit()
end)
close.Activated:Connect(function()
    generation += 1
    gui.Enabled = false
    if animation then animation:Cancel() end
end)
spin.Activated:Connect(function()
    if busy or not gui.Enabled or state.left <= 0 then return end
    busy = true
    local currentGeneration = generation
    showState("Spinning…")
    local ok, response = pcall(function() return request:InvokeServer(state.used + 1) end)
    if generation ~= currentGeneration then return end
    if not ok or type(response) ~= "table" then
        showState("Reopen the wheel to check your balance.")
        return
    end
    state = response
    if state.status == "won" then
        local target = -midpoints[state.index]
        local finish = rotor.Rotation + 720 + ((target - rotor.Rotation) % 360)
        animation = tweens:Create(rotor, TweenInfo.new(1.55,Enum.EasingStyle.Quart,Enum.EasingDirection.Out), {Rotation=finish})
        animation:Play()
        animation.Completed:Wait()
        if generation ~= currentGeneration then return end
        rotor.Rotation = target
        busy = false
        showState(winnings())
    else
        busy = false
        local messages = {far="Return to the wheel to spin.", busy="The wheel is settling. Try again.",
            stale="Your spin count has been refreshed.", empty="All free spins have been used this session."}
        showState(messages[state.status] or "Reopen the wheel to check your balance.")
    end
end)
