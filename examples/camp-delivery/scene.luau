-- Camp Delivery scenery and original jug, built entirely from editable Studio instances.
local ServerStorage = game:GetService("ServerStorage")

local vec = Vector3.new
local at = CFrame.new
local rgb = Color3.fromRGB

local colors = {
	ink = rgb(34, 54, 56),
	bark = rgb(89, 60, 47),
	wood = rgb(153, 107, 73),
	edge = rgb(219, 164, 107),
	canvas = rgb(255, 234, 187),
	pebble = rgb(121, 137, 124),
	darkLeaf = rgb(40, 87, 76),
	leaf = rgb(59, 119, 85),
	lightLeaf = rgb(111, 150, 89),
	fern = rgb(137, 163, 87),
	wetDark = rgb(31, 92, 94),
	wet = rgb(57, 164, 155),
	wetLight = rgb(149, 224, 199),
	dryDark = rgb(154, 77, 42),
	dry = rgb(206, 106, 57),
	dryLight = rgb(252, 196, 116),
	path = rgb(203, 183, 136),
	pathEdge = rgb(170, 164, 118),
}

local function group(parent, name)
	local model = Instance.new("Model")
	model.Name = name
	model.Parent = parent
	return model
end

local function part(parent, name, size, frame, color, material, collides, shape)
	local block = Instance.new("Part")
	block.Name = name
	block.Size = size
	block.CFrame = frame
	block.Color = color
	block.Material = material or Enum.Material.SmoothPlastic
	block.Shape = shape or Enum.PartType.Block
	block.TopSurface = Enum.SurfaceType.Smooth
	block.BottomSurface = Enum.SurfaceType.Smooth
	block.Anchored = true
	block.CanCollide = collides == true
	block.CanTouch = false
	block.Parent = parent
	return block
end

local function sign(parent, header, detail, frame, width, accent)
	local board = part(parent, "Sign Board", vec(width, 1.38, 0.20), frame, colors.ink)
	part(parent, "Sign Top Edge", vec(width, 0.10, 0.24), frame * at(0, 0.68, 0), accent)
	part(parent, "Sign Bottom Edge", vec(width, 0.10, 0.24), frame * at(0, -0.68, 0), accent)

	local face = Instance.new("SurfaceGui")
	face.Name = "Lettering"
	face.Face = Enum.NormalId.Back
	face.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	face.PixelsPerStud = 85
	face.LightInfluence = 0
	face.Parent = board

	for _, line in ipairs({
		{ "Title", header, 0.10, 0.51, colors.canvas },
		{ "Subtitle", detail, 0.63, 0.23, accent },
	}) do
		local label = Instance.new("TextLabel")
		label.Name = line[1]
		label.Text = line[2]
		label.Position = UDim2.fromScale(0.07, line[3])
		label.Size = UDim2.fromScale(0.86, line[4])
		label.BackgroundTransparency = 1
		label.TextColor3 = line[5]
		label.Font = Enum.Font.GothamBold
		label.TextScaled = true
		label.Parent = face
	end
end

local function canopy(parent, x, rackColor, brightColor)
	local origin = at(x, 0, 0)
	for _, side in ipairs({ -1, 1 }) do
		part(parent, "Awning Post", vec(0.20, 5.48, 0.20), origin * at(side * 2.35, 2.74, -1.62), colors.bark)
		part(parent, "Counter Leg", vec(0.19, 1.83, 0.19), origin * at(side * 1.82, 0.91, 0.60), colors.bark)
		part(parent, "Rear Counter Leg", vec(0.19, 1.83, 0.19), origin * at(side * 1.82, 0.91, -0.53), colors.bark)
	end
	part(parent, "Counter Apron", vec(3.73, 0.37, 1.24), origin * at(0, 1.68, 0), rackColor)
	part(parent, "Counter Shelf", vec(3.72, 0.16, 1.34), origin * at(0, 0.65, 0), colors.wood)

	local roof = origin * at(0, 5.73, -1.05) * CFrame.Angles(math.rad(12), 0, 0)
	for stripe = -3, 3 do
		local stripeColor = stripe % 2 == 0 and brightColor or rackColor
		part(parent, "Awning Stripe", vec(0.77, 0.16, 2.78), roof * at(stripe * 0.77, 0, 0), stripeColor)
	end
	part(parent, "Awning Fascia", vec(5.39, 0.21, 0.12), roof * at(0, -0.12, 1.35), rackColor)
end

local function buildTap(camp)
	local x = -9
	local body = group(camp, "Water Station")
	canopy(body, x, colors.wetDark, colors.wet)
	sign(body, "CAMPSITE TAP", "FILL YOUR JUG", at(x, 4.71, -1.34), 4.34, colors.wetLight)

	local tap = part(camp, "Tap", vec(4.0, 0.25, 1.63), at(x, 2, 0), colors.wetDark, nil, true)
	part(body, "Sink Liner", vec(2.22, 0.07, 1.23), tap.CFrame * at(0, 0.14, 0.02), colors.wet)
	part(body, "Basin", vec(1.91, 0.04, 0.92), tap.CFrame * at(0, 0.18, 0.02), colors.ink)
	part(body, "Drain", vec(0.03, 0.25, 0.25), tap.CFrame * at(0, 0.21, 0.02) * CFrame.Angles(0, 0, math.pi / 2),
		colors.pebble, Enum.Material.Metal, false, Enum.PartType.Cylinder)

	local faucet = Color3.fromRGB(166, 188, 184)
	part(body, "Tap Pipe", vec(0.24, 1.25, 0.24), tap.CFrame * at(0, 0.77, -0.59), faucet, Enum.Material.Metal)
	part(body, "Spout", vec(0.24, 0.23, 0.62), tap.CFrame * at(0, 1.31, -0.32), faucet, Enum.Material.Metal)
	part(body, "Spout End", vec(0.22, 0.28, 0.22), tap.CFrame * at(0, 1.21, -0.01), faucet, Enum.Material.Metal)
	part(body, "Tap Handle", vec(0.58, 0.14, 0.19), tap.CFrame * at(0, 1.50, -0.59), colors.wetLight)
	part(body, "Water Line", vec(0.09, 0.76, 0.09), tap.CFrame * at(0, 0.68, -0.01), colors.wetLight).Transparency = 0.32
end

local function buildKitchen(camp)
	local x = 9
	local body = group(camp, "Kitchen Counter")
	canopy(body, x, colors.dryDark, colors.dry)
	sign(body, "CAMP KITCHEN", "DELIVER WATER", at(x, 4.71, -1.34), 4.34, colors.dryLight)

	local kitchen = part(camp, "Kitchen", vec(4.0, 0.25, 1.63), at(x, 2, 0), colors.edge, nil, true)
	part(body, "Delivery Tray", vec(1.87, 0.11, 1.25), kitchen.CFrame * at(0.85, 0.17, 0.05), colors.dryDark)
	for _, side in ipairs({ -1, 1 }) do
		part(body, "Tray Rail", vec(0.11, 0.19, 1.25), kitchen.CFrame * at(0.85 + side * 0.88, 0.24, 0.05), colors.dryLight)
	end
	part(body, "Stove Base", vec(1.38, 0.16, 1.20), kitchen.CFrame * at(-0.98, 0.20, -0.04), colors.ink)
	local pot = kitchen.CFrame * at(-0.98, 0.57, -0.04) * CFrame.Angles(0, 0, math.pi / 2)
	part(body, "Soup Pot", vec(0.68, 0.91, 0.91), pot, colors.pebble, Enum.Material.Metal, false, Enum.PartType.Cylinder)
	part(body, "Pot Lid", vec(0.10, 0.99, 0.99), pot * at(0.36, 0, 0), colors.ink, nil, false, Enum.PartType.Cylinder)
	part(body, "Lid Handle", vec(0.16, 0.18, 0.32), pot * at(0.47, 0, 0), colors.dryLight)
	part(body, "Pot Handle", vec(1.30, 0.12, 0.24), kitchen.CFrame * at(-0.98, 0.71, -0.04), colors.ink)
end

local function tree(parent, x, z, height, yaw)
	local model = group(parent, "Pine")
	local root = at(x, 0, z) * CFrame.Angles(0, yaw, 0)
	part(model, "Trunk", vec(height * 0.09, height * 0.66, height * 0.09), root * at(0, height * 0.33, 0),
		colors.bark, nil, true)
	for index, layer in ipairs({ colors.darkLeaf, colors.leaf, colors.lightLeaf }) do
		local width = height * (0.49 - (index - 1) * 0.13)
		local frame = root * at(0, height * (0.42 + (index - 1) * 0.20), 0)
		part(model, "Pine Boughs", vec(width, height * 0.26, width), frame * CFrame.Angles(0, index * 0.53, 0), layer)
	end
end

local function tent(parent, x, z, wall, yaw)
	local model = group(parent, "A-Frame Tent")
	local root = at(x, 0, z) * CFrame.Angles(0, yaw, 0)
	part(model, "Groundsheet", vec(5.58, 0.12, 4.91), root * at(0, 0.07, 0), colors.bark)
	part(model, "Tent Interior", vec(1.36, 1.71, 4.25), root * at(0, 0.93, -0.22), colors.ink)
	part(model, "Ridge Pole", vec(0.14, 0.14, 5.28), root * at(0, 3.43, 0), colors.edge)
	for _, side in ipairs({ -1, 1 }) do
		local panel = root * at(side * 1.23, 1.74, 0) * CFrame.Angles(0, 0, -side * math.rad(55))
		part(model, "Canvas Wall", vec(4.18, 0.15, 4.65), panel, wall, nil, true)
		part(model, "Canvas Hem", vec(4.21, 0.18, 0.17), panel * at(0, 0.02, 2.35), colors.canvas)
		part(model, "Tent Foot", vec(0.17, 0.18, 4.80), root * at(side * 2.46, 0.14, 0), colors.bark)
	end
	part(model, "Tent Door Flap", vec(1.48, 1.74, 0.12), root * at(0, 0.93, 2.12), colors.ink)
end

local function trail(parent)
	for _, strip in ipairs({
		{ 0, 6.3, 3.65, 7.4, -5 },
		{ -6.1, 3.05, 8.3, 3.0, 9 },
		{ 6.1, 3.05, 8.3, 3.0, -9 },
		{ -9.0, 0.4, 5.5, 5.5, 6 },
		{ 9.0, 0.4, 5.5, 5.5, -6 },
	}) do
		local trailFrame = at(strip[1], 0.02, strip[2]) * CFrame.Angles(0, math.rad(strip[5]), 0)
		part(parent, "Packed Earth Border", vec(strip[3] + 0.42, 0.028, strip[4] + 0.36), trailFrame, colors.pathEdge)
		part(parent, "Packed Earth", vec(strip[3], 0.031, strip[4]), trailFrame * at(0, 0.008, 0), colors.path, Enum.Material.Sand)
	end
end

local function landscape(camp)
	local landscapeModel = group(camp, "Campground")
	trail(landscapeModel)
	tent(landscapeModel, -17.2, -8.7, colors.wet, 0.31)
	tent(landscapeModel, 16.1, -10.0, colors.dry, -0.29)

	for _, pine in ipairs({
		{ -23, -13, 12.2, 0.30 }, { -19, -19, 10.6, 0.20 }, { -16, -13.5, 8.1, 0.13 },
		{ -11, -17, 10.8, 0.43 }, { -7.5, -13, 7.9, 0.90 }, { -2.0, -19, 11.2, 0.30 },
		{ 4.0, -17, 8.8, 0.07 }, { 9.5, -19, 12.5, 0.50 }, { 13.4, -15.6, 8.2, 0.35 },
		{ 20, -16.5, 12.0, 1.40 }, { 23, -10.3, 10.0, 0.80 }, { 28, -15.0, 11.8, 0.10 },
	}) do
		tree(landscapeModel, pine[1], pine[2], pine[3], pine[4])
	end

	local common = group(landscapeModel, "Courtyard")
	sign(common, "CEDAR CREEK", "CAMPGROUND", at(0, 3.85, -10.6), 6.15, colors.dryLight)
	for _, side in ipairs({ -1, 1 }) do
		part(common, "Camp Sign Post", vec(0.23, 4.43, 0.23), at(side * 2.64, 2.22, -10.77), colors.wood)
		part(common, "Bench Seat", vec(4.2, 0.22, 0.91), at(side * 4.6, 1.05, -7.10), colors.wood, nil, true)
		for _, leg in ipairs({ -1, 1 }) do
			part(common, "Bench Support", vec(0.21, 0.94, 0.77), at(side * 4.6 + leg * 1.56, 0.47, -7.10), colors.bark)
		end
	end

	for _, stone in ipairs({
		{ -14.6, 0.0, 0.9 }, { -13.6, -0.5, 0.47 }, { -5.9, -3.3, 0.54 }, { -4.7, -3.2, 0.74 },
		{ 4.9, -3.4, 0.80 }, { 14.2, 0.5, 1.15 }, { 15.4, 0.45, 0.57 }, { 19.9, -5.2, 0.83 },
	}) do
		local width = stone[3]
		part(landscapeModel, "Trail Stone", vec(width, width * 0.50, width * 0.73),
			at(stone[1], width * 0.19, stone[2]) * CFrame.Angles(0.12, stone[1], 0.16), colors.pebble, Enum.Material.Slate)
	end

	for _, tuft in ipairs({
		{ -17.5, -3.7 }, { -13.7, -1.6 }, { -5.4, -3.4 }, { 5.7, -3.0 }, { 14.8, -1.5 }, { 18.7, -4.0 },
	}) do
		for blade = -1, 1 do
			part(landscapeModel, "Grass Blade", vec(0.13, 0.48 + math.abs(blade) * 0.12, 0.08),
				at(tuft[1] + blade * 0.21, 0.26, tuft[2]) * CFrame.Angles(0.12, tuft[1], -blade * 0.32), colors.fern)
		end
	end
end

local function makeJug()
	local jug = group(ServerStorage, "CampJug")
	local body = part(jug, "Jug Body", vec(1.22, 1.0, 0.82), at(0, 0, 0), colors.wetLight)
	local upright = CFrame.Angles(0, 0, math.pi / 2)
	part(jug, "Jug Shoulder", vec(0.17, 0.88, 0.75), at(-0.084, 0.66, 0) * upright,
		colors.wetLight, nil, false, Enum.PartType.Cylinder)
	part(jug, "Jug Neck", vec(0.24, 0.46, 0.46), at(-0.27, 0.82, 0) * upright,
		colors.wet, nil, false, Enum.PartType.Cylinder)
	part(jug, "Jug Cap", vec(0.13, 0.52, 0.52), at(-0.27, 0.98, 0) * upright,
		colors.wetDark, nil, false, Enum.PartType.Cylinder)
	part(jug, "Cap Ridge", vec(0.25, 0.045, 0.53), at(-0.27, 1.03, 0), colors.wet)
	part(jug, "Jug Carry Grip", vec(0.52, 0.14, 0.17), at(0.44, 0.82, 0), colors.wetDark)
	part(jug, "Jug Handle Post", vec(0.15, 0.32, 0.17), at(0.63, 0.69, 0), colors.wetDark)
	part(jug, "Jug Handle Joint", vec(0.17, 0.24, 0.17), at(0.25, 0.73, 0), colors.wetDark)
	part(jug, "Jug Foot", vec(1.24, 0.16, 0.84), at(0, -0.46, 0), colors.wetDark)

	for _, side in ipairs({ -1, 1 }) do
		local badge = at(-0.12, 0.025, side * 0.415)
		part(jug, "Jug Badge", vec(0.66, 0.37, 0.016), badge, colors.wet)
		part(jug, "Badge Drop", vec(0.17, 0.17, 0.022), badge * at(0, 0, side * 0.012) * CFrame.Angles(0, 0, math.pi / 4),
			colors.canvas)
	end

	jug.PrimaryPart = body
	for _, piece in ipairs(jug:GetChildren()) do
		piece.Massless = true
		piece.CanQuery = false
	end
	return jug
end

return function()
	local previous = workspace:FindFirstChild("CampDelivery")
	local previousJug = ServerStorage:FindFirstChild("CampJug")
	assert(not previous and not previousJug, "Camp Delivery already exists. Remove the earlier scene and jug before rebuilding.")

	local camp = group(workspace, "CampDelivery")
	buildTap(camp)
	buildKitchen(camp)
	landscape(camp)
	return camp, makeJug()
end
