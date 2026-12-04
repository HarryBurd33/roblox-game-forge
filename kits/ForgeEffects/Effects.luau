local TweenService = game:GetService("TweenService")
local Debris = game:GetService("Debris")
local Effects = {}

function Effects.play(kind, position, scale, parent)
	assert(kind == "bloom" or kind == "sparkle", "Unknown effect")
	assert(scale > 0 and scale <= 25, "Scale must be positive and no more than 25")
	local anchor = Instance.new("Part")
	anchor.Name = "ForgeEffect_" .. kind
	anchor.Anchored = true
	anchor.CanCollide, anchor.CanQuery, anchor.CanTouch = false, false, false
	anchor.Position = position
	anchor.Size = Vector3.one * 0.2 * scale
	if kind == "bloom" then
		anchor.Shape = Enum.PartType.Ball
		anchor.Material = Enum.Material.Neon
		anchor.Color = Color3.fromRGB(61, 217, 204)
		anchor.Transparency = 0.25
		anchor.Parent = parent
		TweenService:Create(anchor, TweenInfo.new(0.65, Enum.EasingStyle.Quad, Enum.EasingDirection.Out),
			{Size = Vector3.one * 5 * scale, Transparency = 1}):Play()
	else
		anchor.Transparency = 1
		local emitter = Instance.new("ParticleEmitter")
		emitter.Texture = "rbxasset://textures/particles/sparkles_main.dds"
		emitter.Color = ColorSequence.new(Color3.fromRGB(255, 220, 110), Color3.fromRGB(250, 130, 60))
		emitter.LightEmission = 1
		emitter.Size = NumberSequence.new(0.35 * scale, 0)
		emitter.Lifetime = NumberRange.new(0.35, 0.85)
		emitter.Speed = NumberRange.new(3 * scale, 6 * scale)
		emitter.SpreadAngle = Vector2.new(30, 30)
		emitter.Rate = 0
		emitter.Parent = anchor
		anchor.Parent = parent
		emitter:Emit(18)
	end
	Debris:AddItem(anchor, 1.25)
	return anchor
end

return Effects
