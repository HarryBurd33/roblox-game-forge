-- Original anchored props. Position is the base of the model, dimensions are studs.
local Models = {}

function Models.make(kind, placement, scale, parent, tint)
	assert(kind == "lantern" or kind == "pine" or kind == "waypost", "Unknown model")
	assert(scale > 0 and scale <= 100, "Scale must be positive and no more than 100")
	local model = Instance.new("Model")
	model.Name = kind
	local function piece(name, localPosition, size, color, material, shape)
		local p = Instance.new("Part")
		p.Name = name
		p.Anchored = true
		p.CanCollide = false
		p.Size = size * scale
		p.CFrame = placement * CFrame.new(localPosition * scale)
		p.Material = material
		p.Color = color
		p.Shape = shape or Enum.PartType.Block
		p.Parent = model
		return p
	end
	local wood = Color3.fromRGB(112, 77, 53)
	local post = Enum.Material.Wood
	if kind == "lantern" then
		local metal = Color3.fromRGB(54, 62, 70)
		piece("Foot", Vector3.new(0, 0.12, 0), Vector3.new(1, 0.24, 1), metal, Enum.Material.Metal)
		local glow = piece("Glow", Vector3.new(0, 0.68, 0), Vector3.new(0.7, 0.9, 0.7),
			tint or Color3.fromRGB(255, 196, 91), Enum.Material.Neon)
		local light = Instance.new("PointLight")
		light.Color, light.Range, light.Parent = glow.Color, math.min(12 * scale, 60), glow
		piece("Cap", Vector3.new(0, 1.2, 0), Vector3.new(1.1, 0.2, 1.1), metal, Enum.Material.Metal)
	elseif kind == "pine" then
		piece("Trunk", Vector3.new(0, 1, 0), Vector3.new(0.65, 2, 0.65), wood, post)
		for i = 1, 3 do
			local width = 5 - i
			piece("Canopy" .. i, Vector3.new(0, 1.8 + i, 0), Vector3.new(width, 2.4, width),
				tint or Color3.fromRGB(51, 120, 93), Enum.Material.Grass, Enum.PartType.Ball)
		end
	else
		piece("Post", Vector3.new(0, 1.8, 0), Vector3.new(0.35, 3.6, 0.35), wood, post)
		piece("Board", Vector3.new(0.6, 3, 0), Vector3.new(2.5, 0.75, 0.35),
			tint or Color3.fromRGB(230, 177, 74), post)
	end
	model.Parent = parent
	return model
end

return Models
