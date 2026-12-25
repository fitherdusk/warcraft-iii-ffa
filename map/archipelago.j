function APMessage takes string message returns nothing
    call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 18.0, "Archipelago: " + message)
endfunction

function APMatchActive takes nothing returns boolean
    return apResult == 0 and not apRestarting and not bj_meleeDefeated[0] and not bj_meleeVictoried[0] and GetPlayerSlotState(Player(0)) == PLAYER_SLOT_STATE_PLAYING
endfunction

function APWriteStatus takes nothing returns nothing
    local integer index = 1
    local string line = "WC3FFA7 " + I2S(apLink) + " " + I2S(apTrapAck)
    local string checks = "WC3FFAC " + I2S(apLink) + " " + I2S(apMatchId)
    if apLink == 0 then
        return
    endif
    if APMatchActive() then
        set line = line + " 1"
    else
        set line = line + " 0"
    endif
    set line = line + " " + I2S(apMatchId) + " " + I2S(apHeroDeaths) + " " + I2S(apDeathLinkAck) + " R" + I2S(apRewardMask)
    set line = line + " C" + I2S(apStage) + " F" + I2S(apResult) + " S" + I2S(apSupplyAck) + " N" + I2S(apNoticeAck)
    loop
        exitwhen index > 209
        if apChecks[index] then
            set checks = checks + " " + I2S(index)
        endif
        set index = index + 1
    endloop
    call PreloadGenClear()
    call PreloadGenStart()
    call Preload(line + " END")
    call Preload(checks + " END")
    call PreloadGenEnd("WC3FFA-status.txt")
endfunction

// Trap handlers.

// Faction allies.

// Tech unlocks.

// Stage checks.

function APCheck takes integer index returns nothing
    if not apChecks[index] and APStageCheck(index) then
        set apChecks[index] = true
    endif
endfunction

// Army checks.

function APHeartbeat takes nothing returns nothing
    local integer supply
    if not APMatchActive() then
        return
    endif
    if apStage > 0 then
        set supply = GetPlayerState(Player(0), PLAYER_STATE_RESOURCE_FOOD_USED)
        if supply >= 30 then
            call APCheck(19)
        endif
        if supply >= 40 then
            call APCheck(18)
        endif
        if supply >= 45 then
            call APCheck(73)
        endif
        if supply >= 55 then
            call APCheck(21)
        endif
        if GetPlayerState(Player(0), PLAYER_STATE_RESOURCE_GOLD) >= 900 then
            call APCheck(27)
        endif
        if GetPlayerState(Player(0), PLAYER_STATE_RESOURCE_LUMBER) >= 500 then
            call APCheck(28)
        endif
        call APArmyChecks()
    endif
    call APCheckFactionAlly()
    call APWriteStatus()
endfunction

function APOnHero takes nothing returns nothing
    local unit hero = GetTrainedUnit()
    if GetTriggerEventId() == EVENT_PLAYER_UNIT_SELL then
        set hero = GetSoldUnit()
    endif
    if hero != null and GetOwningPlayer(hero) == Player(0) and IsUnitType(hero, UNIT_TYPE_HERO) then
        call APCheck(1)
    elseif hero != null and GetTriggerEventId() == EVENT_PLAYER_UNIT_TRAIN_FINISH and IsUnitType(hero, UNIT_TYPE_PEON) then
        call APCheck(11)
    endif
    set hero = null
endfunction

function APOnBuild takes nothing returns nothing
    local unit building = GetConstructedStructure()
    local integer kind = GetUnitTypeId(building)
    local integer start = GetPlayerStartLocation(Player(0))
    local real dx = GetUnitX(building) - GetStartLocationX(start)
    local real dy = GetUnitY(building) - GetStartLocationY(start)
    if kind == 'hvlt' or kind == 'ovln' or kind == 'utom' or kind == 'eden' then
        call APCheck(2)
    elseif kind == 'halt' or kind == 'oalt' or kind == 'uaod' or kind == 'eate' then
        call APCheck(7)
    elseif kind == 'hbar' or kind == 'obar' or kind == 'usep' or kind == 'eaom' then
        call APCheck(12)
    elseif kind == 'htow' or kind == 'ogre' or kind == 'unpl' or kind == 'etol' then
        if dx * dx + dy * dy >= 1200.0 * 1200.0 then
            call APCheck(3)
        endif
    endif
    set building = null
endfunction

function APOnSupply takes nothing returns nothing
    call APCheck(13)
endfunction

function APOnEarlySupply takes nothing returns nothing
    call APCheck(16)
endfunction

function APOn45Supply takes nothing returns nothing
    // Each campaign chapter accepts only its own objective.
    if not apChecks[73] and not apChecks[143] then
        call APCheck(73)
        call APCheck(143)
        call APWriteStatus()
    endif
endfunction

function APOnHeroLevel takes nothing returns nothing
    local integer level = GetHeroLevel(GetLevelingUnit())
    if level >= 2 then
        call APCheck(15)
    endif
    if level >= 3 then
        call APCheck(8)
    endif
    if level >= 4 then
        call APCheck(23)
    endif
    if level >= 5 then
        call APCheck(24)
    endif
endfunction

function APOnHeroDeath takes nothing returns nothing
    local unit hero = GetDyingUnit()
    if hero == apDeathLinkVictim then
        set apDeathLinkVictim = null
    elseif apLink != 0 and APMatchActive() and IsUnitType(hero, UNIT_TYPE_HERO) then
        set apHeroDeaths = apHeroDeaths + 1
        call APWriteStatus()
    endif
    set hero = null
endfunction

function APOnEnemyDeath takes nothing returns nothing
    local unit killer = GetKillingUnit()
    if killer == null or GetOwningPlayer(killer) != Player(0) then
        set killer = null
        return
    endif
    if GetTriggerPlayer() == Player(PLAYER_NEUTRAL_AGGRESSIVE) then
        if not IsUnitInGroup(GetDyingUnit(), apRaidUnits) then
            call APCheck(9)
            set apCreepsDefeated = apCreepsDefeated + 1
            if apCreepsDefeated >= 5 then
                call APCheck(17)
            endif
            if apCreepsDefeated >= 12 then
                call APCheck(25)
            endif
            if apCreepsDefeated >= 25 then
                call APCheck(26)
            endif
        endif
    elseif IsUnitType(GetDyingUnit(), UNIT_TYPE_STRUCTURE) then
        call APCheck(10)
        set apBuildingsDestroyed = apBuildingsDestroyed + 1
        if apBuildingsDestroyed >= 3 then
            call APCheck(14)
        endif
        if apBuildingsDestroyed >= 5 then
            call APCheck(20)
        endif
    endif
    set killer = null
endfunction

function APOnUpgrade takes nothing returns nothing
    local integer kind = GetUnitTypeId(GetTriggerUnit())
    if kind == 'hkee' or kind == 'ostr' or kind == 'unp1' or kind == 'etoa' then
        call APCheck(4)
    elseif kind == 'hcas' or kind == 'ofrt' or kind == 'unp2' or kind == 'etoe' then
        call APCheck(5)
    endif
endfunction

function APOnVictory takes nothing returns nothing
    if apResult == 0 and not IsNoVictoryCheat() then
        set apResult = 1
        call APCheck(6)
        call APWriteStatus()
    endif
endfunction

function APOnDefeat takes nothing returns nothing
    if apResult == 0 and not apRestarting then
        set apResult = 2
        call APWriteStatus()
    endif
endfunction

function APPollVictory takes nothing returns nothing
    if bj_meleeVictoried[0] then
        call APOnVictory()
        call DestroyTimer(GetExpiredTimer())
    elseif bj_meleeDefeated[0] then
        call APOnDefeat()
        call DestroyTimer(GetExpiredTimer())
    endif
endfunction

function APGrantArtifact takes integer kind returns boolean
    local group units = CreateGroup()
    local unit target
    local unit hero = null
    local unit base
    local location drop
    local item artifact
    local integer start = GetPlayerStartLocation(Player(0))
    local integer slot = 0
    local integer level = 0
    local real x = GetStartLocationX(start)
    local real y = GetStartLocationY(start)
    local boolean granted = false
    call GroupEnumUnitsOfPlayer(units, Player(0), null)
    loop
        set target = FirstOfGroup(units)
        exitwhen target == null
        call GroupRemoveUnit(units, target)
        if IsUnitType(target, UNIT_TYPE_HERO) and not IsUnitIllusion(target) and not IsUnitLoaded(target) and GetWidgetLife(target) > 0.405 and GetHeroLevel(target) > level then
            set hero = target
            set level = GetHeroLevel(target)
        endif
    endloop
    call DestroyGroup(units)
    set units = null
    if hero != null then
        loop
            exitwhen slot >= UnitInventorySize(hero) or granted
            if UnitItemInSlot(hero, slot) == null then
                set granted = UnitAddItemToSlotById(hero, kind, slot)
            endif
            set slot = slot + 1
        endloop
        set hero = null
        if granted then
            call APMessage(GetObjectName(kind) + " delivered to your hero.")
            return true
        endif
    endif
    set base = APFindBase(Player(0))
    if base != null then
        set x = GetUnitX(base)
        set y = GetUnitY(base)
    endif
    set drop = APLanding(x, y, 290.0)
    set artifact = CreateItem(kind, GetLocationX(drop), GetLocationY(drop))
    call RemoveLocation(drop)
    set granted = artifact != null
    if granted then
        call APMessage(GetItemName(artifact) + " dropped near your base.")
        call PingMinimap(GetItemX(artifact), GetItemY(artifact), 5.0)
    endif
    set drop = null
    set base = null
    set artifact = null
    return granted
endfunction

function APGrantResources takes integer index returns nothing
    local player human = Player(0)
    local integer gold = 0
    local integer lumber = 0
    if index == 1 then
        set gold = 125
    elseif index == 2 then
        set lumber = 90
    elseif index == 3 then
        set gold = 90
        set lumber = 50
    elseif index == 4 then
        set gold = 180
    elseif index == 5 then
        set lumber = 120
    else
        set gold = 150
        set lumber = 65
    endif
    call SetPlayerState(human, PLAYER_STATE_RESOURCE_GOLD, GetPlayerState(human, PLAYER_STATE_RESOURCE_GOLD) + gold)
    call SetPlayerState(human, PLAYER_STATE_RESOURCE_LUMBER, GetPlayerState(human, PLAYER_STATE_RESOURCE_LUMBER) + lumber)
    call APMessage("Reward " + I2S(index) + ": +" + I2S(gold) + " gold, +" + I2S(lumber) + " lumber.")
    set human = null
endfunction

function APApplyReward takes string message returns nothing
    local integer index = S2I(SubString(message, 9, 11))
    local integer bit = 1
    local integer position = 1
    local boolean granted = true
    if apLink == 0 or not APMatchActive() or index < 1 or index > 9 then
        return
    endif
    if message != "887" + I2S(apLink) + "0" + I2S(index) or apRewarded[index] then
        return
    endif
    if index <= 6 then
        call APGrantResources(index)
    elseif index == 7 then
        set granted = APGrantArtifact('rde1')
    elseif index == 8 then
        set granted = APGrantArtifact('mcou')
    else
        set granted = APGrantArtifact('ckng')
    endif
    if granted then
        loop
            exitwhen position == index
            set bit = bit * 2
            set position = position + 1
        endloop
        set apRewarded[index] = true
        set apRewardMask = apRewardMask + bit
        call APWriteStatus()
    endif
endfunction

function APReceiveReward takes nothing returns nothing
    call APApplyReward(GetEventPlayerChatString())
endfunction

function APApplySupplies takes string message returns nothing
    local integer total = S2I(SubString(message, 9, 12))
    local integer baseline = S2I(SubString(message, 12, 15))
    local integer granted
    if apStage == 0 or apLink == 0 or not APMatchActive() or StringLength(message) != 15 or SubString(message, 0, 9) != "888" + I2S(apLink) then
        return
    endif
    if baseline < 0 or total <= baseline or total <= apSupplyAck then
        return
    endif
    set granted = total - IMaxBJ(apSupplyAck, baseline)
    set apSupplyAck = total
    call SetPlayerState(Player(0), PLAYER_STATE_RESOURCE_GOLD, GetPlayerState(Player(0), PLAYER_STATE_RESOURCE_GOLD) + 12 * granted)
    call SetPlayerState(Player(0), PLAYER_STATE_RESOURCE_LUMBER, GetPlayerState(Player(0), PLAYER_STATE_RESOURCE_LUMBER) + 5 * granted)
    call APMessage("Small Supplies: +" + I2S(12 * granted) + " gold, +" + I2S(5 * granted) + " lumber.")
    call APWriteStatus()
endfunction

function APReceiveSupplies takes nothing returns nothing
    call APApplySupplies(GetEventPlayerChatString())
endfunction

function APReadPacket takes string filename returns string
    local player human = Player(0)
    local string name = GetPlayerName(human)
    local string message = null
    call SetPlayerTechMaxAllowed(human, 451, 0)
    call Preloader(filename)
    if GetPlayerTechMaxAllowed(human, 451) == apLink and GetPlayerTechMaxAllowed(human, 452) == apMatchId then
        set message = GetPlayerName(human)
    endif
    call SetPlayerName(human, name)
    set human = null
    return message
endfunction

function APPollMailbox takes nothing returns nothing
    local string message
    local string prefix
    local integer packet
    if apLink == 0 or not APMatchActive() then
        return
    endif
    call APPollTech()
    set message = APReadPacket("WC3FFA-notice.txt")
    set packet = GetPlayerTechMaxAllowed(Player(0), 453)
    if message != null and packet > apNoticeAck then
        set apNoticeAck = packet
        call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 5.0, "|cffffd36eArchipelago|r  " + message)
        call APWriteStatus()
    endif
    set message = APReadPacket("WC3FFA-command.txt")
    set packet = GetPlayerTechMaxAllowed(Player(0), 453)
    if message == null or packet <= 0 or packet == apCommandSerial then
        return
    endif
    set apCommandSerial = packet
    set prefix = SubString(message, 0, 3)
    if prefix == "884" or prefix == "886" then
        call APApplyTrap(message)
    elseif prefix == "885" then
        call APApplyDeathLink(message)
    elseif prefix == "887" then
        call APApplyReward(message)
    elseif prefix == "888" then
        call APApplySupplies(message)
    endif
endfunction

function APOnChat takes nothing returns nothing
    local string message = GetEventPlayerChatString()
    local integer number
    if message == "-ap status" then
        call APWriteStatus()
        call APMessage("Status refreshed. Use /campaign in the client for campaign objectives.")
    elseif SubString(message, 0, 9) == "-ap link " then
        set number = S2I(SubString(message, 9, StringLength(message)))
        if number >= 100000 and number <= 999999 and message == "-ap link " + I2S(number) then
            if apLink != number then
                set apTrapAck = 0
                set apDeathLinkAck = 0
                set apHeroDeaths = 0
                set apSupplyAck = 0
                set apNoticeAck = 0
                set apCommandSerial = 0
                call APSetTechMasks(0, 0)
            endif
            set apLink = number
            call APWriteStatus()
            call APMessage("Linked to status code " + I2S(apLink) + ".")
        endif
    else
        call APMessage("-ap link CODE | -ap status | Use /rewards in the client")
    endif
endfunction

// Mercenaries.

function APInit takes nothing returns nothing
    local trigger registration = CreateTrigger()
    local player human = Player(0)
    local integer opponent = 1
    set apMatchId = GetRandomInt(1, 1000000000)
    call SetMapFlag(MAP_LOCK_ALLIANCE_CHANGES, true)
    call TriggerRegisterPlayerChatEvent(registration, human, "-ap", false)
    call TriggerAddAction(registration, function APOnChat)

    set registration = CreateTrigger()
    call TriggerRegisterPlayerChatEvent(registration, human, "887", false)
    call TriggerAddAction(registration, function APReceiveReward)

    set registration = CreateTrigger()
    call TriggerRegisterPlayerChatEvent(registration, human, "888", false)
    call TriggerAddAction(registration, function APReceiveSupplies)

    set registration = CreateTrigger()
    call TriggerRegisterPlayerUnitEvent(registration, human, EVENT_PLAYER_UNIT_TRAIN_FINISH, null)
    call TriggerRegisterPlayerUnitEvent(registration, Player(PLAYER_NEUTRAL_PASSIVE), EVENT_PLAYER_UNIT_SELL, null)
    call TriggerAddAction(registration, function APOnHero)

    set registration = CreateTrigger()
    call TriggerRegisterPlayerUnitEvent(registration, human, EVENT_PLAYER_UNIT_CONSTRUCT_FINISH, null)
    call TriggerAddAction(registration, function APOnBuild)

    set registration = CreateTrigger()
    call TriggerRegisterPlayerUnitEvent(registration, human, EVENT_PLAYER_UNIT_UPGRADE_FINISH, null)
    call TriggerAddAction(registration, function APOnUpgrade)

    set registration = CreateTrigger()
    call TriggerRegisterPlayerUnitEvent(registration, human, EVENT_PLAYER_HERO_LEVEL, null)
    call TriggerAddAction(registration, function APOnHeroLevel)

    set registration = CreateTrigger()
    call TriggerRegisterPlayerStateEvent(registration, human, PLAYER_STATE_RESOURCE_FOOD_USED, GREATER_THAN_OR_EQUAL, 25.0)
    call TriggerAddAction(registration, function APOnSupply)

    set registration = CreateTrigger()
    call TriggerRegisterPlayerStateEvent(registration, human, PLAYER_STATE_RESOURCE_FOOD_USED, GREATER_THAN_OR_EQUAL, 15.0)
    call TriggerAddAction(registration, function APOnEarlySupply)

    if apStage == 3 or apStage == 4 then
        set registration = CreateTrigger()
        call TriggerRegisterPlayerStateEvent(registration, human, PLAYER_STATE_RESOURCE_FOOD_USED, GREATER_THAN_OR_EQUAL, 45.0)
        call TriggerAddAction(registration, function APOn45Supply)
    endif

    set registration = CreateTrigger()
    call TriggerRegisterPlayerUnitEvent(registration, human, EVENT_PLAYER_UNIT_DEATH, null)
    call TriggerAddAction(registration, function APOnHeroDeath)

    set registration = CreateTrigger()
    call TriggerRegisterPlayerUnitEvent(registration, Player(PLAYER_NEUTRAL_AGGRESSIVE), EVENT_PLAYER_UNIT_DEATH, null)
    loop
        exitwhen opponent >= 8
        if GetPlayerController(Player(opponent)) == MAP_CONTROL_COMPUTER then
            call TriggerRegisterPlayerUnitEvent(registration, Player(opponent), EVENT_PLAYER_UNIT_DEATH, null)
        endif
        set opponent = opponent + 1
    endloop
    call TriggerAddAction(registration, function APOnEnemyDeath)

    set registration = CreateTrigger()
    call TriggerRegisterPlayerEvent(registration, human, EVENT_PLAYER_VICTORY)
    call TriggerAddAction(registration, function APOnVictory)
    set registration = CreateTrigger()
    call TriggerRegisterPlayerEvent(registration, human, EVENT_PLAYER_DEFEAT)
    call TriggerAddAction(registration, function APOnDefeat)
    call TimerStart(CreateTimer(), 0.25, true, function APPollVictory)
    call APTrapInit()
    call APInitFactionAlly()
    call APInitTech()
    call APInitMercenaries()
    call TimerStart(CreateTimer(), 1.0, true, function APPollMailbox)
    call TimerStart(CreateTimer(), 2.0, true, function APHeartbeat)
    call APMessage("Solo FFA. Type -ap for Archipelago commands.")
    set human = null
    set registration = null
endfunction
