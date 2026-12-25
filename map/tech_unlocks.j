// Tech catalog.

function APInitTech takes nothing returns nothing
    local integer index = 1
    call APSetupTech()
    loop
        exitwhen index > apTechCount
        set apTechNormal[index] = GetPlayerTechMaxAllowed(Player(0), apTechCode[index])
        set index = index + 1
    endloop
endfunction

function APSetTechMasks takes integer locks, integer owned returns nothing
    local player human = Player(0)
    local integer index = 1
    local integer bit = 1
    local integer cap
    local boolean available
    local string description = "Collect unlocks through Archipelago to train heroes and units or research upgrades."
    if apTechCount == 0 or (locks == apTechLocks and owned == apTechOwned) then
        return
    endif
    set apTechLocks = locks
    set apTechOwned = owned
    loop
        exitwhen index > apTechCount
        set cap = apTechNormal[index]
        set available = true
        if ModuloInteger(locks / bit, 2) == 1 then
            if ModuloInteger(owned / bit, 2) == 0 then
                set cap = apTechCap[index]
                set available = false
                set description = description + "|n|cffaaaaaaLocked:|r " + apTechName[index]
            else
                set description = description + "|n|cff90e996Available:|r " + apTechName[index]
            endif
        endif
        if apTechMercenaryLevel[index] != 0 then
            set apMercenaryAccess[apTechMercenaryLevel[index]] = available
        elseif GetPlayerTechMaxAllowed(human, apTechCode[index]) != cap then
            call SetPlayerTechMaxAllowed(human, apTechCode[index], cap)
        endif
        set index = index + 1
        set bit = bit * 2
    endloop
    if locks != 0 then
        if apTechQuest == null then
            set apTechQuest = CreateQuest()
            call QuestSetTitle(apTechQuest, "Archipelago Unlocks")
            call QuestSetIconPath(apTechQuest, "ReplaceableTextures\\CommandButtons\\BTNScrollOfTownPortal.blp")
            call QuestSetRequired(apTechQuest, false)
            call QuestSetDiscovered(apTechQuest, true)
        endif
        call QuestSetDescription(apTechQuest, description)
        call QuestSetEnabled(apTechQuest, true)
    elseif apTechQuest != null then
        call QuestSetEnabled(apTechQuest, false)
    endif
    set human = null
endfunction

function APPollTech takes nothing returns nothing
    local player human
    if apTechCount == 0 then
        return
    endif
    set human = Player(0)
    call SetPlayerTechMaxAllowed(human, 471, 0)
    call Preloader("WC3FFA-tech.txt")
    if GetPlayerTechMaxAllowed(human, 471) == apLink and GetPlayerTechMaxAllowed(human, 472) == apMatchId then
        call APSetTechMasks(GetPlayerTechMaxAllowed(human, 473), GetPlayerTechMaxAllowed(human, 474))
    endif
    set human = null
endfunction
