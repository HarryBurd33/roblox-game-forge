local AssetService = game:GetService("AssetService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local visualName = "PolyforkCampWaterJug"
local carriedName = "CarriedCampJug"

local function buildTemplate(mesh)
	local data = require(ReplicatedStorage.PolyforkMeshData)
	local positions, normals, colors = {}, {}, {}
	for i = 1, #data.positions, 3 do
		local x, y, z = data.positions[i], data.positions[i + 1], data.positions[i + 2]
		table.insert(positions, mesh:AddVertex(Vector3.new(x, y, z)))
	end
	for i = 1, #data.normals, 3 do
		local x, y, z = data.normals[i], data.normals[i + 1], data.normals[i + 2]
		table.insert(normals, mesh:AddNormal(Vector3.new(x, y, z)))
	end
	for i = 1, #data.colors, 3 do
		local r, g, b = data.colors[i], data.colors[i + 1], data.colors[i + 2]
		table.insert(colors, mesh:AddColor(Color3.new(r, g, b), 1))
	end
	local corner = data.corners
	for i = 1, #corner, 9 do
		local face = mesh:AddTriangle(positions[corner[i]], positions[corner[i + 3]], positions[corner[i + 6]])
		mesh:SetFaceNormals(face, { normals[corner[i + 1]], normals[corner[i + 4]], normals[corner[i + 7]] })
		mesh:SetFaceColors(face, { colors[corner[i + 2]], colors[corner[i + 5]], colors[corner[i + 8]] })
	end

	local template = AssetService:CreateMeshPartAsync(Content.fromObject(mesh))
	template.Name = visualName
	template.Color = Color3.new(1, 1, 1)
	template.Material = Enum.Material.SmoothPlastic
	template.Anchored = false
	template.Massless = true
	template.CanCollide = false
	template.CanTouch = false
	template.CanQuery = false
	return template
end

local mesh
local success, template, meshSize = pcall(function()
	mesh = assert(AssetService:CreateEditableMesh(), "editable mesh allocation unavailable")
	return buildTemplate(mesh), mesh:GetSize()
end)
if not success then
	if mesh then
		mesh:Destroy()
	end
	warn("Using the original Camp Delivery jug: " .. tostring(template))
	return
end

local function retargetOrHide(descendant, visual)
	if descendant:IsA("BasePart") and descendant ~= visual then
		descendant.LocalTransparencyModifier = 1
	elseif descendant:IsA("Highlight") and descendant.Name == "FullHighlight" then
		-- The server still owns Enabled and its fill/outline settings.
		descendant.Adornee = visual
	end
end

local watchedJugs = setmetatable({}, { __mode = "k" })
local function watchJug(jug)
	if jug.Name ~= carriedName or not jug:IsA("Model") or watchedJugs[jug] then
		return
	end
	watchedJugs[jug] = true

	local visual
	local function attach()
		local root = jug.PrimaryPart
		if visual or not root or not jug:IsDescendantOf(workspace) then
			return
		end

		local replacement
		local attached, err = pcall(function()
			replacement = template:Clone()
			if replacement.MeshContent.Object ~= mesh then
				replacement:ApplyMesh(template)
			end
			assert(replacement.MeshContent.Object == mesh, "clone lost its editable geometry")
			replacement.Size = meshSize * (1.65 / meshSize.Y)
			replacement.CFrame = root.CFrame * CFrame.new(0, 0.17, 0)
			local weld = Instance.new("WeldConstraint")
			weld.Part0 = root
			weld.Part1 = replacement
			weld.Parent = replacement
			replacement.Parent = jug
		end)
		if not attached then
			if replacement then
				replacement:Destroy()
			end
			warn("Using the original Camp Delivery jug: " .. tostring(err))
			return
		end

		visual = replacement
		for _, descendant in jug:GetDescendants() do
			retargetOrHide(descendant, visual)
		end
	end

	jug:GetPropertyChangedSignal("PrimaryPart"):Connect(attach)
	jug.AncestryChanged:Connect(attach)
	jug.DescendantAdded:Connect(function(descendant)
		if visual then
			retargetOrHide(descendant, visual)
		end
	end)
	attach()
end

local function watchCharacter(character)
	character.ChildAdded:Connect(watchJug)
	for _, child in character:GetChildren() do
		watchJug(child)
	end
end

local function watchPlayer(player)
	player.CharacterAdded:Connect(watchCharacter)
	if player.Character then
		watchCharacter(player.Character)
	end
end

Players.PlayerAdded:Connect(watchPlayer)
for _, player in Players:GetPlayers() do
	watchPlayer(player)
end
