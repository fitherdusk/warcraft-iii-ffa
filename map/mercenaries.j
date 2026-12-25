// Mercenary rosters.

function APIsMercenaryCamp takes nothing returns boolean
    local integer kind = GetUnitTypeId(GetFilterUnit())
    return kind == 'nmer' or kind == 'nmr4' or kind == 'nmr8' or kind == 'nmrc'
endfunction

function APUpdateMercenaryCamp takes nothing returns nothing
    local integer contract = apMercenaryContract[apMercenaryStockLevel]
    if apMercenaryListed[apMercenaryStockLevel] then
        call AddUnitToStock(GetEnumUnit(), contract, 1, 1)
    else
        call RemoveUnitFromStock(GetEnumUnit(), contract)
    endif
endfunction

function APUpdateMercenaryStock takes nothing returns nothing
    local integer level = 8
    local boolean listed
    set apMercenarySeconds = apMercenarySeconds + 1
    loop
        exitwhen level > 10
        set listed = apMercenaryAccess[level] and apMercenarySeconds >= apMercenaryFirstStock[level]
        if listed != apMercenaryListed[level] then
            set apMercenaryListed[level] = listed
            set apMercenaryStockLevel = level
            call ForGroup(apMercenaryCamps, function APUpdateMercenaryCamp)
        endif
        set level = level + 1
    endloop
endfunction

function APRecruitMercenary takes nothing returns nothing
    local unit contract = GetSoldUnit()
    local integer level = GetUnitTypeId(contract) - 'apM0' + 3
    local player owner
    local integer recruit
    local real x
    local real y
    local real facing
    if level >= 3 and level <= 10 then
        set owner = GetOwningPlayer(contract)
        set apMercenarySeed = ModuloInteger(apMercenarySeed * 25173 + 13849, 65536)
        set recruit = apMercenaryRoster[10 * level + apMercenarySeed * apMercenaryRosterSize[level] / 65536]
        set x = GetUnitX(contract)
        set y = GetUnitY(contract)
        set facing = GetUnitFacing(contract)
        call RemoveUnit(contract)
        set contract = CreateUnit(owner, recruit, x, y, facing)
        if owner == Player(0) then
            call APMessage(GetUnitName(contract) + " joined your army as a level " + I2S(level) + " mercenary.")
        endif
    endif
    set contract = null
    set owner = null
endfunction

function APInitMercenaries takes nothing returns nothing
    local trigger purchase = CreateTrigger()
    local filterfunc camps
    call APSetupMercenaryRosters()
    set apMercenarySeed = ModuloInteger(apBotSeed + 17959, 65536)
    call TriggerRegisterPlayerUnitEvent(purchase, Player(PLAYER_NEUTRAL_PASSIVE), EVENT_PLAYER_UNIT_SELL, null)
    call TriggerAddAction(purchase, function APRecruitMercenary)
    if apStage > 0 then
        set apMercenaryAccess[8] = true
        set apMercenaryAccess[9] = true
        set apMercenaryAccess[10] = true
        set apMercenaryCamps = CreateGroup()
        set camps = Filter(function APIsMercenaryCamp)
        call GroupEnumUnitsOfPlayer(apMercenaryCamps, Player(PLAYER_NEUTRAL_PASSIVE), camps)
        call DestroyFilter(camps)
        call TimerStart(CreateTimer(), 1.0, true, function APUpdateMercenaryStock)
    endif
    set camps = null
    set purchase = null
endfunction
