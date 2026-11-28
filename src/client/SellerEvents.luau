--!nonstrict
-- M14 Part 5 (CM1): the one small, one-directional signal from the shop panels to whoever listens (CharacterMotion).
-- ShopPanel (the egg sellers: its `vendor`) and DecorStall (the Garden Stall: "garden") call purchase / refused; they
-- never know who listens. Listeners are called at once, each under pcall (a failing listener never breaks a panel).
--   SellerEvents.purchase(vendor)            a buy from this seller succeeded
--   SellerEvents.refused(vendor, code)       a buy from this seller was refused for coins or gems (code
--                                            "not_enough_coins" / "not_enough_gems"; any other code is ignored)
--   SellerEvents.connect(fn(vendor, kind, currency)) -> disconnect()   kind = "purchase" | "refused", currency =
--                                            "coins" | "gems" | nil
-- CLIENT ONLY; nothing saved, nothing sent.
local SellerEvents = {}

local listeners: { (string, string, string?) -> () } = {}
SellerEvents.log = {} :: { any } -- QA: the last 20 events {vendor, kind, currency, at}

local function fire(vendor: any, kind: string, currency: string?)
	if type(vendor) ~= "string" then
		return
	end
	table.insert(SellerEvents.log, { vendor = vendor, kind = kind, currency = currency or false, at = os.clock() })
	if #SellerEvents.log > 20 then
		table.remove(SellerEvents.log, 1)
	end
	for _, fn in table.clone(listeners) do
		local ok, err = pcall(fn, vendor, kind, currency)
		if not ok then
			warn("[HAC] SellerEvents listener: " .. tostring(err))
		end
	end
end

function SellerEvents.purchase(vendor: any)
	fire(vendor, "purchase", nil)
end

function SellerEvents.refused(vendor: any, code: any)
	if code == "not_enough_coins" then
		fire(vendor, "refused", "coins")
	elseif code == "not_enough_gems" then
		fire(vendor, "refused", "gems")
	end
end

-- round 2 (RV4 m4): take a ticket BEFORE sending the request; its purchase() / refused(code) report the seller as it
-- was when the request was sent (CharacterPlan.ticket)
local Plan = require(game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared"):WaitForChild("CharacterPlan"))
function SellerEvents.ticket(vendor: any): any
	return Plan.ticket(if type(vendor) == "string" then vendor else nil, function(who, kind, currency)
		fire(who, kind, currency)
	end)
end

function SellerEvents.connect(fn: (string, string, string?) -> ()): () -> ()
	table.insert(listeners, fn)
	return function()
		local i = table.find(listeners, fn)
		if i then
			table.remove(listeners, i)
		end
	end
end

return SellerEvents
