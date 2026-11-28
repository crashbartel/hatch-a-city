-- Edit-mode recipe: loads the shared modules and Rules from their Source (no require cache, no services needed)
-- and runs SharedSpec, RulesSpec, EconomySpec, ShopSpec and the themes-pass specs CatalogSpec (T4), LandSpec (T2),
-- CityLevelSpec (T3). Returns a text report. Changes nothing in the place.
-- Shared = EVERY ModuleScript in ReplicatedStorage.HAC.Shared (so Tuning, Economy, Shop, Land and CityLevel are
-- included once synced); the first line lists them and says which economy / themes modules are missing.
-- EconomySpec / ShopSpec / CatalogSpec / LandSpec / CityLevelSpec: function(Shared) -> {passed, failed, lines}; a spec
-- that is not synced yet is SKIPPED with one line (not counted as a failure, but a SKIPPED line after integration is a
-- finding: docs/QA_THEMES.md R8).
-- Suburban pass (assignment 12, docs/QA_PLACEMENT.md): every other ModuleScript named *Spec in ServerStorage.HAC_Tests
-- is found and run automatically (same function(Shared) shape; RulesSpec keeps its (Shared, Rules) special case), and the
-- second line lists every spec that ran.
return function(onlyFailures: boolean?)
	assert(game.PlaceId == 0, "wrong place")
	local RS = game:GetService("ReplicatedStorage")
	local cache: { [Instance]: any } = {}
	local function load(inst: Instance): any
		if cache[inst] ~= nil then
			return cache[inst]
		end
		local fn, err = loadstring((inst :: any).Source, inst.Name)
		if not fn then
			error("COMPILE " .. inst:GetFullName() .. ": " .. tostring(err), 0)
		end
		local env = setmetatable({ script = inst, require = load }, { __index = getfenv() })
		setfenv(fn, env)
		local value = fn()
		cache[inst] = value
		return value
	end

	local out = {}
	local Shared = {}
	local names = {}
	for _, m in RS.HAC.Shared:GetChildren() do
		if m:IsA("ModuleScript") then
			local ok, res = pcall(load, m)
			if ok then
				Shared[m.Name] = res
				table.insert(names, m.Name)
			else
				table.insert(out, "Shared." .. m.Name .. " LOAD FAILED: " .. tostring(res))
			end
		end
	end
	table.sort(names)
	local missing, missingThemes = {}, {}
	for _, n in { "Tuning", "Economy", "Shop" } do
		if Shared[n] == nil then
			table.insert(missing, n)
		end
	end
	for _, n in { "Land", "CityLevel" } do -- themes pass (T2 / T3)
		if Shared[n] == nil then
			table.insert(missingThemes, n)
		end
	end
	table.insert(out, 1, "Shared loaded: " .. table.concat(names, ", ")
		.. (if #missing > 0 then "  (economy modules MISSING: " .. table.concat(missing, ", ") .. ")" else "")
		.. (if #missingThemes > 0 then "  (themes modules MISSING: " .. table.concat(missingThemes, ", ") .. ")" else ""))

	local function run(name: string, fn: () -> any)
		local ok, res = xpcall(fn, function(e)
			return tostring(e) .. "\n" .. debug.traceback()
		end)
		if not ok then
			table.insert(out, name .. " CRASHED: " .. tostring(res))
			return
		end
		if type(res) ~= "table" or type(res.passed) ~= "number" or type(res.failed) ~= "number" then
			table.insert(out, name .. " BAD RESULT: expected {passed, failed, lines}, got " .. typeof(res))
			return
		end
		table.insert(out, string.format("%s passed=%d failed=%d", name, res.passed, res.failed))
		for _, line in res.lines or {} do
			if not onlyFailures or string.sub(line, 1, 4) ~= "PASS" then
				table.insert(out, "  " .. line)
			end
		end
	end
	local tests = game:GetService("ServerStorage").HAC_Tests
	local ran, skipped = {}, {}
	local done: { [string]: boolean } = {}
	local function runSpec(name: string, fn: () -> any)
		done[name] = true
		table.insert(ran, name)
		run(name, fn)
	end
	runSpec("SharedSpec", function()
		return load(tests.SharedSpec)(Shared)
	end)
	-- RulesSpec keeps its special case: it gets the Rules module (from its Source, init with this Shared) as well
	runSpec("RulesSpec", function()
		local Rules = load(game:GetService("ServerScriptService").HAC.Rules)
		Rules.init(Shared)
		return load(tests.RulesSpec)(Shared, Rules)
	end)
	-- economy pass specs (E1 / E2) and themes pass specs (T4 catalog, T2 land, T3 city level):
	-- function(Shared) -> {passed, failed, lines}
	for _, spec in { "EconomySpec", "ShopSpec", "CatalogSpec", "LandSpec", "CityLevelSpec" } do
		local inst = tests:FindFirstChild(spec)
		if inst and inst:IsA("ModuleScript") then
			runSpec(spec, function()
				return load(inst)(Shared)
			end)
		else
			done[spec] = true
			table.insert(skipped, spec)
			table.insert(out, spec .. " SKIPPED: ServerStorage.HAC_Tests." .. spec .. " not found (not written or not synced yet)")
		end
	end
	-- Suburban pass (assignment 12): any other ModuleScript named *Spec in HAC_Tests runs too, same function(Shared)
	-- shape, in name order (a new spec needs no edit here). A spec that is not that shape reports BAD RESULT / CRASHED.
	local extra = {}
	for _, inst in tests:GetChildren() do
		if inst:IsA("ModuleScript") and string.sub(inst.Name, -4) == "Spec" and not done[inst.Name] then
			table.insert(extra, inst)
		end
	end
	table.sort(extra, function(a, b)
		return a.Name < b.Name
	end)
	for _, inst in extra do
		runSpec(inst.Name, function()
			return load(inst)(Shared)
		end)
	end
	table.insert(out, 2, "Specs run (" .. #ran .. "): " .. table.concat(ran, ", ")
		.. (if #extra > 0 then "  (found automatically: " .. #extra .. ")" else "")
		.. (if #skipped > 0 then "  | SKIPPED: " .. table.concat(skipped, ", ") else ""))
	return table.concat(out, "\n")
end
