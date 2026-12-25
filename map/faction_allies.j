function APInitFactionAlly takes nothing returns nothing
    local string formation
    local string icon
    if apRace == 1 then
        set apFactionHero = 'Hamg'
        set apFactionCaster = 'hmpr'
        set apFactionHeavy = 'hgry'
        set apFactionAlly = 'nwzd'
        set formation = "an Archmage, 5 Priests and a Gryphon Rider"
        set icon = "BTNBanditMage.blp"
    elseif apRace == 2 then
        set apFactionHero = 'Ofar'
        set apFactionCaster = 'oshm'
        set apFactionHeavy = 'otau'
        set apFactionAlly = 'nsoc'
        set formation = "a Far Seer, 5 Shamans and a Tauren"
        set icon = "BTNSkeletalOrcChampion.blp"
    elseif apRace == 3 then
        set apFactionHero = 'Ulic'
        set apFactionCaster = 'unec'
        set apFactionHeavy = 'ufro'
        set apFactionAlly = 'nrvi'
        set formation = "a Lich, 5 Necromancers and a Frost Wyrm"
        set icon = "BTNRevenant.blp"
    elseif apRace == 4 then
        set apFactionHero = 'Edem'
        set apFactionCaster = 'edoc'
        set apFactionHeavy = 'echm'
        set apFactionAlly = 'nbal'
        set formation = "a Demon Hunter, 5 Druids of the Claw and a Chimaera"
        set icon = "BTNDoomGuard.blp"
    else
        return
    endif
    set apFactionAllyQuest = CreateQuest()
    call QuestSetTitle(apFactionAllyQuest, "Recruit " + GetObjectName(apFactionAlly))
    call QuestSetDescription(apFactionAllyQuest, "Field " + formation + " at the same time. A level 8 ally joins your army at your main building, once per match.")
    call QuestSetIconPath(apFactionAllyQuest, "ReplaceableTextures\\CommandButtons\\" + icon)
    call QuestSetRequired(apFactionAllyQuest, false)
    call QuestSetDiscovered(apFactionAllyQuest, true)
endfunction

function APGrantFactionAlly takes nothing returns nothing
    local unit base = APFindBase(Player(0))
    local location landing
    local unit ally
    if base != null and APIsTownHall(GetUnitTypeId(base)) then
        set landing = APLanding(GetUnitX(base), GetUnitY(base), 365.0)
        set ally = CreateUnitAtLoc(Player(0), apFactionAlly, landing, bj_UNIT_FACING)
        if ally != null then
            call QuestSetCompleted(apFactionAllyQuest, true)
            call PingMinimapForPlayer(Player(0), GetUnitX(ally), GetUnitY(ally), 4.0)
            call APMessage(GetUnitName(ally) + " joined your army at your main building.")
        endif
        call RemoveLocation(landing)
    endif
    set ally = null
    set landing = null
    set base = null
endfunction

function APCheckFactionAlly takes nothing returns nothing
    local group units
    local unit target
    local integer kind
    local integer casters = 0
    local boolean hero = false
    local boolean heavy = false
    if apFactionAllyQuest == null or IsQuestCompleted(apFactionAllyQuest) then
        return
    endif
    set units = CreateGroup()
    call GroupEnumUnitsOfPlayer(units, Player(0), null)
    loop
        set target = FirstOfGroup(units)
        exitwhen target == null or (hero and heavy and casters >= 5)
        call GroupRemoveUnit(units, target)
        if GetWidgetLife(target) > 0.405 and not IsUnitIllusion(target) and not IsUnitType(target, UNIT_TYPE_SUMMONED) then
            set kind = GetUnitTypeId(target)
            if kind == apFactionHero or (apFactionHero == 'Edem' and kind == 'Edmm') then
                set hero = true
            elseif kind == apFactionHeavy then
                set heavy = true
            elseif kind == apFactionCaster or (apFactionCaster == 'edoc' and kind == 'edcm') then
                set casters = casters + 1
            endif
        endif
    endloop
    call DestroyGroup(units)
    if hero and heavy and casters >= 5 then
        call APGrantFactionAlly()
    endif
    set units = null
    set target = null
endfunction
