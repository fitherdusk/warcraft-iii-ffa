function APNagaStart takes nothing returns nothing
    local player human = Player(0)
    local integer start = GetPlayerStartLocation(human)
    local real x = GetStartLocationX(start)
    local real y = GetStartLocationY(start)
    local group starting = CreateGroup()
    local unit existing
    local integer worker = 0

    call GroupEnumUnitsOfPlayer(starting, human, null)
    loop
        set existing = FirstOfGroup(starting)
        exitwhen existing == null
        call GroupRemoveUnit(starting, existing)
        call RemoveUnit(existing)
    endloop
    call DestroyGroup(starting)
    set starting = null

    call CreateUnit(human, 'nntt', x, y, bj_UNIT_FACING)
    loop
        exitwhen worker >= 5
        call CreateUnit(human, 'nmpe', x + 240.0 * Cos(1.257 * I2R(worker)), y + 240.0 * Sin(1.257 * I2R(worker)), bj_UNIT_FACING)
        set worker = worker + 1
    endloop
    call SetPlayerTechMaxAllowed(human, 'Hvsh', 1)
    call SetCameraPosition(x, y)
    set human = null
endfunction

function APNagaWatchTemple takes nothing returns nothing
    local unit temple
    if bj_meleeGameOver or bj_meleeDefeated[0] or bj_finishSoonAllExposed then
        return
    endif
    set temple = APFindBase(Player(0))
    if temple != null and GetUnitTypeId(temple) == 'nntt' then
        if apNagaTempleLost then
            call PauseTimer(bj_crippledTimer[0])
            call TimerDialogDisplay(bj_crippledTimerWindows[0], false)
            if bj_playerIsExposed[0] then
                call MeleeExposePlayer(Player(0), false)
            endif
        endif
        // The stock test only recognizes town halls from the four melee races.
        set bj_playerIsCrippled[0] = true
        set apNagaTempleLost = false
    elseif not apNagaTempleLost then
        set bj_playerIsCrippled[0] = false
        set apNagaTempleLost = true
        call MeleeCheckForCrippledPlayers()
    endif
    set temple = null
endfunction

function APNagaMeleeInit takes nothing returns nothing
    call TimerDialogSetTitle(bj_crippledTimerWindows[0], "Rebuild the Temple of Tides")
    call APNagaWatchTemple()
    call TimerStart(CreateTimer(), 1.0, true, function APNagaWatchTemple)
endfunction
