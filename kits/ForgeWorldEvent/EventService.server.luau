local Schedule = require(script.Parent.Schedule)
local state = Instance.new("Folder")
state.Name = "ForgeWorldEventState"
state.Parent = game:GetService("ReplicatedStorage")
while true do
	local now = DateTime.now().UnixTimestampMillis / 1000
	local active, boundary = Schedule.stateAt(now, Schedule.config)
	state:SetAttribute("Active", active)
	state:SetAttribute("NextChangeUtc", boundary)
	if not boundary then break end
	task.wait(math.clamp(boundary - now, 0.05, 30))
end
