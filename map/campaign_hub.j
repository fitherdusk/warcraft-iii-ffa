globals
    framehandle apHubTitle = null
    framehandle apHubButtonPanel = null
    integer apHubNonce = 0
    integer apHubTick = 0
    integer apHubLink = 0
    integer apHubNext = 0
    integer apHubResult = 0
    boolean apHubLeaving = false
    integer array apHubOrder
    integer array apHubCleared
    integer array apHubChecks
    framehandle array apHubButton
    string apHubDisplayed = "-"
endglobals

// Chapter names.

function APHubTech takes integer field returns integer
    return GetPlayerTechMaxAllowed(Player(0), field)
endfunction

function APHubRead takes nothing returns boolean
    call SetPlayerTechMaxAllowed(Player(0), 401, 0)
    call Preloader("WC3FFA-campaign.txt")
    return APHubTech(401) == apHubNonce and APHubTech(402) <= apHubTick and APHubTech(402) >= apHubTick - 3 and APHubTech(403) >= 100000 and APHubTech(403) <= 999999
endfunction

function APHubShow takes nothing returns nothing
    local integer position = 1
    local integer stage
    local string label
    local string heading = "Chapter Select"
    call BlzFrameSetVisible(apHubButtonPanel, apHubLink != 0)
    if apHubLink == 0 then
        call BlzFrameSetText(apHubTitle, "Waiting for Archipelago...")
    else
        if apHubNext == 0 then
            set heading = "Campaign Complete"
        endif
        if apHubResult == 1 then
            set heading = heading + " - Victory"
        elseif apHubResult == 2 then
            set heading = heading + " - Defeat"
        endif
        call BlzFrameSetText(apHubTitle, heading)
        loop
            exitwhen position > 4
            set stage = apHubOrder[position]
            set label = APHubName(stage) + "  " + I2S(apHubChecks[stage]) + "/" + I2S(APHubTotal(stage))
            if stage == apHubNext then
                set label = "|cffffd36ePlay  " + label + "|r"
            elseif apHubCleared[stage] == 1 then
                set label = "Replay  " + label
            else
                set label = "|cffaaaaaaLocked  " + label + "|r"
            endif
            call BlzFrameSetText(apHubButton[position], label)
            call BlzFrameSetEnable(apHubButton[position], stage == apHubNext or apHubCleared[stage] == 1)
            set position = position + 1
        endloop
    endif
endfunction

function APHubChoose takes nothing returns nothing
    local integer position = 1
    local integer stage
    local gamecache cache
    local framehandle choice = BlzGetTriggerFrame()
    if apHubLeaving then
        return
    endif
    loop
        exitwhen position > 4 or choice == apHubButton[position]
        set position = position + 1
    endloop
    set choice = null
    set stage = apHubOrder[position]
    if stage > 0 and apHubLink != 0 and APHubRead() and APHubTech(403) == apHubLink and (stage == APHubTech(404) or APHubTech(408 + stage) == 1) then
        set cache = InitGameCache("WC3FFACampaign.w3v")
        call StoreInteger(cache, "campaign", "stage", stage)
        call StoreInteger(cache, "campaign", "link", apHubLink)
        call StoreInteger(cache, "campaign", "bots", APHubTech(417))
        call StoreInteger(cache, "campaign", "tech_locks", IMaxBJ(0, APHubTech(417 + stage)))
        call StoreInteger(cache, "campaign", "tech_owned", IMaxBJ(0, APHubTech(421 + stage)))
        if SaveGameCache(cache) then
            set apHubLeaving = true
            call ChangeLevel("Chapter0" + I2S(stage) + ".w3x", false)
        else
            call DisplayTimedTextToPlayer(Player(0), 0, 0, 10.0, "Could not save the chapter selection.")
        endif
        set cache = null
    endif
endfunction

function APHubCreateMenu takes nothing returns nothing
    local framehandle root = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    local trigger select = CreateTrigger()
    local integer position = 1
    set apHubTitle = BlzCreateFrameByType("TEXT", "APHubTitle", root, "", 0)
    call BlzFrameSetSize(apHubTitle, 0.29, 0.035)
    call BlzFrameSetAbsPoint(apHubTitle, FRAMEPOINT_CENTER, 0.58, 0.445)
    call BlzFrameSetFont(apHubTitle, "Fonts\\FRIZQT__.TTF", 0.018, 0)
    call BlzFrameSetTextAlignment(apHubTitle, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_CENTER)
    set apHubButtonPanel = BlzCreateFrameByType("FRAME", "APHubButtons", root, "", 0)
    loop
        exitwhen position > 4
        set apHubButton[position] = BlzCreateFrame("ScriptDialogButton", apHubButtonPanel, 0, position)
        call BlzFrameSetSize(apHubButton[position], 0.26, 0.042)
        call BlzFrameSetAbsPoint(apHubButton[position], FRAMEPOINT_CENTER, 0.58, 0.434 - 0.048 * I2R(position))
        call BlzTriggerRegisterFrameEvent(select, apHubButton[position], FRAMEEVENT_CONTROL_CLICK)
        set position = position + 1
    endloop
    call TriggerAddAction(select, function APHubChoose)
    call APHubShow()
    set select = null
    set root = null
endfunction

function APHubSync takes nothing returns nothing
    local integer stage = 1
    local string state
    if apHubLeaving then
        return
    endif
    set apHubTick = apHubTick + 1
    if apHubTick == 1 then
        call PanCameraToTimed(-6592.0, 6400.0, 0.0)
        call APHubCreateMenu()
    endif
    call PreloadGenClear()
    call PreloadGenStart()
    call Preload("WC3FFAH " + I2S(apHubNonce) + " " + I2S(apHubTick) + " END")
    call PreloadGenEnd("WC3FFA-hub.txt")
    set apHubLink = 0
    if APHubRead() then
        set apHubLink = APHubTech(403)
        set apHubNext = APHubTech(404)
    endif
    set state = I2S(apHubLink)
    if apHubLink != 0 then
        set state = state + ":" + I2S(apHubNext)
        loop
            exitwhen stage > 4
            set apHubOrder[stage] = APHubTech(404 + stage)
            set apHubCleared[stage] = APHubTech(408 + stage)
            set apHubChecks[stage] = APHubTech(412 + stage)
            set state = state + ":" + I2S(apHubOrder[stage]) + ":" + I2S(apHubCleared[stage]) + ":" + I2S(apHubChecks[stage])
            set stage = stage + 1
        endloop
    endif
    if state != apHubDisplayed then
        set apHubDisplayed = state
        call APHubShow()
    endif
endfunction

function main takes nothing returns nothing
    local gamecache cache = InitGameCache("WC3FFACampaign.w3v")
    local player neutral = Player(PLAYER_NEUTRAL_PASSIVE)
    call InitBlizzard()
    call FogEnable(false)
    call FogMaskEnable(false)
    call SetCameraPosition(-6592.0, 6400.0)
    call SetCameraField(CAMERA_FIELD_TARGET_DISTANCE, 2000.0, 0.0)
    call SetFloatGameState(GAME_STATE_TIME_OF_DAY, 12.0)
    call SuspendTimeOfDay(true)
    call CreateUnit(neutral, 'unpl', -7060.0, 6620.0, 270.0)
    call CreateUnit(neutral, 'htow', -6300.0, 6780.0, 270.0)
    call CreateUnit(neutral, 'ogre', -7050.0, 6090.0, 270.0)
    call CreateUnit(neutral, 'etol', -6200.0, 6030.0, 270.0)
    set neutral = null
    set apHubResult = GetStoredInteger(cache, "campaign", "result")
    call FlushStoredMission(cache, "campaign")
    call SaveGameCache(cache)
    set cache = null
    set apHubNonce = GetRandomInt(1, 1000000000)
    call TimerStart(CreateTimer(), 1.0, true, function APHubSync)
endfunction

function config takes nothing returns nothing
    call SetMapName("FFA Chapter Select")
    call SetMapDescription("Choose an Archipelago FFA chapter.")
    call SetPlayers(1)
    call SetTeams(1)
    call SetGamePlacement(MAP_PLACEMENT_USE_MAP_SETTINGS)
    call DefineStartLocation(0, -6592.0, 6400.0)
    call SetPlayerStartLocation(Player(0), 0)
    call SetPlayerColor(Player(0), PLAYER_COLOR_RED)
    call SetPlayerRacePreference(Player(0), RACE_PREF_HUMAN)
    call SetPlayerRaceSelectable(Player(0), false)
    call SetPlayerController(Player(0), MAP_CONTROL_USER)
    call SetPlayerSlotAvailable(Player(0), MAP_CONTROL_USER)
endfunction
