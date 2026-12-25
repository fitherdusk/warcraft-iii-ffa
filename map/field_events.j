function APIsFieldUnit takes unit target returns boolean
    return target == apCaravan or target == apMercenaryA or target == apMercenaryB
endfunction

function APCaravanHasEscort takes nothing returns boolean
    local group nearby = CreateGroup()
    local unit escort
    local boolean found = false
    call GroupEnumUnitsInRange(nearby, GetUnitX(apCaravan), GetUnitY(apCaravan), 480.0, null)
    loop
        set escort = FirstOfGroup(nearby)
        exitwhen escort == null
        if GetOwningPlayer(escort) == Player(0) and APIsArmy(escort) and escort != apCaravan then
            set found = true
            exitwhen true
        endif
        call GroupRemoveUnit(nearby, escort)
    endloop
    call DestroyGroup(nearby)
    set nearby = null
    set escort = null
    return found
endfunction

function APCaravanClear takes string message returns nothing
    call RemoveUnit(apCaravan)
    set apCaravan = null
    call APMessage(message)
endfunction

function APCaravanUpdate takes nothing returns nothing
    local player owner = Player(0)
    local unit base = APFindBase(owner)
    if GetWidgetLife(apCaravan) <= 0.405 or apRaidAge >= apCaravanUntil then
        call APCaravanClear("Supply caravan lost.")
    elseif base != null then
        if GetOwningPlayer(apCaravan) != owner and APCaravanHasEscort() then
            call SetUnitOwner(apCaravan, owner, true)
            call APMessage("Supply caravan escorted. Bring the wagon to your base.")
        endif
        if GetOwningPlayer(apCaravan) == owner then
            if IsUnitInRange(apCaravan, base, 420.0) then
                call SetPlayerState(owner, PLAYER_STATE_RESOURCE_GOLD, GetPlayerState(owner, PLAYER_STATE_RESOURCE_GOLD) + 80)
                call SetPlayerState(owner, PLAYER_STATE_RESOURCE_LUMBER, GetPlayerState(owner, PLAYER_STATE_RESOURCE_LUMBER) + 45)
                call APCaravanClear("Supply caravan delivered. +80 gold, +45 lumber.")
            elseif GetUnitCurrentOrder(apCaravan) == 0 then
                call IssuePointOrder(apCaravan, "move", GetUnitX(base), GetUnitY(base))
            endif
        endif
    endif
    set base = null
    set owner = null
endfunction

function APFieldEventStart takes unit base, integer kind returns boolean
    local location landing
    local player owner = Player(0)
    if kind == 1 then
        set landing = APLanding(GetUnitX(base), GetUnitY(base), 900.0)
        if IsUnitInRangeLoc(base, landing, 520.0) then
            call RemoveLocation(landing)
            set landing = null
            set owner = null
            return false
        endif
        set apCaravan = CreateUnitAtLoc(Player(PLAYER_NEUTRAL_PASSIVE), 'hbew', landing, bj_UNIT_FACING)
        call SetUnitUseFood(apCaravan, false)
        set apCaravanUntil = apRaidAge + 45
        call APMessage("Supply caravan nearby for 90 seconds. Send a fighter to escort it home.")
    else
        set landing = APLanding(GetUnitX(base), GetUnitY(base), 380.0)
        set apMercenaryA = CreateUnitAtLoc(Player(PLAYER_NEUTRAL_PASSIVE), 'nrog', landing, bj_UNIT_FACING)
        set apMercenaryB = CreateUnit(Player(PLAYER_NEUTRAL_PASSIVE), 'nftb', GetLocationX(landing) + 64.0, GetLocationY(landing), bj_UNIT_FACING)
        call SetUnitUseFood(apMercenaryA, false)
        call SetUnitUseFood(apMercenaryB, false)
        call SetUnitOwner(apMercenaryA, owner, true)
        call SetUnitOwner(apMercenaryB, owner, true)
        call UnitApplyTimedLife(apMercenaryA, 'BTLF', 90.0)
        call UnitApplyTimedLife(apMercenaryB, 'BTLF', 90.0)
        call APMessage("Two mercenaries joined you for 90 seconds.")
    endif
    call PingMinimapEx(GetLocationX(landing), GetLocationY(landing), 5.0, 70, 220, 110, true)
    call RemoveLocation(landing)
    set landing = null
    set owner = null
    return true
endfunction

function APFieldEventsUpdate takes nothing returns nothing
    local unit base
    if apCaravan != null then
        call APCaravanUpdate()
    endif
    if apFieldEvent == 0 or apCaravan != null or apRaidAge < apNextFieldEvent or apRaidDifficulty != 0 or apRaidsPending > 0 then
        return
    endif
    set base = APFindBase(Player(0))
    if base != null and APFieldEventStart(base, apFieldEvent) then
        if apFirstFieldEvent then
            set apFirstFieldEvent = false
            set apFieldEvent = 3 - apFieldEvent
            set apNextFieldEvent = apRaidAge + 150
        else
            set apFieldEvent = 0
        endif
    else
        set apNextFieldEvent = apRaidAge + 15
    endif
    set base = null
endfunction
