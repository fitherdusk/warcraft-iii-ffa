function APIsTownHall takes integer kind returns boolean
    return kind == 'htow' or kind == 'hkee' or kind == 'hcas' or kind == 'ogre' or kind == 'ostr' or kind == 'ofrt' or kind == 'unpl' or kind == 'unp1' or kind == 'unp2' or kind == 'etol' or kind == 'etoa' or kind == 'etoe'
endfunction

function APFindBase takes player owner returns unit
    local group units = CreateGroup()
    local unit target
    local unit base = null
    local integer start = GetPlayerStartLocation(owner)
    local real homeX = GetStartLocationX(start)
    local real homeY = GetStartLocationY(start)
    local real best = 10000000000.0
    local real score
    local real dx
    local real dy
    call GroupEnumUnitsOfPlayer(units, owner, null)
    loop
        set target = FirstOfGroup(units)
        exitwhen target == null
        call GroupRemoveUnit(units, target)
        if GetWidgetLife(target) > 0.405 and IsUnitType(target, UNIT_TYPE_STRUCTURE) then
            set dx = GetUnitX(target) - homeX
            set dy = GetUnitY(target) - homeY
            set score = dx * dx + dy * dy
            if not APIsTownHall(GetUnitTypeId(target)) then
                set score = score + 1000000000.0
            endif
            if score < best then
                set base = target
                set best = score
            endif
        endif
    endloop
    call DestroyGroup(units)
    set units = null
    return base
endfunction

function APWalkable takes real x, real y returns boolean
    return RectContainsCoords(GetPlayableMapRect(), x, y) and not IsTerrainPathable(x, y, PATHING_TYPE_WALKABILITY)
endfunction

function APLanding takes real baseX, real baseY, real radius returns location
    local real angle = GetRandomReal(0.0, 2.0 * bj_PI)
    local integer attempt = 0
    local real x
    local real y
    loop
        exitwhen attempt == 32
        set x = baseX + radius * Cos(angle)
        set y = baseY + radius * Sin(angle)
        if APWalkable(x, y) then
            return Location(x, y)
        endif
        set angle = angle + bj_PI / 8.0
        set attempt = attempt + 1
        if attempt == 16 then
            set radius = radius * 0.72
        endif
    endloop
    return Location(baseX, baseY)
endfunction

function APIsArmy takes unit target returns boolean
    return target != apCaravan and GetWidgetLife(target) > 0.405 and not IsUnitType(target, UNIT_TYPE_STRUCTURE) and not IsUnitType(target, UNIT_TYPE_PEON) and not IsUnitLoaded(target) and GetUnitMoveSpeed(target) > 0.0
endfunction

// Local field events.

function APTeleportArmy takes boolean enemy returns nothing
    local player human = Player(0)
    local unit base = null
    local unit candidate
    local integer opponent = 1
    local integer available = 0
    local integer start = GetPlayerStartLocation(human)
    local real baseX = GetStartLocationX(start)
    local real baseY = GetStartLocationY(start)
    local real radius = 430.0
    local group units = CreateGroup()
    local unit target
    local location landing
    local integer moved = 0
    local real angle
    local real spread
    local real x
    local real y
    if enemy then
        set radius = 720.0
        loop
            exitwhen opponent == 8
            if not bj_meleeDefeated[opponent] and GetPlayerSlotState(Player(opponent)) == PLAYER_SLOT_STATE_PLAYING and GetPlayerController(Player(opponent)) == MAP_CONTROL_COMPUTER then
                set candidate = APFindBase(Player(opponent))
                if candidate != null then
                    set available = available + 1
                    if GetRandomInt(1, available) == 1 then
                        set base = candidate
                    endif
                endif
            endif
            set opponent = opponent + 1
        endloop
        if base == null then
            call APMessage("Teleport Trap: no computer still has a base.")
            call DestroyGroup(units)
            set units = null
            return
        endif
    else
        set base = APFindBase(human)
    endif
    if base != null then
        set baseX = GetUnitX(base)
        set baseY = GetUnitY(base)
    endif
    set landing = APLanding(baseX, baseY, radius)
    set baseX = GetLocationX(landing)
    set baseY = GetLocationY(landing)
    call GroupEnumUnitsOfPlayer(units, human, null)
    loop
        set target = FirstOfGroup(units)
        exitwhen target == null
        call GroupRemoveUnit(units, target)
        if APIsArmy(target) then
            set angle = I2R(moved) * 2.399963
            set spread = 52.0 * SquareRoot(I2R(moved))
            set x = baseX + spread * Cos(angle)
            set y = baseY + spread * Sin(angle)
            if not APWalkable(x, y) then
                set x = baseX
                set y = baseY
            endif
            call IssueImmediateOrder(target, "stop")
            call SetUnitPosition(target, x, y)
            set moved = moved + 1
        endif
    endloop
    if moved > 0 then
        call PanCameraToTimedForPlayer(human, baseX, baseY, 0.5)
        if enemy then
            call APMessage("Teleport Trap: " + I2S(moved) + " units sent to " + GetPlayerName(GetOwningPlayer(base)) + "'s base.")
        else
            call APMessage("Army Recall: " + I2S(moved) + " units teleported home.")
        endif
    else
        call APMessage("Teleport Trap: no living army to move.")
    endif
    call RemoveLocation(landing)
    call DestroyGroup(units)
    set landing = null
    set units = null
    set base = null
    set candidate = null
    set human = null
endfunction

function APEndFog takes nothing returns nothing
    local integer index = 0
    local rect row = Rect(0.0, 0.0, 0.0, 0.0)
    call FogModifierStop(apFog)
    call DestroyFogModifier(apFog)
    set apFog = null
    loop
        exitwhen index == apFogRunCount
        call SetRect(row, apFogRunX1[index], apFogRunY[index] - 64.0, apFogRunX2[index], apFogRunY[index] + 64.0)
        call SetFogStateRect(Player(0), FOG_OF_WAR_FOGGED, row, false)
        set index = index + 1
    endloop
    call RemoveRect(row)
    set row = null
    if APMatchActive() then
        call APMessage("Fog of War Trap ended.")
    endif
endfunction

function APCaptureFogRow takes real y, real left, real right returns nothing
    local real x = left + 64.0
    local real runStart = left
    local boolean inRun = false
    loop
        exitwhen x - 64.0 >= right
        if not IsMaskedToPlayer(x, y, Player(0)) then
            if not inRun then
                set runStart = x - 64.0
                set inRun = true
            endif
        elseif inRun then
            set apFogRunX1[apFogRunCount] = runStart
            set apFogRunX2[apFogRunCount] = x - 64.0
            set apFogRunY[apFogRunCount] = y
            set apFogRunCount = apFogRunCount + 1
            set inRun = false
        endif
        set x = x + 128.0
    endloop
    if inRun then
        set apFogRunX1[apFogRunCount] = runStart
        set apFogRunX2[apFogRunCount] = right
        set apFogRunY[apFogRunCount] = y
        set apFogRunCount = apFogRunCount + 1
    endif
endfunction

function APCaptureFog takes nothing returns nothing
    local rect area = GetPlayableMapRect()
    local real top = GetRectMaxY(area)
    local real left = GetRectMinX(area)
    local real right = GetRectMaxX(area)
    local integer rows = 0
    loop
        exitwhen apFogNextY - 64.0 >= top or rows == 12
        call APCaptureFogRow(apFogNextY, left, right)
        set apFogNextY = apFogNextY + 128.0
        set rows = rows + 1
    endloop
    if apFogNextY - 64.0 >= top then
        call PauseTimer(apFogCaptureTimer)
        set apFogCapturing = false
        set apFog = CreateFogModifierRect(Player(0), FOG_OF_WAR_MASKED, GetPlayableMapRect(), false, false)
        call FogModifierStart(apFog)
        call TimerStart(apFogTimer, 35.0, false, function APEndFog)
        call APMessage("Fog of War Trap: terrain outside your units' sight is masked for 35 seconds.")
    endif
    set area = null
endfunction

function APStartFog takes nothing returns nothing
    if apFog != null then
        call TimerStart(apFogTimer, 35.0, false, function APEndFog)
        call APMessage("Fog of War Trap extended to 35 seconds.")
    elseif not apFogCapturing then
        set apFogCapturing = true
        set apFogRunCount = 0
        set apFogNextY = GetRectMinY(GetPlayableMapRect()) + 64.0
        call TimerStart(apFogCaptureTimer, 0.04, true, function APCaptureFog)
    endif
endfunction

function APRaidCreep takes integer level returns integer
    local integer roll = GetRandomInt(1, 3)
    if level == 3 then
        if roll == 1 then
            return 'ngnb'
        elseif roll == 2 then
            return 'nogr'
        endif
        return 'nqbh'
    elseif level == 4 then
        if roll == 1 then
            return 'nfrl'
        elseif roll == 2 then
            return 'nftb'
        endif
        return 'ntkw'
    elseif level == 5 then
        if roll == 1 then
            return 'nbdw'
        elseif roll == 2 then
            return 'nkol'
        endif
        return 'nnwr'
    elseif level == 6 then
        if roll == 1 then
            return 'nfrb'
        elseif roll == 2 then
            return 'nmmu'
        endif
        return 'nftk'
    elseif level == 7 then
        if roll == 1 then
            return 'nfrg'
        elseif roll == 2 then
            return 'nogl'
        endif
        return 'nrzg'
    endif
    if roll == 1 then
        return 'nbdo'
    elseif roll == 2 then
        return 'nfpu'
    endif
    return 'nowk'
endfunction

function APRaidLevel takes integer difficulty, integer member returns integer
    if difficulty == 5 then
        return 5 + member
    elseif difficulty >= 3 and member == 1 then
        return difficulty + 1
    endif
    return difficulty + 2
endfunction

function APWarnRaid takes integer ticks returns boolean
    local unit base = APFindBase(Player(0))
    local location approach
    if base == null then
        return false
    endif
    set apRaidTargetX = GetUnitX(base)
    set apRaidTargetY = GetUnitY(base)
    set approach = APLanding(apRaidTargetX, apRaidTargetY, 970.0)
    set apRaidStartX = GetLocationX(approach)
    set apRaidStartY = GetLocationY(approach)
    set apRaidWait = ticks
    call PingMinimapEx(apRaidStartX, apRaidStartY, 6.0, 255, 145, 45, true)
    call APMessage("Raid level " + I2S(apRaidDifficulty) + " in " + I2S(ticks * 2) + " seconds. Approach marked on the minimap.")
    call RemoveLocation(approach)
    set approach = null
    set base = null
    return true
endfunction

function APSpawnRaid takes nothing returns nothing
    local unit base = APFindBase(Player(0))
    local unit creep
    local integer member = 1
    local integer count = 2
    if base == null then
        set apRaidDifficulty = 0
        return
    endif
    if not IsUnitInRangeXY(base, apRaidTargetX, apRaidTargetY, 640.0) then
        call APWarnRaid(3)
        set base = null
        return
    endif
    if apRaidDifficulty >= 3 then
        set count = 3
    endif
    loop
        exitwhen member > count
        set creep = CreateUnit(Player(PLAYER_NEUTRAL_AGGRESSIVE), APRaidCreep(APRaidLevel(apRaidDifficulty, member)), apRaidStartX, apRaidStartY, bj_UNIT_FACING)
        call SetUnitPosition(creep, apRaidStartX + 62.0 * I2R(member - 2), apRaidStartY + 42.0 * I2R(ModuloInteger(member, 2)))
        call SetUnitCreepGuard(creep, false)
        call RemoveGuardPosition(creep)
        call GroupAddUnit(apRaidUnits, creep)
        set apRaidMember[member] = creep
        call IssuePointOrder(creep, "attack", apRaidTargetX, apRaidTargetY)
        set member = member + 1
    endloop
    set apRaidTicks = 35
    call PingMinimapEx(apRaidStartX, apRaidStartY, 5.0, 230, 55, 45, true)
    call APMessage("Creep raid " + I2S(apRaidDifficulty) + ": " + I2S(count) + " creeps are attacking your base.")
    set base = null
    set creep = null
endfunction

function APQueueRaid takes integer difficulty returns nothing
    set apRaidQueue[apRaidsPending] = difficulty
    set apRaidsPending = apRaidsPending + 1
    if apRaidAge < 30 + 20 * (difficulty - 1) then
        call APMessage("Creep raid " + I2S(difficulty) + " queued until " + I2S(60 + 40 * (difficulty - 1)) + " seconds into the match.")
    elseif apRaidDifficulty != 0 or apRaidAge < apNextRaid then
        call APMessage("Creep raid " + I2S(difficulty) + " queued. There is a recovery break between waves.")
    endif
endfunction

function APRaidUpdate takes nothing returns nothing
    local integer index = 0
    local integer living = 0
    local unit creep
    if not APMatchActive() then
        call PauseTimer(apRaidTimer)
        return
    endif
    set apRaidAge = apRaidAge + 1
    call APFieldEventsUpdate()
    if apRaidDifficulty == 0 then
        if apRaidsPending > 0 and apRaidAge >= apNextRaid and apRaidAge >= 30 + 20 * (apRaidQueue[0] - 1) then
            set apRaidDifficulty = apRaidQueue[0]
            if not APWarnRaid(10) then
                set apRaidDifficulty = 0
                return
            endif
            set apRaidsPending = apRaidsPending - 1
            loop
                exitwhen index == apRaidsPending
                set apRaidQueue[index] = apRaidQueue[index + 1]
                set index = index + 1
            endloop
        endif
        return
    endif
    if apRaidWait > 0 then
        set apRaidWait = apRaidWait - 1
        if apRaidWait == 0 then
            call APSpawnRaid()
        elseif apRaidWait == 3 then
            call PingMinimapEx(apRaidStartX, apRaidStartY, 3.0, 255, 120, 45, true)
            call APMessage("Raid reaches your base in 6 seconds.")
        endif
        return
    endif
    set apRaidTicks = apRaidTicks - 1
    set index = 1
    loop
        exitwhen index > 3
        set creep = apRaidMember[index]
        if creep != null then
            if apRaidTicks == 0 or GetWidgetLife(creep) <= 0.405 then
                call GroupRemoveUnit(apRaidUnits, creep)
                if apRaidTicks == 0 and GetWidgetLife(creep) > 0.405 then
                    call RemoveUnit(creep)
                endif
                set apRaidMember[index] = null
            else
                set living = living + 1
                if GetUnitCurrentOrder(creep) == 0 then
                    call IssuePointOrder(creep, "attack", apRaidTargetX, apRaidTargetY)
                endif
            endif
        endif
        set index = index + 1
    endloop
    if living == 0 then
        set apRaidDifficulty = 0
        set apNextRaid = apRaidAge + 15
    endif
    set creep = null
endfunction
