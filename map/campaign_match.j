function APCampaignReturn takes nothing returns nothing
    call DestroyTimer(GetExpiredTimer())
    call ChangeLevel("CampaignHub.w3x", false)
endfunction

function APCampaignFinish takes boolean won returns nothing
    local gamecache cache
    if apResult != 0 or apRestarting then
        return
    endif
    call APHeartbeat()
    if won then
        call APOnVictory()
        if apResult == 0 then
            return
        endif
        call APMessage("Victory. Returning to Chapter Select...")
    else
        call APOnDefeat()
        call APMessage("Defeat. Returning to Chapter Select...")
    endif
    set cache = InitGameCache("WC3FFACampaign.w3v")
    call StoreInteger(cache, "campaign", "result", apResult)
    call SaveGameCache(cache)
    set cache = null
    call TimerStart(CreateTimer(), 3.0, false, function APCampaignReturn)
endfunction

function APCampaignPoll takes nothing returns nothing
    local integer index = 1
    local integer remaining = 0
    local player opponent
    if apResult != 0 or apRestarting then
        return
    endif
    if GetPlayerStructureCount(Player(0), true) == 0 then
        call APCampaignFinish(false)
        return
    endif
    loop
        exitwhen index >= 8
        set opponent = Player(index)
        if not bj_meleeDefeated[index] then
            if GetPlayerSlotState(opponent) != PLAYER_SLOT_STATE_PLAYING or GetPlayerStructureCount(opponent, true) == 0 then
                call MakeUnitsPassiveForTeam(opponent)
                call MeleeDoDefeat(opponent)
            else
                set remaining = remaining + 1
            endif
        endif
        set index = index + 1
    endloop
    set opponent = null
    if remaining == 0 then
        call APCampaignFinish(true)
    else
        call MeleeCheckForCrippledPlayers()
    endif
endfunction

function APCampaignInit takes nothing returns nothing
    local gamecache cache = InitGameCache("WC3FFACampaign.w3v")
    local integer index = 0
    local player participant
    if apLink == 0 and GetStoredInteger(cache, "campaign", "stage") == apStage then
        set apLink = GetStoredInteger(cache, "campaign", "link")
    endif
    if apLink != 0 and GetStoredInteger(cache, "campaign", "stage") == apStage and GetStoredInteger(cache, "campaign", "link") == apLink then
        call APSetTechMasks(GetStoredInteger(cache, "campaign", "tech_locks"), GetStoredInteger(cache, "campaign", "tech_owned"))
    endif
    set cache = null
    loop
        exitwhen index >= bj_MAX_PLAYERS
        set participant = Player(index)
        set bj_meleeDefeated[index] = index >= 8 or GetPlayerSlotState(participant) != PLAYER_SLOT_STATE_PLAYING
        if not bj_meleeDefeated[index] then
            set bj_crippledTimer[index] = CreateTimer()
            set bj_crippledTimerWindows[index] = CreateTimerDialog(bj_crippledTimer[index])
            call TimerDialogSetTitle(bj_crippledTimerWindows[index], MeleeGetCrippledTimerMessage(participant))
        endif
        set index = index + 1
    endloop
    set participant = null
    call APWriteStatus()
    call TimerStart(CreateTimer(), 1.0, true, function APCampaignPoll)
endfunction
