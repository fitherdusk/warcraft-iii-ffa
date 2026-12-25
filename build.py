"""Apply the solo FFA mod to a local classic Warcraft III Deadlock map."""

import argparse
import json
import re
import runpy
import shutil
import struct
import subprocess
import tempfile
import zipfile
from pathlib import Path

from mercenaries import mercenary_objects, mercenary_roster_script


ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / "map" / "archipelago.j"
TRAPS = ROOT / "map" / "traps.j"
FIELD_TRAPS = ROOT / "map" / "field_traps.j"
FIELD_EVENTS = ROOT / "map" / "field_events.j"
FACTION_ALLIES = ROOT / "map" / "faction_allies.j"
TECH_UNLOCKS = ROOT / "map" / "tech_unlocks.j"
MERCENARIES = ROOT / "map" / "mercenaries.j"
BOT_RACES = ROOT / "map" / "bot_races.j"
CAMPAIGN_HUB = ROOT / "map" / "campaign_hub.j"
CAMPAIGN_MATCH = ROOT / "map" / "campaign_match.j"
CAMPAIGN = runpy.run_path(str(ROOT / "warcraft_iii_ffa" / "campaign.py"))
CHAPTER_UNLOCKS = runpy.run_path(str(ROOT / "warcraft_iii_ffa" / "tech.py"))["CHAPTER_UNLOCKS"]
GAME = "Warcraft III FFA"
WORLD = "warcraft_iii_ffa"
STARTS = {
    6: (0, 1, 2, 3, 5, 7),
    7: (0, 1, 3, 4, 5, 6, 7),
    8: tuple(range(8)),
}
RACES = ("HUMAN", "ORC", "UNDEAD", "NIGHTELF")


def ints(*values):
    return struct.pack(f"<{len(values)}I", *values)


def cstring(value):
    return value.encode("ascii") + b"\0"


def replace_map_header(path, title, flags, count):
    with path.open("r+b") as stream:
        prefix = stream.read(512)
        if prefix[:4] != b"HM3W" or stream.read(4) != b"MPQ\x1a":
            raise ValueError("Expected a classic 512-byte Warcraft III map header.")
        header = prefix[:8] + cstring(title) + ints(flags, count)
        stream.seek(0)
        stream.write(header.ljust(512, b"\0"))


def slot_race(slot, race):
    return race if slot == 0 and race is not None else slot % 4


def patch_info(original, positions, title, description, race=None, *, multiplayer=False):
    if struct.unpack_from("<I", original)[0] != 25:
        raise ValueError("Expected the classic TFT map information format (version 25).")
    offset = 12
    metadata = []
    for _ in range(4):
        end = original.index(0, offset) + 1
        metadata.append(original[offset:end])
        offset = end

    dimensions_end = offset + 56
    flags = struct.unpack_from("<I", original, dimensions_end)[0]
    flags = (flags & ~0x06) | 0x60  # Custom fixed teams, without melee lobby placement.
    dataset = dimensions_end + 9
    for _ in range(4):
        dataset = original.index(0, dataset) + 1
    player_offset = dataset + 4
    for _ in range(4):
        player_offset = original.index(0, player_offset) + 1
    player_offset = original.index(0, player_offset + 24) + 6

    count = struct.unpack_from("<I", original, player_offset)[0]
    if count != 8:
        raise ValueError(f"Expected eight source slots, found {count}.")
    offset = player_offset + 4
    for _ in range(count):
        offset = original.index(0, offset + 16) + 17
    forces = struct.unpack_from("<I", original, offset)[0]
    offset += 4
    for _ in range(forces):
        offset = original.index(0, offset + 8) + 1

    count = len(positions)
    result = bytearray(original[:12])
    recommended = "2-8 players" if multiplayer else f"1 human + {count - 1} AI"
    result += cstring(title) + metadata[1] + cstring(description) + cstring(recommended)
    result += original[12 + sum(map(len, metadata)):dimensions_end] + ints(flags)
    result += original[dimensions_end + 4:dataset] + ints(2) + original[dataset + 4:player_offset]
    result += ints(count)
    for slot, (x, y) in enumerate(positions):
        if multiplayer:
            result += ints(slot, 1, 0, 1)
            result += cstring(f"Player {slot + 1}")
        else:
            result += ints(slot, 1 if slot == 0 else 2, slot_race(slot, race) + 1 if slot == 0 else 0, 1)
            result += cstring("Player" if slot == 0 else f"Computer {slot}")
        result += struct.pack("<ffII", x, y, 0, 0)
    result += ints(count)
    for slot in range(count):
        result += ints(0, 1 << slot) + cstring(f"Team {slot + 1}")
    result += original[offset:]
    return bytes(result), flags


def campaign_script(stage):
    if not stage:
        return "function APStageCheck takes integer index returns boolean\n    return index <= 17\nendfunction\n" \
               "function APArmyChecks takes nothing returns nothing\nendfunction"
    enabled = sorted(CAMPAIGN["stage_checks"](stage))
    conditions = " or ".join(f"index == {index}" for index in enabled)
    lines = ["function APStageCheck takes integer index returns boolean", f"    return {conditions}", "endfunction",
             "function APArmyChecks takes nothing returns nothing", "    local group units = CreateGroup()",
             "    local unit target", "    local integer kind", "    local integer level", "    local integer workers = 0",
             "    local integer buildings = 0", "    local integer heroes = 0", "    local integer army = 0"]
    goals = CAMPAIGN["stage_army_checks"](stage)
    requirements = dict.fromkeys((kind, level) for _, units, _ in goals.values() for kind, level, _ in units)
    names = {key: f"unitCount{number}" for number, key in enumerate(requirements, 1)}
    lines.extend(f"    local integer {name} = 0" for name in names.values())
    lines.extend(["    call GroupEnumUnitsOfPlayer(units, Player(0), null)", "    loop",
                  "        set target = FirstOfGroup(units)", "        exitwhen target == null",
                  "        call GroupRemoveUnit(units, target)",
                  "        if GetWidgetLife(target) > 0.405 and not IsUnitIllusion(target) and not APIsFieldUnit(target) then",
                  "            set kind = GetUnitTypeId(target)", "            set level = GetHeroLevel(target)",
                  "            if IsUnitType(target, UNIT_TYPE_PEON) then", "                set workers = workers + 1",
                  "            elseif IsUnitType(target, UNIT_TYPE_STRUCTURE) then", "                set buildings = buildings + 1",
                  "            elseif IsUnitType(target, UNIT_TYPE_HERO) then", "                set heroes = heroes + 1",
                  "            elseif not IsUnitType(target, UNIT_TYPE_SUMMONED) then", "                set army = army + 1",
                  "            endif"])
    for (kind, level), name in names.items():
        lines.extend([f"            if kind == '{kind}' and level >= {level} then",
                      f"                set {name} = {name} + 1", "            endif"])
    lines.extend(["        endif", "    endloop", "    call DestroyGroup(units)", "    set units = null"])
    for index, (_, units, upgrades) in goals.items():
        checks = [f"{names[kind, level]} >= {count}" for kind, level, count in units]
        checks.extend(f"GetPlayerTechCountSimple('{kind}', Player(0)) >= {level}" for kind, level in upgrades)
        lines.extend([f"    if {' and '.join(checks)} then", f"        call APCheck({index})", "    endif"])
    if 22 in enabled:
        lines.extend(["    if workers >= 12 then", "        call APCheck(22)", "    endif"])
    metrics = {
        "supply": "GetPlayerState(Player(0), PLAYER_STATE_RESOURCE_FOOD_USED)",
        "gold": "GetPlayerState(Player(0), PLAYER_STATE_RESOURCE_GOLD)",
        "lumber": "GetPlayerState(Player(0), PLAYER_STATE_RESOURCE_LUMBER)",
        "creeps": "apCreepsDefeated", "enemy": "apBuildingsDestroyed",
        "workers": "workers", "buildings": "buildings", "heroes": "heroes", "army": "army",
    }
    for index, (_, metric, threshold) in CAMPAIGN["stage_field_checks"](stage).items():
        lines.extend([f"    if {metrics[metric]} >= {threshold} then", f"        call APCheck({index})", "    endif"])
    lines.append("endfunction")
    return "\n".join(lines)


def tech_script(stage):
    lines = ["function APSetupTech takes nothing returns nothing"]
    if stage:
        catalog = CHAPTER_UNLOCKS[stage - 1]
        lines.append(f"    set apTechCount = {len(catalog)}")
        for index, unlock in enumerate(catalog, 1):
            lines.extend((f"    set apTechCode[{index}] = '{unlock.code}'",
                          f"    set apTechCap[{index}] = {unlock.cap}",
                          f'    set apTechName[{index}] = "{unlock.name}"'))
            if unlock.mercenary_level:
                lines.append(f"    set apTechMercenaryLevel[{index}] = {unlock.mercenary_level}")
    lines.append("endfunction")
    return TECH_UNLOCKS.read_text().replace("// Tech catalog.", "\n".join(lines))


def patch_script(source, positions, title, description, stage=0, race=None):
    declarations = (
        "globals\n    integer apLink = 0\n    boolean array apChecks\n"
        "    boolean array apRewarded\n    integer apRewardMask = 0\n"
        "    integer apTrapAck = 0\n    integer apRace = 0\n"
        "    boolean apRestarting = false\n    integer apMatchId = 0\n"
        "    integer apHeroDeaths = 0\n    integer apDeathLinkAck = 0\n"
        "    unit apDeathLinkVictim = null\n    integer apBuildingsDestroyed = 0\n"
        "    integer apCreepsDefeated = 0\n"
        f"    constant integer apStage = {stage}\n"
        "    integer apResult = 0\n    integer apSupplyAck = 0\n    integer apNoticeAck = 0\n    integer apCommandSerial = 0\n"
        "    group apRaidUnits = null\n    timer apRaidTimer = null\n"
        "    integer array apRaidQueue\n    integer apRaidsPending = 0\n"
        "    integer apRaidDifficulty = 0\n    integer apRaidWait = 0\n    integer apRaidTicks = 0\n"
        "    integer apRaidAge = 0\n"
        "    integer apNextRaid = 0\n"
        "    unit array apRaidMember\n"
        "    real apRaidTargetX = 0.0\n    real apRaidTargetY = 0.0\n"
        "    real apRaidStartX = 0.0\n    real apRaidStartY = 0.0\n"
        "    unit apCaravan = null\n    integer apCaravanUntil = 0\n"
        "    unit apMercenaryA = null\n    unit apMercenaryB = null\n"
        "    boolean apFirstFieldEvent = true\n    integer apFieldEvent = 0\n"
        "    integer apNextFieldEvent = 0\n"
        "    quest apFactionAllyQuest = null\n"
        "    integer apFactionHero = 0\n    integer apFactionCaster = 0\n"
        "    integer apFactionHeavy = 0\n    integer apFactionAlly = 0\n"
        "    integer apTechCount = 0\n    integer apTechLocks = -1\n    integer apTechOwned = 0\n"
        "    integer array apTechCode\n    integer array apTechCap\n    integer array apTechNormal\n"
        "    integer array apTechMercenaryLevel\n"
        "    string array apTechName\n    quest apTechQuest = null\n"
        "    integer apBotSeed = 0\n    integer array apBotRace\n"
        "    integer apMercenarySeed = 0\n    integer array apMercenaryRoster\n"
        "    integer array apMercenaryRosterSize\n"
        "    group apMercenaryCamps = null\n"
        "    integer apMercenarySeconds = 0\n"
        "    integer apMercenaryStockLevel = 0\n"
        "    integer array apMercenaryFirstStock\n    integer array apMercenaryContract\n"
        "    boolean array apMercenaryAccess\n    boolean array apMercenaryListed\n"
        "    fogmodifier apFog = null\n    timer apFogTimer = null\n    timer apFogCaptureTimer = null\n"
        "    boolean apFogCapturing = false\n    real apFogNextY = 0.0\n"
        "    integer apFogRunCount = 0\n    real array apFogRunX1\n    real array apFogRunX2\n    real array apFogRunY"
    )
    source, globals_count = re.subn(r"(?m)^globals[ \t]*$", declarations, source, count=1)
    marker = "function Trig_Melee_Initialization_Actions takes nothing returns nothing"
    if globals_count != 1 or source.count(marker) != 1 or "call MeleeInitVictoryDefeat(" not in source:
        raise ValueError("Missing expected Deadlock melee initialization.")
    trap_script = FIELD_TRAPS.read_text().replace("// Local field events.", FIELD_EVENTS.read_text())
    ap_script = SCRIPT.read_text().replace("// Trap handlers.", trap_script + "\n\n" + TRAPS.read_text())
    ap_script = ap_script.replace("// Faction allies.", FACTION_ALLIES.read_text())
    ap_script = ap_script.replace("// Tech unlocks.", tech_script(stage))
    ap_script = ap_script.replace("// Mercenaries.", MERCENARIES.read_text().replace(
        "// Mercenary rosters.", mercenary_roster_script()))
    stage_script, army_script = campaign_script(stage).split("\nfunction APArmyChecks", 1)
    ap_script = ap_script.replace("// Stage checks.", stage_script).replace("// Army checks.", "function APArmyChecks" + army_script)
    source = source.replace(marker, ap_script + "\n\n" + BOT_RACES.read_text() + "\n\n" + marker, 1)
    source = re.sub(r"(?m)^(    call MeleeStartingUnits\([^\n]*)$", r"\1\n    call APRestoreRace()", source, count=1)
    source = re.sub(r"(?m)^(    call MeleeInitVictoryDefeat\([^\n]*)$", r"    call APInit()\n\1", source, count=1)
    source, replaced = re.subn(
        r"(?ms)^function InitCustomPlayerSlots takes.*?(?=^function main takes)", "", source, count=1
    )
    if replaced != 1 or not re.search(r"(?m)^function config takes", source):
        raise ValueError("Missing expected Deadlock player setup.")
    source = re.sub(r"(?ms)^function config takes.*?^endfunction\s*", "", source, count=1)

    count = len(positions)
    config = [
        "function config takes nothing returns nothing",
        f'    call SetMapName("{title}")',
        f'    call SetMapDescription("{description}")',
        f"    call SetPlayers({count})",
        f"    call SetTeams({count})",
        "    call SetGamePlacement(MAP_PLACEMENT_USE_MAP_SETTINGS)",
    ]
    for slot, (x, y) in enumerate(positions):
        player = f"Player({slot})"
        controller = "MAP_CONTROL_USER" if slot == 0 else "MAP_CONTROL_COMPUTER"
        config.extend([
            f"    call DefineStartLocation({slot}, {x:.1f}, {y:.1f})",
            f"    call SetPlayerStartLocation({player}, {slot})",
            f"    call ForcePlayerStartLocation({player}, {slot})",
            f"    call SetPlayerColor({player}, ConvertPlayerColor({slot}))",
            f"    call SetPlayerRaceSelectable({player}, {'true' if slot == 0 and race is None else 'false'})",
            f"    call SetPlayerController({player}, {controller})",
            f"    call SetPlayerSlotAvailable({player}, {controller})",
            f"    call SetPlayerTeam({player}, {slot})",
        ])
        if slot == 0:
            config.append(f"    call SetPlayerRacePreference({player}, RACE_PREF_{RACES[slot_race(slot, race)]})")
    config.append("    call APConfigureBotRaces()")
    return source + "\n".join([*config, "endfunction", ""])


def build_maps(source, output, smpq, scratch, stage=0, race=None):
    subprocess.run([smpq, "-x", str(source), "war3map.j", "war3map.w3i"], cwd=scratch, check=True)
    original_script = (scratch / "war3map.j").read_bytes().decode("latin-1").replace("\r\n", "\n")
    original_info = (scratch / "war3map.w3i").read_bytes()
    locations = {
        int(slot): (float(x), float(y))
        for slot, x, y in re.findall(r"DefineStartLocation\(\s*(\d+),\s*([-\d.]+),\s*([-\d.]+)", original_script)
    }
    if set(locations) != set(range(8)):
        raise ValueError("Expected a classic Deadlock map with eight starting positions.")

    names = []
    for count, selected in (STARTS.items() if not stage else [(8, STARTS[8])]):
        filename = CAMPAIGN["campaign_filename"](stage) if stage else f"({count})Deadlock-AP-FFA.w3x"
        title = Path(filename).stem if stage else f"Deadlock AP FFA ({count})"
        description = f"Archipelago solo free-for-all. One human and {count - 1} independent AI opponents."
        positions = [locations[slot] for slot in selected]
        info, flags = patch_info(original_info, positions, title, description, race)
        script = patch_script(original_script, positions, title, description, stage, race)
        (scratch / "war3map.w3i").write_bytes(info)
        (scratch / "war3map.w3u").write_bytes(mercenary_objects(bool(stage)))
        (scratch / "war3map.j").write_bytes(script.replace("\n", "\r\n").encode("latin-1"))
        destination = output / filename
        with tempfile.TemporaryDirectory(dir=output) as staging:
            staged = Path(staging) / destination.name
            shutil.copyfile(source, staged)
            subprocess.run(
                [smpq, "-a", "-f", str(staged), "war3map.j", "war3map.w3i", "war3map.w3u"],
                cwd=scratch, check=True
            )
            replace_map_header(staged, title, flags, count)
            staged.replace(destination)
        print(destination)
        names.append(filename)
    return names


def build_apworld(output):
    destination = output / f"{WORLD}.apworld"
    manifest = {
        "game": GAME,
        "world_version": "0.7.1",
        "version": 7,
        "compatible_version": 7,
        "minimum_ap_version": "0.6.8",
    }
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        for source in sorted((ROOT / WORLD).glob("*.py")):
            archive.write(source, f"{WORLD}/{source.name}")
        archive.writestr(f"{WORLD}/archipelago.json", json.dumps(manifest))
    (output / "Warcraft III FFA.yaml").write_text(
        f'name: WC3Player\ngame: "{GAME}"\n{GAME}:\n  progression_balancing: 0\n  campaign: true\n  campaign_order: linear\n  traps: true\n  death_link: true\n  raid_difficulty: 3\n',
        encoding="utf-8",
    )
    print(destination)


def add_map_script(map_path, script, smpq, scratch, extra_files=()):
    (scratch / "war3map.j").write_bytes(script.replace("\n", "\r\n").encode("latin-1"))
    subprocess.run([smpq, "-a", "-f", str(map_path), "war3map.j", *extra_files], cwd=scratch, check=True)


def build_hub_map(output, smpq, scratch, stages):
    source = output / "(8)Deadlock-AP-FFA.w3x"
    destination = scratch / "CampaignHub.w3x"
    title = "FFA Chapter Select"
    description = "Choose an Archipelago FFA chapter."
    shutil.copyfile(source, destination)
    subprocess.run([smpq, "-x", str(destination), "war3map.w3i"], cwd=scratch, check=True)
    info_path = scratch / "war3map.w3i"
    info, flags = patch_info(info_path.read_bytes(), [(-6592.0, 6400.0)], title, description, 0)
    info_path.write_bytes(info)
    functions = []
    for name, return_type, values in (
        ("APHubName", "string", [f'"{CAMPAIGN["chapter_title"](stage)}"' for stage in stages]),
        ("APHubTotal", "integer", [len(CAMPAIGN["stage_checks"](stage)) for stage in stages]),
    ):
        functions.append(f"function {name} takes integer stage returns {return_type}")
        for stage, value in zip(stages[:-1], values):
            keyword = "if" if stage == 1 else "elseif"
            functions.extend((f"    {keyword} stage == {stage} then", f"        return {value}"))
        functions.extend(("    endif", f"    return {values[-1]}", "endfunction"))
    script = CAMPAIGN_HUB.read_text().replace("// Chapter names.", "\n".join(functions))
    add_map_script(destination, script, smpq, scratch, ("war3map.w3i",))
    replace_map_header(destination, title, flags, 1)
    return destination.name


def build_campaign_match(source, destination, smpq, scratch):
    shutil.copyfile(source, destination)
    subprocess.run([smpq, "-x", "-f", str(destination), "war3map.j"], cwd=scratch, check=True)
    script = (scratch / "war3map.j").read_text(encoding="latin-1")
    marker = "function Trig_Melee_Initialization_Actions takes nothing returns nothing"
    if script.count(marker) != 1:
        raise ValueError(f"Missing FFA melee initialization in {source.name}.")
    script = script.replace(marker, CAMPAIGN_MATCH.read_text() + "\n" + marker)
    script, updated = re.subn(r"call MeleeInitVictoryDefeat\( *\)", "call APCampaignInit()", script)
    if updated != 1:
        raise ValueError(f"Missing FFA victory rules in {source.name}.")
    add_map_script(destination, script, smpq, scratch)


def build_campaign(output, smpq, scratch):
    title = CAMPAIGN["CAMPAIGN_TITLE"]
    description = "Open Chapter Select to play four Archipelago FFA chapters."
    stages = range(1, len(CAMPAIGN["STAGES"]) + 1)
    filenames = [f"Chapter{stage:02d}.w3x" for stage in stages]
    hub = build_hub_map(output, smpq, scratch, stages)
    strings = []

    def trigger_string(value):
        strings.append(value)
        return cstring(f"TRIGSTR_{len(strings):03d}")

    info = bytearray(ints(1, 1, 6061))
    for value in (title, "Normal", "Archipelago FFA", description):
        info += trigger_string(value)
    info += ints(1, 3) + cstring("") + cstring("")  # Selectable difficulty, Undead background.
    info += ints(0) + cstring("")  # Default ambient sound.
    info += struct.pack("<Ifff4BI", 0, 1000.0, 10000.0, 0.0, 0, 0, 0, 255, 2)
    info += ints(1, 1) + trigger_string("Archipelago FFA") + trigger_string("Chapter Select") + cstring(hub)
    info += ints(len(filenames) + 1) + cstring("") + cstring(hub)
    for stage, name in zip(stages, filenames):
        info += cstring("") + cstring(name)
        build_campaign_match(output / CAMPAIGN["campaign_filename"](stage), scratch / name, smpq, scratch)
    (scratch / "war3campaign.w3f").write_bytes(info)
    (scratch / "war3campaign.wts").write_text(
        "\r\n".join(f"STRING {index}\r\n{{\r\n{value}\r\n}}\r\n" for index, value in enumerate(strings, 1)),
        encoding="ascii",
    )
    mpq = scratch / "campaign.mpq"
    subprocess.run([smpq, "-c", "-M", "1", "-m", "32", str(mpq), "war3campaign.w3f", "war3campaign.wts"],
                   cwd=scratch, check=True)
    # Warcraft opens campaign maps as nested MPQ archives directly in the parent file.
    subprocess.run([smpq, "-a", "-C", "none", str(mpq), hub, *filenames], cwd=scratch, check=True)

    header = (b"HM3W" + ints(0) + cstring(title) + ints(1, 1)).ljust(512, b"\0")
    destination = output / CAMPAIGN["CAMPAIGN_ARCHIVE"]
    with tempfile.TemporaryDirectory(dir=output) as staging:
        staged = Path(staging) / destination.name
        with staged.open("wb") as stream, mpq.open("rb") as archive:
            stream.write(header)
            shutil.copyfileobj(archive, stream)
        staged.replace(destination)
    print(destination)
    return destination.name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="path to the installed (8)Deadlock.w3x")
    parser.add_argument("--smpq", default="smpq", help="path to the smpq command")
    parser.add_argument("--output", type=Path, default=ROOT / "release")
    args = parser.parse_args()
    smpq = shutil.which(args.smpq)
    if smpq is None:
        parser.error("smpq was not found. Install it or pass --smpq with its path.")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    smpq = str(Path(smpq).resolve())
    source = args.source.resolve()
    with tempfile.TemporaryDirectory(dir=output) as scratch:
        maps = build_maps(source, output, smpq, Path(scratch))
    for stage, (terrain, race, _) in enumerate(CAMPAIGN["STAGES"], 1):
        campaign_source = source if stage == 1 else source.with_name(f"(8){terrain}.w3x")
        with tempfile.TemporaryDirectory(dir=output) as scratch:
            maps.extend(build_maps(campaign_source, output, smpq, Path(scratch), stage, race))
    with tempfile.TemporaryDirectory(dir=output) as scratch:
        maps.append(build_campaign(output, smpq, Path(scratch)))
    build_apworld(output)
    with zipfile.ZipFile(output / "Warcraft-III-AP-FFA.zip", "w", zipfile.ZIP_DEFLATED) as release:
        for name in maps:
            release.write(output / name, name)
        release.write(output / f"{WORLD}.apworld", f"{WORLD}.apworld")
        release.write(output / f"{GAME}.yaml", f"{GAME}.yaml")
        release.write(ROOT / "README.md", "README.md")


if __name__ == "__main__":
    main()
