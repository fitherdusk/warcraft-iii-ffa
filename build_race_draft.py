"""Build the standalone multiplayer race draft from an eight-player melee map."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

from build import ROOT, add_map_script, patch_info, replace_map_header
from mercenaries import object_data

TITLE = "Last Man Standing - Eight Races"
DESCRIPTION = "Eight races. Draft after loading. Up to eight human or computer players."
STANDARD = ("Human", "Orc", "Undead", "Night Elf")


@dataclass(frozen=True)
class Faction:
    name: str
    prefix: str
    hall: tuple[str, str, str]
    hall_name: str
    worker: str
    worker_name: str
    housing: str
    altar: str
    barracks: str
    casters: str
    tower: str
    hero: str
    hero_name: str
    weapons: tuple[str, str]
    fighters: tuple[tuple[str, str, int, int, int, int, int], ...]


# Source unit, display name, production building (0/1), tier, gold, lumber, food.
FACTIONS = (
    Faction("Naga", "qN", ("nntt", "nntt", "nntt"), "Temple of Tides", "nmpe", "Mur'gul Slave",
            "nnfm", "nnad", "nnsg", "nnsa", "nntg", "Hvsh", "Lady Vashj", ("Rnat", "Rnam"), (
                ("nnmg", "Mur'gul Reaver", 0, 1, 125, 0, 2),
                ("nsnp", "Snap Dragon", 0, 1, 170, 20, 3),
                ("nmyr", "Naga Myrmidon", 0, 2, 255, 55, 4),
                ("nhyc", "Dragon Turtle", 0, 2, 225, 60, 4),
                ("nnsw", "Naga Siren", 1, 2, 155, 30, 3),
                ("nwgs", "Couatl", 1, 3, 250, 45, 4),
                ("nnrg", "Naga Royal Guard", 0, 3, 400, 150, 7),
            )),
    Faction("Draenei", "qD", ("ndh2", "ndh2", "ndh2"), "Draenei Haven", "ndrl", "Draenei Laborer",
            "ndh0", "ndch", "ndh3", "ndh4", "nbt2", "Naka", "Akama", ("Rhme", "Rhar"), (
                ("ndrn", "Draenei Vindicator", 0, 1, 205, 15, 3),
                ("ndrt", "Draenei Stalker", 0, 1, 170, 20, 3),
                ("ncat", "Draenei Demolisher", 0, 2, 220, 60, 4),
                ("ndrh", "Draenei Harbinger", 1, 2, 160, 30, 3),
                ("ndrs", "Draenei Seer", 1, 3, 250, 55, 4),
                ("ndsa", "Draenei Salamander", 0, 3, 260, 65, 4),
            )),
    Faction("Chaos Orc", "qC", ("ogre", "ostr", "ofrt"), "Fel Orc Hall", "ncpn", "Fel Orc Peon",
            "ocbw", "oalt", "obar", "osld", "owtw", "Nmag", "Magtheridon", ("Rome", "Roar"), (
                ("nchg", "Fel Orc Grunt", 0, 1, 200, 0, 3),
                ("ohun", "Fel Orc Headhunter", 0, 1, 145, 20, 2),
                ("nchr", "Fel Orc Raider", 0, 2, 200, 40, 3),
                ("ocat", "Fel Orc Demolisher", 0, 2, 220, 55, 4),
                ("nchw", "Fel Orc Warlock", 1, 2, 200, 40, 3),
                ("nckb", "Fel Orc Kodo Beast", 0, 3, 270, 65, 4),
                ("otau", "Fel Orc Tauren", 0, 3, 300, 80, 5),
            )),
    Faction("Satyr", "qS", ("nctl", "ncta", "ncte"), "Corrupted Grove", "nsty", "Satyr Forager",
            "ncmw", "ndmg", "ncaw", "edob", "ncap", "Ekee", "Satyr Corruptor", ("Resm", "Rema"), (
                ("nsty", "Satyr Skirmisher", 0, 1, 120, 0, 2),
                ("nsat", "Satyr Trickster", 0, 1, 140, 20, 2),
                ("nsts", "Satyr Shadowdancer", 1, 2, 200, 35, 3),
                ("nenp", "Poison Treant", 0, 2, 210, 35, 3),
                ("nstl", "Satyr Soulstealer", 1, 2, 275, 55, 4),
                ("nenf", "Corrupted Enforcer", 0, 3, 280, 70, 5),
                ("nsth", "Satyr Hellcaller", 1, 3, 400, 110, 6),
            )),
)

GLOBALS = """
    boolean draftStarted = false
    boolean array draftAlive
    integer draftParticipants = 0
    integer array draftPick
    integer array draftHall
    integer array draftWorker
    integer array draftHero
    string array draftName
    button array draftButton
    dialog draftDialog = null
    timer draftClock = null
    timerdialog draftClockWindow = null
"""


def raw(faction, index):
    return f"{faction.prefix}{index:02d}"


def hero_id(faction):
    return raw(faction, 9).capitalize()


def faction_objects(faction):
    units = []
    satyr_model = r"units\creeps\Satyr\Satyr.mdl"
    satyr_icon = r"ReplaceableTextures\CommandButtons\BTNSatyr.blp"
    p = faction.prefix

    def add(base, code, name, **fields):
        profile = {"unam": name, "utip": name, "utub": name, **fields}
        units.append(object_data(base, code, profile))

    attack, armor = faction.weapons
    upgrades = f"{attack},{armor}"
    for tier, base in enumerate(faction.hall):
        upgrade = raw(faction, tier + 1) if tier < 2 else ""
        # The engine charges the difference between town hall upgrade levels.
        gold, lumber = ((385, 180), (700, 370), (1025, 560))[tier]
        add(base, raw(faction, tier), f"{faction.hall_name} (Tier {tier + 1})", utra=raw(faction, 3),
            uupt=upgrade, ufma=11, ugol=gold, ulum=lumber, ubld=(120, 140, 140)[tier],
            uhpm=(1500, 2000, 2500)[tier], ureq="", utyp="townhall",
            udep=",".join(raw(faction, other) for other in range(tier + 1, 3)),
            uabi="Abdl,Argl", ures=upgrades)

    worker = {"uabi": "Ahar,Arep", "utyp": "peon", "ubld": 15, "ugol": 75, "ulum": 0, "ufoo": 1,
              "uhpm": 250, "ubui": ",".join(raw(faction, k) for k in (0, 4, 5, 6, 7, 8))}
    if p == "qN":
        worker["uabi"] = "ANha,Arep"
    add(faction.worker, raw(faction, 3), faction.worker_name, **worker)
    add(faction.housing, raw(faction, 4), "Supply Post", ufma=10, ugol=100, ulum=30,
        uhpm=540, ubld=45, ureq="", ubpx=0, ubpy=1)
    add(faction.altar, raw(faction, 5), f"{faction.name} Altar", utra=hero_id(faction),
        ufma=0, ugol=180, ulum=50, uhpm=950, ubld=60, ureq="", uabi="", ubpx=1, ubpy=1)
    for group, base in enumerate((faction.barracks, faction.casters)):
        recruits = [raw(faction, 10 + i) for i, unit in enumerate(faction.fighters) if unit[2] == group]
        add(base, raw(faction, 6 + group), ("Barracks", "Spell Hall")[group], utra=",".join(recruits),
            ufma=0, ugol=150 + group * 15, ulum=55 + group * 25, uhpm=1050 - group * 150,
            ubld=60, uabi="", ures="", ureq=raw(faction, 1) if group else "", ubpx=2 + group, ubpy=1)
    tower = {"ugol": 125, "ulum": 75, "uhpm": 500, "ubld": 50, "ureq": raw(faction, 6), "ubpx": 0, "ubpy": 2}
    if p == "qS":
        tower["uabi"] = ""
    add(faction.tower, raw(faction, 8), f"{faction.name} Guard Tower", **tower)

    hero = {"ugol": 425, "ulum": 100, "ufoo": 5, "ubld": 55, "ureq": "", "urq1": "", "urq2": "",
            "ubpx": 0, "ubpy": 0}
    if p == "qS":
        hero.update(umdl=satyr_model, uico=satyr_icon)
    add(faction.hero, hero_id(faction), faction.hero_name, **hero)

    slots = [0, 0]
    for index, (base, name, group, tier, gold, lumber, food) in enumerate(faction.fighters):
        button = slots[group]
        slots[group] += 1
        add(base, raw(faction, 10 + index), name, ugol=gold, ulum=lumber, ufoo=food, ubld=22 + 9 * tier,
            ureq=raw(faction, tier - 1) if tier > (2 if group else 1) else "",
            udep="", upgr=upgrades, ubpx=button % 4, ubpy=button // 4)
    return units


def objects():
    custom = [unit for faction in FACTIONS for unit in faction_objects(faction)]
    return struct.pack("<III", 2, 0, len(custom)) + b"".join(custom)


def definitions():
    lines = ["function DraftDefineRaces takes nothing returns nothing"]
    for number, name in enumerate((*STANDARD, *(f.name for f in FACTIONS)), 1):
        lines.append(f'    set draftName[{number}] = "{name}"')
    for number, faction in enumerate(FACTIONS, 5):
        lines.extend((f"    set draftHall[{number}] = '{raw(faction, 0)}'",
                      f"    set draftWorker[{number}] = '{raw(faction, 3)}'",
                      f"    set draftHero[{number}] = '{hero_id(faction)}'"))
    lines.append("endfunction")
    return "\n".join(lines)


def patch_script(script):
    script = script.replace("globals\n", "globals\n" + GLOBALS, 1)
    marker = "function Trig_Melee_Initialization_Actions takes nothing returns nothing"
    if script.count(marker) != 1:
        raise ValueError("The map must use the standard melee initialization.")
    draft = (ROOT / "map/race_draft.j").read_text().replace("// Race definitions.", definitions())
    start = script.index(marker)
    end = script.index("endfunction", start)
    initialization = re.sub(
        r"(?m)^    call Melee(?:StartingHeroLimit|GrantHeroItems|StartingResources|StartingUnits|StartingAI|InitVictoryDefeat)\( *\)\n",
        "", script[start:end],
    )
    script = script[:start] + draft + "\n" + initialization + script[end:]
    script = re.sub(r"(    call MeleeClearExcessUnits\( *\))", r"\1\n    call SetMapFlag(MAP_LOCK_ALLIANCE_CHANGES, true)\n    call TimerStart(CreateTimer(), 0.10, false, function DraftOpen)", script, count=1)
    script = re.sub(r"(SetPlayerRacePreference\( Player\(\d+\), )RACE_PREF_\w+", r"\1RACE_PREF_RANDOM", script)
    script = re.sub(r"(SetPlayerRaceSelectable\( Player\(\d+\), )true", r"\1false", script)
    script = re.sub(r"SetPlayerTeam\( Player\((\d+)\), 0 \)", r"SetPlayerTeam( Player(\1), \1 )", script)
    script = script.replace("call InitGenericPlayerSlots(  )", "call InitCustomTeams(  )")
    script = script.replace("MAP_PLACEMENT_TEAMS_TOGETHER", "MAP_PLACEMENT_USE_MAP_SETTINGS")
    return script


def build(source, output, smpq):
    output.mkdir(parents=True, exist_ok=True)
    target = output / f"(8){TITLE}.w3x"
    with tempfile.TemporaryDirectory(dir=output) as folder:
        scratch = Path(folder)
        staged = scratch / target.name
        shutil.copyfile(source, staged)
        subprocess.run([smpq, "-x", str(staged), "war3map.j", "war3map.w3i"], cwd=scratch, check=True)
        script = (scratch / "war3map.j").read_text(encoding="latin-1")
        positions = [(float(x), float(y)) for x, y in re.findall(
            r"DefineStartLocation\(\s*\d+,\s*([-\d.]+),\s*([-\d.]+)\s*\)", script)]
        if len(positions) != 8:
            raise ValueError("Expected an eight-player melee map.")
        metadata = scratch / "war3map.w3i"
        info, flags = patch_info(metadata.read_bytes(), positions, TITLE, DESCRIPTION, multiplayer=True)
        metadata.write_bytes(info)
        (scratch / "war3map.w3u").write_bytes(objects())
        add_map_script(staged, patch_script(script), smpq, scratch, ("war3map.w3i", "war3map.w3u"))
        replace_map_header(staged, TITLE, flags, len(positions))
        staged.replace(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "release")
    parser.add_argument("--smpq", default="smpq")
    args = parser.parse_args()
    smpq = shutil.which(args.smpq)
    if smpq is None:
        parser.error("smpq was not found.")
    print(build(args.source.resolve(), args.output.resolve(), str(Path(smpq).resolve())))
