function APSpawnRace takes nothing returns nothing
    local player human = Player(0)
    local group units = CreateGroup()
    local integer start = GetPlayerStartLocation(human)
    local location base = GetStartLocationLoc(start)
    local unit target
    local string name

    // Kill possessed mines first so the neutral gold mine underneath is released.
    call GroupEnumUnitsOfPlayer(units, human, null)
    loop
        set target = FirstOfGroup(units)
        exitwhen target == null
        call GroupRemoveUnit(units, target)
        if GetUnitTypeId(target) == 'ugol' or GetUnitTypeId(target) == 'egol' then
            call KillUnit(target)
        endif
    endloop

    // Remove the rest without firing melee defeat while the new base is being placed.
    call GroupEnumUnitsOfPlayer(units, human, null)
    loop
        set target = FirstOfGroup(units)
        exitwhen target == null
        call GroupRemoveUnit(units, target)
        call RemoveUnit(target)
    endloop

    if apRace == 1 then
        call MeleeStartingUnitsHuman(human, base, false, true, false)
        set name = "Human"
    elseif apRace == 2 then
        call MeleeStartingUnitsOrc(human, base, false, true, false)
        set name = "Orc"
    elseif apRace == 3 then
        call MeleeStartingUnitsUndead(human, base, false, true, false)
        set name = "Undead"
    else
        call MeleeStartingUnitsNightElf(human, base, false, true, false)
        set name = "Night Elf"
    endif
    call APMessage("Race Reset Trap: new match as " + name + ".")
    call DestroyGroup(units)
    call RemoveLocation(base)
    set units = null
    set base = null
    set human = null
endfunction

function APRestoreRace takes nothing returns nothing
    local gamecache cache = InitGameCache("WC3FFA.w3v")
    local integer nextRace = GetStoredInteger(cache, "restart", "race")
    if nextRace >= 1 and nextRace <= 4 and GetStoredInteger(cache, "restart", "players") == GetPlayers() and GetStoredInteger(cache, "restart", "stage") == apStage then
        set apRace = nextRace
        set apLink = GetStoredInteger(cache, "restart", "link")
        set apTrapAck = GetStoredInteger(cache, "restart", "trap")
        call FlushStoredMission(cache, "restart")
        call SaveGameCache(cache)
        call APSpawnRace()
    endif
    set cache = null
endfunction

function APRestartForRace takes integer sequence returns nothing
    local gamecache cache = InitGameCache("WC3FFA.w3v")
    local integer nextRace = ModuloInteger(apRace - 1 + GetRandomInt(1, 3), 4) + 1
    if apStage > 0 then
        set nextRace = apRace
    endif
    call StoreInteger(cache, "restart", "race", nextRace)
    call StoreInteger(cache, "restart", "players", GetPlayers())
    call StoreInteger(cache, "restart", "stage", apStage)
    call StoreInteger(cache, "restart", "link", apLink)
    call StoreInteger(cache, "restart", "trap", sequence)
    if SaveGameCache(cache) then
        set apTrapAck = sequence
        set apRestarting = true
        call APWriteStatus()
        call RestartGame(false)
    else
        call FlushStoredMission(cache, "restart")
        call APMessage("Race Reset Trap requires a single-player profile that can save the game cache.")
    endif
    set cache = null
endfunction

function APDemolishBuildings takes nothing returns nothing
    local player human = Player(0)
    local group units = CreateGroup()
    local unit target
    local integer kind
    local integer destroyed = 0
    call GroupEnumUnitsOfPlayer(units, human, null)
    loop
        exitwhen destroyed == 2 or GetPlayerStructureCount(human, true) <= 1
        set target = FirstOfGroup(units)
        exitwhen target == null
        call GroupRemoveUnit(units, target)
        set kind = GetUnitTypeId(target)
        if GetWidgetLife(target) > 0.405 and IsUnitType(target, UNIT_TYPE_STRUCTURE) and not APIsTownHall(kind) and kind != 'ugol' and kind != 'egol' and kind != 'ngol' then
            call KillUnit(target)
            set destroyed = destroyed + 1
        endif
    endloop
    call APMessage("Base Demolition Trap: " + I2S(destroyed) + " building(s) destroyed.")
    call DestroyGroup(units)
    set target = null
    set units = null
    set human = null
endfunction

function APKillTargets takes integer kind, boolean fromDeathLink returns nothing
    local group units = CreateGroup()
    local unit target
    local unit hero = null
    local integer level = 0
    call GroupEnumUnitsOfPlayer(units, Player(0), null)
    loop
        set target = FirstOfGroup(units)
        exitwhen target == null
        call GroupRemoveUnit(units, target)
        if GetWidgetLife(target) > 0.405 then
            if kind == 2 and target != apCaravan and not IsUnitType(target, UNIT_TYPE_STRUCTURE) and not IsUnitType(target, UNIT_TYPE_PEON) and not IsUnitType(target, UNIT_TYPE_HERO) then
                call KillUnit(target)
            elseif kind == 3 and IsUnitType(target, UNIT_TYPE_HERO) and GetHeroLevel(target) > level then
                set hero = target
                set level = GetHeroLevel(target)
            endif
        endif
    endloop
    if hero != null then
        if fromDeathLink then
            set apDeathLinkVictim = hero
        endif
        call KillUnit(hero)
    endif
    call DestroyGroup(units)
    set units = null
    set hero = null
endfunction

function APApplyTrap takes string message returns nothing
    local integer link = S2I(SubString(message, 3, 9))
    local integer sequence = S2I(SubString(message, 9, 15))
    local integer kind = S2I(SubString(message, 15, StringLength(message)))
    local string prefix = SubString(message, 0, 3)
    if apLink == 0 or link != apLink or sequence <= apTrapAck or not APMatchActive() then
        return
    endif
    if prefix == "884" and (StringLength(message) != 16 or kind < 1 or kind > 4) then
        return
    endif
    if prefix == "886" and (StringLength(message) != 17 or kind < 5 or kind > 12) then
        return
    endif
    if prefix != "884" and prefix != "886" then
        return
    endif
    if kind == 4 then
        call APRestartForRace(sequence)
        return
    endif
    set apTrapAck = sequence
    // Record the receipt before applying the effect.
    call APWriteStatus()
    if kind == 2 then
        call APMessage("Trap: your army was wiped out.")
    elseif kind == 3 then
        call APMessage("Trap: your highest-level living hero dies if you have one.")
    endif
    if kind == 1 then
        call APDemolishBuildings()
    elseif kind <= 3 then
        call APKillTargets(kind, false)
    elseif kind <= 9 then
        call APQueueRaid(kind - 4)
    elseif kind == 10 then
        call APStartFog()
    else
        call APTeleportArmy(kind == 12)
    endif
    call APWriteStatus()
endfunction

function APReceiveTrap takes nothing returns nothing
    call APApplyTrap(GetEventPlayerChatString())
endfunction

function APApplyDeathLink takes string message returns nothing
    local integer link = S2I(SubString(message, 3, 9))
    local integer sequence = S2I(SubString(message, 9, 15))
    if StringLength(message) != 15 or apLink == 0 or link != apLink or sequence <= apDeathLinkAck or not APMatchActive() then
        return
    endif
    set apDeathLinkAck = sequence
    call APKillTargets(3, true)
    call APMessage("DeathLink: your highest-level living hero dies if you have one.")
    call APWriteStatus()
endfunction

function APReceiveDeathLink takes nothing returns nothing
    call APApplyDeathLink(GetEventPlayerChatString())
endfunction

function APTrapInit takes nothing returns nothing
    local trigger registration = CreateTrigger()
    local race startingRace = GetPlayerRace(Player(0))
    if apRace == 0 then
        if startingRace == RACE_HUMAN then
            set apRace = 1
        elseif startingRace == RACE_ORC then
            set apRace = 2
        elseif startingRace == RACE_UNDEAD then
            set apRace = 3
        else
            set apRace = 4
        endif
    endif
    call TriggerRegisterPlayerChatEvent(registration, Player(0), "884", false)
    call TriggerRegisterPlayerChatEvent(registration, Player(0), "886", false)
    call TriggerAddAction(registration, function APReceiveTrap)
    set registration = CreateTrigger()
    call TriggerRegisterPlayerChatEvent(registration, Player(0), "885", false)
    call TriggerAddAction(registration, function APReceiveDeathLink)
    set apFogTimer = CreateTimer()
    set apFogCaptureTimer = CreateTimer()
    set apRaidUnits = CreateGroup()
    set apRaidTimer = CreateTimer()
    set apFieldEvent = GetRandomInt(1, 2)
    set apNextFieldEvent = GetRandomInt(105, 135)
    call TimerStart(apRaidTimer, 2.0, true, function APRaidUpdate)
    set registration = null
endfunction
