-- UTC Unix seconds. EverySeconds = nil selects one occurrence.
local Schedule = {}
Schedule.config = {StartsAt = 0, EverySeconds = 300, DurationSeconds = 60}

function Schedule.stateAt(now, config)
	local start, duration, period = config.StartsAt, config.DurationSeconds, config.EverySeconds
	assert(duration > 0 and (period == nil or period >= duration), "Duration must be positive and fit the recurrence")
	local finish = config.EndsAt
	assert(finish == nil or finish > start, "EndsAt must be after StartsAt")
	if finish and now >= finish then return false, nil end
	if now < start then return false, start end
	if period == nil and now >= start + duration then return false, nil end
	local cycle = period and start + math.floor((now - start) / period) * period or start
	local active = now < cycle + duration
	-- Adjacent active windows form one continuous event.
	if period == duration then return true, finish end
	local boundary = active and cycle + duration or cycle + period
	return active, finish and math.min(finish, boundary) or boundary
end

return Schedule
