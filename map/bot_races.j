function APBotRandom takes integer maximum returns integer
    set apBotSeed = ModuloInteger(apBotSeed * 25173 + 13849, 65536)
    return apBotSeed * maximum / 65536
endfunction

function APBotShuffle takes integer size returns nothing
    local integer slot = size
    local integer pick
    local integer swap
    loop
        exitwhen slot <= 1
        set pick = APBotRandom(slot) + 1
        set swap = apBotRace[slot]
        set apBotRace[slot] = apBotRace[pick]
        set apBotRace[pick] = swap
        set slot = slot - 1
    endloop
endfunction

function APBotRoster takes nothing returns nothing
    local integer slot = 1
    local integer savedSeed = 0
    local gamecache cache
    if apStage > 0 then
        set cache = InitGameCache("WC3FFACampaign.w3v")
        if GetStoredInteger(cache, "campaign", "stage") == apStage then
            set savedSeed = GetStoredInteger(cache, "campaign", "bots")
        endif
        set cache = null
    endif
    if savedSeed < 1 or savedSeed > 65535 then
        set savedSeed = GetRandomInt(1, 65535)
    endif
    // The same seed and chapter produce the same roster on every attempt.
    set apBotSeed = ModuloInteger(savedSeed + apStage * 4919, 65536)
    loop
        exitwhen slot == 5
        set apBotRace[slot] = slot
        set slot = slot + 1
    endloop
    call APBotShuffle(4)
    loop
        exitwhen slot == GetPlayers()
        set apBotRace[slot] = apBotRace[slot - 4]
        set slot = slot + 1
    endloop
    call APBotShuffle(GetPlayers() - 1)
endfunction

function APConfigureBotRaces takes nothing returns nothing
    local integer slot = 1
    call APBotRoster()
    loop
        exitwhen slot >= GetPlayers()
        if apBotRace[slot] == 1 then
            call SetPlayerRacePreference(Player(slot), RACE_PREF_HUMAN)
        elseif apBotRace[slot] == 2 then
            call SetPlayerRacePreference(Player(slot), RACE_PREF_ORC)
        elseif apBotRace[slot] == 3 then
            call SetPlayerRacePreference(Player(slot), RACE_PREF_UNDEAD)
        else
            call SetPlayerRacePreference(Player(slot), RACE_PREF_NIGHTELF)
        endif
        set slot = slot + 1
    endloop
endfunction
