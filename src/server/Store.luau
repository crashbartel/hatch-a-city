--!strict
-- Profile storage. Default backend: an in-memory table that lives as long as this server
-- (the isolated test save). The DataStore backend is opt-in, dev-place-only, and never enabled here.
local ServerStorage = game:GetService("ServerStorage")

export type Store = {
	load: (self: Store, userId: number) -> (boolean, any?),
	save: (self: Store, userId: number, data: any) -> boolean,
}

local DEV_PLACE_ID = 78764142489156
local STORE_NAME = "HAC_DEV_v1"
local RETRIES = 3

local function deepCopy(v: any): any
	if type(v) ~= "table" then
		return v
	end
	local t = {}
	for k, x in v do
		t[k] = deepCopy(x)
	end
	return t
end

-- survives player leave/rejoin inside one running server
local memory: { [string]: any } = {}

local MemoryStore = {}
MemoryStore.__index = MemoryStore

function MemoryStore.load(_self: any, userId: number): (boolean, any?)
	return true, deepCopy(memory[tostring(userId)])
end

function MemoryStore.save(_self: any, userId: number, data: any): boolean
	memory[tostring(userId)] = deepCopy(data)
	return true
end

local DataStoreBackend = {}
DataStoreBackend.__index = DataStoreBackend

local function withRetries(fn: () -> any): (boolean, any)
	local lastErr: any = nil
	for attempt = 1, RETRIES do
		local ok, res = pcall(fn)
		if ok then
			return true, res
		end
		lastErr = res
		warn(`[HAC] DataStore attempt {attempt} failed: {res}`)
		if attempt < RETRIES then
			task.wait(attempt)
		end
	end
	return false, lastErr
end

function DataStoreBackend.load(self: any, userId: number): (boolean, any?)
	local ok, res = withRetries(function()
		return self.ds:GetAsync("u_" .. tostring(userId))
	end)
	if not ok then
		return false, nil
	end
	return true, deepCopy(res)
end

function DataStoreBackend.save(self: any, userId: number, data: any): boolean
	local copy = deepCopy(data)
	local ok = withRetries(function()
		self.ds:SetAsync("u_" .. tostring(userId), copy)
		return true
	end)
	return ok
end

local Store = {}

function Store.new(): Store
	local cfg = ServerStorage:FindFirstChild("HAC_Config")
	if cfg and cfg:GetAttribute("UseDevDataStore") == true then
		if game.PlaceId ~= DEV_PLACE_ID then
			warn("[HAC] UseDevDataStore refused: not the dev place; using memory store")
		else
			local ds = game:GetService("DataStoreService"):GetDataStore(STORE_NAME)
			return (setmetatable({ ds = ds, kind = "datastore" }, DataStoreBackend) :: any) :: Store
		end
	end
	return (setmetatable({ kind = "memory" }, MemoryStore) :: any) :: Store
end

return Store
