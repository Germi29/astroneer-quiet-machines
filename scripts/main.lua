-- Quiet Machines for Astroneer (UE4SS Lua Controller v1.1.0)
-- Low-overhead, event-driven Wwise OutputBusVolume controller for base machines.

local MOD_TAG = "[QuietMachines] "
local CONFIG_CLASS_PATH = "/Game/Mods/MaNaM/QuietMachines/QuietMachinesConfig.QuietMachinesConfig_C"

local function GetConfigFilePath()
    local info = debug.getinfo(1, "S")
    if info and info.source and string.sub(info.source, 1, 1) == "@" then
        local scriptPath = string.sub(info.source, 2)
        local dir = string.match(scriptPath, "^(.*[\\/])")
        if dir then
            return dir .. "quiet_machines.cfg"
        end
    end
    return "quiet_machines.cfg"
end

local CONFIG_FILE = GetConfigFilePath()

-- Saved user settings
local sliderPercent = 25.0
local isMuted = false

-- Lightweight O(1) tracking (only stores numeric addresses, NEVER holds UObject refs across ticks)
local appliedVersion = 1
local appliedAk = {}
local appliedAkCount = 0
local configHooksRegistered = false
local loopStarted = false
local inGameplay = false

local EXCLUDE_PATTERNS = {
    "DesignAstro",
    "AstroCharacter",
    "BackpackRail",
    "DeformTool",
    "TerrainTool",
    "PlayController",
    "HUD",
    "Camera",
    "Rover",
    "Hoverboard",
    "VTOL",
    "GravitySphere",
    "PersonalBeepyShuttle",
    "Dropship",
}

local MACHINE_PATTERNS = {
    -- Processing & Production
    "Smelter",
    "ResourceCombiner",
    "AtmosphericCondenser",
    "MineralExtractor",
    "ResourceExtractor",
    "ResearchModule",
    "ResearchStation",
    "Trade_Large",
    "Trade_Ship",
    "ExoRequestModule",
    "ExoRequestShip",
    "Shredder",
    "CrystalRefinery",
    "SedimentFilter",
    "ItemConverter",
    "Cauldrangea",
    "Composter",
    -- Automation & Printing
    "AutoCrane",
    "CraneLarge",
    "Printer_Breadboards",
    "Printer_Medium",
    "Printer_Vehicles",
    "DronePrinter",
    "ResourceTapper",
    "Splitter",
    "ResourceCanister",
    "LiquidCanister",
    "GasCanister",
    "LogisticsComplex",
    "RailStation",
    "RailCar_Engine",
    -- Power & Life Support
    "Generator_Small",
    "Generator_Medium",
    "RTG_Base",
    "QT_RTG",
    "Wind_Small",
    "Wind_Medium",
    "Wind_Large",
    "Wind_XL",
    "Solar_Small",
    "Solar_Medium",
    "Solar_Large",
    "Solar_Array",
    "Battery_Medium",
    "Battery_Large",
    "Oxygenator",
    "Shelter_T2",
    "Shelter_T4",
    "GlitchShelter",
    -- Megatech, Glitchwalkers & 10th Anniversary structures
    "BP_MS_Museum",
    "BP_MS_OrbitalPlatform",
    "BP_MS_Anchor",
    "BP_MS_DLS_AnchorTube",
    "BP_DLS_ControlPanel",
    "BP_MS_Wreck",
    "BP_MS_SpacePort",
    "BP_MS_VehiclePort",
    "BP_MS_X_XL_Platform",
    "BP_VendingMachine",
    "BP_MS_Biodome",
    "BP_Biodome",
    "BP_MegaStructureDeconstructor",
    "GW_DCipher",
    "StormDataCollector",
    "Ruby_Base",
}

local function Log(msg)
    print(MOD_TAG .. tostring(msg) .. "\n")
end

local function IsValidObj(obj)
    return obj ~= nil and obj:IsValid()
end

local function Clamp(val, lo, hi)
    if val < lo then return lo end
    if val > hi then return hi end
    return val
end

local function GetEffectiveVolume()
    if isMuted then return 0.0 end
    return Clamp(sliderPercent, 0.0, 100.0) / 100.0
end

local function LoadSavedSettings()
    local f = io.open(CONFIG_FILE, "r")
    if not f then return end
    for line in f:lines() do
        local k, v = string.match(line, "^%s*([%w_]+)%s*=%s*(.-)%s*$")
        if k == "volume_percent" then
            local num = tonumber(v)
            if num ~= nil then
                sliderPercent = Clamp(num, 0.0, 100.0)
            end
        elseif k == "muted" then
            isMuted = (v == "true" or v == "1")
        end
    end
    f:close()
    Log(string.format("Loaded config: volume=%.0f%% muted=%s", sliderPercent, tostring(isMuted)))
end

local function SaveSettings()
    local f = io.open(CONFIG_FILE, "w")
    if not f then return end
    f:write(string.format("volume_percent=%.1f\n", sliderPercent))
    f:write(string.format("muted=%s\n", isMuted and "true" or "false"))
    f:close()
end

local function IsMachineActorName(fullName)
    if type(fullName) ~= "string" then return false end
    if string.find(fullName, "Default__", 1, true) ~= nil then return false end

    for _, ex in ipairs(EXCLUDE_PATTERNS) do
        if string.find(fullName, ex, 1, true) ~= nil then
            return false
        end
    end

    for _, pat in ipairs(MACHINE_PATTERNS) do
        if string.find(fullName, pat, 1, true) ~= nil then
            return true
        end
    end
    return false
end

local function ResetAppliedCache()
    appliedAk = {}
    appliedAkCount = 0
    appliedVersion = appliedVersion + 1
end

local function SweepMachineAkComponents(forceAll, logSummary)
    if not inGameplay then return end

    if forceAll or appliedAkCount > 2500 then
        ResetAppliedCache()
    end

    local vol = GetEffectiveVolume()
    local allAk = FindAllOf("AkComponent")
    if allAk == nil then return end

    local updatedCount = 0
    local ver = appliedVersion

    for _, ak in ipairs(allAk) do
        if IsValidObj(ak) then
            local akAddr = ak:GetAddress()
            if appliedAk[akAddr] ~= ver then
                appliedAk[akAddr] = ver
                appliedAkCount = appliedAkCount + 1

                pcall(function()
                    local owner = ak:GetOwner()
                    if IsValidObj(owner) then
                        local dying = false
                        local okD, isDying = pcall(function() return owner:IsActorBeingDestroyed() end)
                        if okD and isDying == true then dying = true end

                        if not dying then
                            local fullName = owner:GetFullName()
                            if IsMachineActorName(fullName) then
                                ak:SetOutputBusVolume(vol)
                                updatedCount = updatedCount + 1
                            end
                        end
                    end
                end)
            end
        end
    end

    if logSummary then
        Log(string.format(
            "Applied volume=%.0f%% (bus=%.2f, muted=%s) to %d machine AkComponents",
            sliderPercent, vol, tostring(isMuted), updatedCount
        ))
    end
end

local function SyncFromConfigWidget(widget)
    if not IsValidObj(widget) then return end

    local newSlider = sliderPercent
    local gotSlider = false
    pcall(function()
        local s2 = widget.Setting2_widget
        if IsValidObj(s2) then
            local okV, v = pcall(function() return s2:GetSliderValue() end)
            if okV and type(v) == "number" then
                newSlider = Clamp(v, 0.0, 100.0)
                gotSlider = true
            end
        end
    end)
    if not gotSlider then
        pcall(function()
            local v2 = widget.Setting2
            if type(v2) == "number" then
                newSlider = Clamp(v2, 0.0, 100.0)
            end
        end)
    end

    local newMute = isMuted
    pcall(function()
        local v3 = widget.Setting3
        if type(v3) == "boolean" then
            newMute = v3
        end
    end)

    if math.abs(newSlider - sliderPercent) >= 0.25 or newMute ~= isMuted then
        sliderPercent = newSlider
        isMuted = newMute
        SaveSettings()
        SweepMachineAkComponents(true, true)
    end
end

local function SetupConfigWidgetUI(widget)
    if not IsValidObj(widget) then return end
    pcall(function()
        local s1 = widget.Setting1_widget
        if IsValidObj(s1) then s1:SetVisibility(1) end -- Collapsed
    end)
    pcall(function()
        local dbg = widget.Debug_widget
        if IsValidObj(dbg) then dbg:SetVisibility(1) end -- Collapsed
    end)
    pcall(function()
        local s2 = widget.Setting2_widget
        if IsValidObj(s2) then
            s2.SliderMax = 100.0
            s2:SetSliderValue(sliderPercent)
        end
    end)
    pcall(function() widget.Setting2 = sliderPercent end)
    pcall(function() widget.Setting3 = isMuted end)
    pcall(function()
        local s3 = widget.Setting3_widget
        if IsValidObj(s3) and s3.SetIsChecked ~= nil then
            s3:SetIsChecked(isMuted)
        end
    end)
end

local function TryRegisterConfigHooks()
    if configHooksRegistered then return end
    -- O(1) hash lookup, zero GUObjectArray scan
    local cfgClass = StaticFindObject(CONFIG_CLASS_PATH)
    if not IsValidObj(cfgClass) then return end

    configHooksRegistered = true

    local function hookSafe(funcName, cb)
        local ok, err = pcall(function()
            RegisterHook(CONFIG_CLASS_PATH .. ":" .. funcName, cb)
        end)
        if not ok then
            Log("Note: could not hook " .. funcName .. ": " .. tostring(err))
        end
    end

    hookSafe("Construct", function(ctx)
        local w = ctx:get()
        ExecuteWithDelay(50, function()
            ExecuteInGameThread(function()
                pcall(SetupConfigWidgetUI, w)
            end)
        end)
    end)

    local function onWidgetChanged(ctx)
        local w = ctx:get()
        ExecuteWithDelay(30, function()
            ExecuteInGameThread(function()
                pcall(SyncFromConfigWidget, w)
            end)
        end)
    end

    hookSafe("Set_Setting2", onWidgetChanged)
    hookSafe("Setting2_change1", onWidgetChanged)
    hookSafe("Setting2_change2", onWidgetChanged)
    hookSafe("Set_Setting3", onWidgetChanged)
    hookSafe("Setting3_click", onWidgetChanged)

    -- Also handle the case where a widget is already open when hooks first register
    pcall(function()
        local existing = FindFirstOf("QuietMachinesConfig_C")
        if IsValidObj(existing) then
            local fn = existing:GetFullName()
            if string.find(fn, "Default__", 1, true) == nil then
                SetupConfigWidgetUI(existing)
            end
        end
    end)

    Log("Registered event-driven Pause Menu slider hooks")
end

local function StartLowOverheadLoop()
    if loopStarted then return end
    loopStarted = true

    -- Runs once every 4 seconds; O(1) skip for already-applied AkComponents -> near-zero CPU cost
    LoopAsync(4000, function()
        ExecuteInGameThread(function()
            if not configHooksRegistered then
                pcall(TryRegisterConfigHooks)
            end
            if inGameplay then
                pcall(SweepMachineAkComponents, false, false)
            end
        end)
        return false
    end)
end

LoadSavedSettings()

RegisterHook("/Script/Engine.PlayerController:ClientRestart", function(self, NewPawn)
    ResetAppliedCache()
    -- Check whether we're in an actual gameplay world (AstroGameState exists) vs Title Screen
    ExecuteWithDelay(2500, function()
        ExecuteInGameThread(function()
            local gs = FindFirstOf("AstroGameState")
            inGameplay = IsValidObj(gs)
            pcall(TryRegisterConfigHooks)
            if inGameplay then
                pcall(SweepMachineAkComponents, true, true)
            end
        end)
    end)
    StartLowOverheadLoop()
end)

Log(string.format("Loaded QuietMachines UE4SS controller v1.1.0 (volume=%.0f%%, muted=%s)",
    sliderPercent, tostring(isMuted)))
