-- Session-only balance and inventory. Require this module on the server.
local Shop = {}
Shop.startingCoins = 10
Shop.prices = {Lantern = 6, Compass = 14}

function Shop.newWallet()
	return {coins = Shop.startingCoins, owned = {}}
end

function Shop.purchase(wallet, item)
	local price = Shop.prices[item]
	if not price then return false, "Unknown item" end
	if wallet.owned[item] then return false, "Already owned" end
	if wallet.coins < price then return false, "Need more coins" end
	wallet.coins -= price
	wallet.owned[item] = true
	return true, "Purchased " .. item
end

return Shop
