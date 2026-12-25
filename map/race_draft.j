// Draft globals.

function DraftStandardRace takes race value returns integer
    if value == RACE_HUMAN then
        return 1
    elseif value == RACE_ORC then
        return 2
    elseif value == RACE_UNDEAD then
        return 3
    elseif value == RACE_NIGHTELF then
        return 4
    endif
    return GetRandomInt(1, 4)
endfunction

function DraftSpawnCustom takes player owner, location home, integer choice returns nothing
    local unit mine = MeleeFindNearestMine(home, 2200.0)
    local location landing
    local location minePosition = null
    local integer index = 0
    local real angle
    call CreateUnitAtLoc(owner, draftHall[choice], home, bj_UNIT_FACING)
    if mine != null then
        set minePosition = GetUnitLoc(mine)
        set landing = MeleeGetProjectedLoc(home, minePosition, 250.0, 0.0)
        call RemoveLocation(minePosition)
    else
        set landing = OffsetLocation(home, 0.0, -250.0)
    endif
    loop
        exitwhen index == 5
        set angle = I2R(index) * 1.257
        call CreateUnit(owner, draftWorker[choice], GetLocationX(landing) + 72.0 * Cos(angle), GetLocationY(landing) + 72.0 * Sin(angle), bj_UNIT_FACING)
        set index = index + 1
    endloop
    call SetPlayerTechMaxAllowed(owner, draftHero[choice], 1)
    call SetPlayerState(owner, PLAYER_STATE_RESOURCE_HERO_TOKENS, bj_MELEE_STARTING_HERO_TOKENS)
    call SetCameraQuickPositionForPlayer(owner, GetLocationX(home), GetLocationY(home))
    call RemoveLocation(landing)
    set landing = null
    set minePosition = null
    set mine = null
endfunction

function DraftSpawn takes player owner, integer choice returns nothing
    local location home = GetStartLocationLoc(GetPlayerStartLocation(owner))
    if choice == 1 then
        call MeleeStartingUnitsHuman(owner, home, true, true, true)
    elseif choice == 2 then
        call MeleeStartingUnitsOrc(owner, home, true, true, true)
    elseif choice == 3 then
        call MeleeStartingUnitsUndead(owner, home, true, true, true)
    elseif choice == 4 then
        call MeleeStartingUnitsNightElf(owner, home, true, true, true)
    else
        call DraftSpawnCustom(owner, home, choice)
    endif
    call RemoveLocation(home)
    set home = null
endfunction

function DraftStartComputers takes nothing returns nothing
    local integer slot = 0
    local player owner
    local integer choice
    loop
        exitwhen slot == 8
        set owner = Player(slot)
        if draftAlive[slot] and GetPlayerController(owner) == MAP_CONTROL_COMPUTER then
            set choice = draftPick[slot]
            if choice == 1 then
                call StartMeleeAI(owner, "human.ai")
            elseif choice == 2 then
                call StartMeleeAI(owner, "orc.ai")
            elseif choice == 3 then
                call StartMeleeAI(owner, "undead.ai")
                call RecycleGuardPosition(bj_ghoul[slot])
            else
                call StartMeleeAI(owner, "elf.ai")
            endif
        endif
        set slot = slot + 1
    endloop
    set owner = null
endfunction

function DraftCheckVictory takes nothing returns nothing
    local integer slot = 0
    local integer survivors = 0
    local player owner
    local player last = null
    loop
        exitwhen slot == 8
        if draftAlive[slot] then
            set owner = Player(slot)
            if GetPlayerSlotState(owner) != PLAYER_SLOT_STATE_PLAYING or GetPlayerStructureCount(owner, true) == 0 then
                set draftAlive[slot] = false
                call MakeUnitsPassiveForTeam(owner)
                if GetPlayerSlotState(owner) == PLAYER_SLOT_STATE_PLAYING then
                    call MeleeDoDefeat(owner)
                endif
            else
                set survivors = survivors + 1
                set last = owner
            endif
        endif
        set slot = slot + 1
    endloop
    if survivors == 0 or (survivors == 1 and draftParticipants > 1) then
        call DestroyTimer(GetExpiredTimer())
        if last != null then
            call CustomVictoryBJ(last, true, true)
        endif
    endif
    set last = null
    set owner = null
endfunction

function DraftStart takes nothing returns nothing
    local integer slot = 0
    local integer choice
    local player owner
    if draftStarted then
        return
    endif
    set draftStarted = true
    call PauseTimer(draftClock)
    call DestroyTimerDialog(draftClockWindow)
    call MeleeStartingHeroLimit()
    call MeleeGrantHeroItems()
    call MeleeStartingResources()
    loop
        exitwhen slot == 8
        set owner = Player(slot)
        call DialogDisplay(owner, draftDialog, false)
        if GetPlayerSlotState(owner) == PLAYER_SLOT_STATE_PLAYING then
            set choice = draftPick[slot]
            if GetPlayerController(owner) == MAP_CONTROL_COMPUTER then
                set choice = DraftStandardRace(GetPlayerRace(owner))
            elseif choice == 0 then
                set choice = GetRandomInt(1, 8)
            endif
            set draftPick[slot] = choice
            set draftAlive[slot] = true
            set draftParticipants = draftParticipants + 1
            call DraftSpawn(owner, choice)
            call DisplayTimedTextToPlayer(owner, 0.0, 0.0, 8.0, "You are playing: " + draftName[choice])
        endif
        set slot = slot + 1
    endloop
    call DraftStartComputers()
    call TimerStart(CreateTimer(), 1.0, true, function DraftCheckVictory)
    set owner = null
endfunction

function DraftAllReady takes nothing returns boolean
    local integer slot = 0
    loop
        exitwhen slot == 8
        if GetPlayerSlotState(Player(slot)) == PLAYER_SLOT_STATE_PLAYING and GetPlayerController(Player(slot)) == MAP_CONTROL_USER and draftPick[slot] == 0 then
            return false
        endif
        set slot = slot + 1
    endloop
    return true
endfunction

function DraftChoose takes nothing returns nothing
    local player owner = GetTriggerPlayer()
    local integer slot = GetPlayerId(owner)
    local button clicked = GetClickedButton()
    local integer choice = 1
    if not draftStarted and slot < 8 and draftPick[slot] == 0 then
        loop
            exitwhen choice > 8 or clicked == draftButton[choice]
            set choice = choice + 1
        endloop
        if choice <= 8 then
            set draftPick[slot] = choice
            call DialogDisplay(owner, draftDialog, false)
            call DisplayTimedTextToPlayer(owner, 0.0, 0.0, 8.0, "Selected: " + draftName[choice] + ". Waiting for the other players.")
            if DraftAllReady() then
                call DraftStart()
            endif
        endif
    endif
    set clicked = null
    set owner = null
endfunction

// Race definitions.

function DraftOpen takes nothing returns nothing
    local trigger choose = CreateTrigger()
    local integer index = 1
    local player owner
    call DestroyTimer(GetExpiredTimer())
    call DraftDefineRaces()
    set draftDialog = DialogCreate()
    call DialogSetMessage(draftDialog, "Choose your race (30 seconds)")
    loop
        exitwhen index > 8
        set draftButton[index] = DialogAddButton(draftDialog, draftName[index], 48 + index)
        set index = index + 1
    endloop
    call TriggerRegisterDialogEvent(choose, draftDialog)
    call TriggerAddAction(choose, function DraftChoose)
    set draftClock = CreateTimer()
    set draftClockWindow = CreateTimerDialog(draftClock)
    call TimerDialogSetTitle(draftClockWindow, "Race selection")
    call TimerStart(draftClock, 30.0, false, function DraftStart)
    call TimerDialogDisplay(draftClockWindow, true)
    set index = 0
    loop
        exitwhen index == 8
        set owner = Player(index)
        if GetPlayerSlotState(owner) == PLAYER_SLOT_STATE_PLAYING and GetPlayerController(owner) == MAP_CONTROL_USER then
            call DialogDisplay(owner, draftDialog, true)
        endif
        set index = index + 1
    endloop
    if DraftAllReady() then
        call DraftStart()
    endif
    set owner = null
    set choose = null
endfunction
