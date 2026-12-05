-- Forever Stat Priority: read-only access to the generated stat priority data.
-- Other addons can call ForeverStatPriority.Get("WARRIOR", "Fury").

local data = ForeverStatPriorityData
ForeverStatPriority = ForeverStatPriority or {}
local API = ForeverStatPriority

function API.Get(classToken, specName)
    local class = data and data.classes[classToken]
    return class and class[specName]
end

function API.GetClass(classToken)
    return data and data.classes[classToken]
end

function API.Info()
    return data and data.fetched, data and data.generated
end

local function findClass(arg)
    if not arg or arg == "" then
        local _, token = UnitClass("player")
        return token
    end
    arg = arg:upper():gsub("%s", "")
    for token in pairs(data.classes) do
        if token == arg then return token end
    end
end

local function findSpec(classToken, arg)
    local class = data.classes[classToken]
    if not arg or arg == "" then return nil end
    arg = arg:lower()
    for spec in pairs(class) do
        if spec:lower():find(arg, 1, true) == 1 then return spec end
    end
end

local function printSpec(classToken, spec, entry)
    print(("|cff33ff99%s %s|r (%s, Wowhead %s):"):format(spec, classToken:lower(), entry.role, entry.updated or "?"))
    for _, p in ipairs(entry.priority) do
        print(("  %d. %s"):format(p.rank, p.text))
    end
end

-- On entering a raid, say how old the data is, and warn if it's stale or some specs failed to refresh.
local STALE_DAYS = 10

local function dataAgeDays()
    local y, m, d = (data and data.fetched or ""):match("^(%d+)-(%d+)-(%d+)")
    if not y then return nil end
    local fetched = time({ year = tonumber(y), month = tonumber(m), day = tonumber(d), hour = 12 })
    return math.floor((time() - fetched) / 86400)
end
API.DataAgeDays = dataAgeDays

local lastInstance
local watcher = CreateFrame("Frame")
watcher:RegisterEvent("PLAYER_ENTERING_WORLD")
watcher:SetScript("OnEvent", function()
    local inInstance, instanceType = IsInInstance()
    local _, _, _, _, _, _, _, instanceID = GetInstanceInfo()
    if not (inInstance and instanceType == "raid") then
        lastInstance = nil
        return
    end
    if lastInstance == instanceID then return end -- only once per raid, not on every loading screen
    lastInstance = instanceID
    if not data then
        print("|cffff5555Forever Stat Priority:|r no data loaded.")
        return
    end
    local age = dataAgeDays()
    local failed = data.failed and #data.failed or 0
    if age and age > STALE_DAYS then
        print(("|cffff5555Forever Stat Priority:|r data is %d days old (%s). Update the addon in the CurseForge app."):format(age, data.fetched))
    elseif failed > 0 then
        print(("|cffffaa00Forever Stat Priority:|r data from %s, but %d spec(s) kept older data: %s"):format(
            data.fetched, failed, table.concat(data.failed, ", ")))
    else
        print(("|cff33ff99Forever Stat Priority:|r data from %s."):format(data.fetched or "?"))
    end
end)

SLASH_FOREVERSTATPRIO1 = "/statprio"
SlashCmdList.FOREVERSTATPRIO = function(msg)
    if not data then
        print("Forever Stat Priority: no data loaded.")
        return
    end
    local classArg, specArg = (msg or ""):match("^(%S*)%s*(.-)%s*$")
    local classToken = findClass(classArg)
    if not classToken or not data.classes[classToken] then
        -- maybe the first word was a spec of the player's own class
        local _, own = UnitClass("player")
        local spec = data.classes[own] and findSpec(own, classArg)
        if spec then
            return printSpec(own, spec, data.classes[own][spec])
        end
        print("Usage: /statprio [class] [spec]   e.g. /statprio warrior fury")
        return
    end
    local spec = findSpec(classToken, specArg)
    if spec then
        printSpec(classToken, spec, data.classes[classToken][spec])
    else
        for name, entry in pairs(data.classes[classToken]) do
            printSpec(classToken, name, entry)
        end
    end
    print(("|cff888888Data fetched %s.|r"):format(data.fetched or "?"))
end
