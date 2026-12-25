"""Build the single-player Naga experiment from the local eight-player FFA map."""

import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from build import ROOT, add_map_script, cstring, ints, patch_info, replace_map_header


TITLE = "Naga FFA Prototype"
DESCRIPTION = "Playable Naga against seven melee computers. Experimental economy and tech tree."


def altar_objects():
    # Use the campaign Sea Witch, whose training does not require a standard-race altar.
    altar = b"nnad\0\0\0\0" + ints(1) + b"utra" + ints(3) + cstring("Hvsh") + b"nnad"
    hero = b"Hvsh\0\0\0\0" + ints(1) + b"ufoo" + ints(0, 5) + b"Hvsh"
    return ints(2, 2) + altar + hero + ints(0)


def build_naga(source, output, smpq):
    output.mkdir(parents=True, exist_ok=True)
    target = output / f"{TITLE}.w3x"
    with tempfile.TemporaryDirectory(dir=output) as folder:
        scratch = Path(folder)
        staged = scratch / target.name
        shutil.copyfile(source, staged)
        subprocess.run([smpq, "-x", str(staged), "war3map.j", "war3map.w3i"], cwd=scratch, check=True)
        script = (scratch / "war3map.j").read_text(encoding="latin-1")
        positions = [(float(x), float(y)) for x, y in re.findall(
            r"DefineStartLocation\(\d+, ([-\d.]+), ([-\d.]+)\)", script)]
        if len(positions) != 8:
            raise ValueError("Use the eight-player Archipelago Deadlock map for the prototype.")
        info_file = scratch / "war3map.w3i"
        info, flags = patch_info(info_file.read_bytes(), positions, TITLE, DESCRIPTION, 0)
        info_file.write_bytes(info)
        (scratch / "war3map.w3u").write_bytes(altar_objects())
        script = script.replace("globals\n", "globals\n    boolean apNagaTempleLost = false\n", 1)
        script = script.replace("return kind == 'htow'", "return kind == 'nntt' or kind == 'htow'", 1)
        initialization = "function Trig_Melee_Initialization_Actions takes nothing returns nothing"
        script = script.replace(initialization, (ROOT / "map" / "naga_start.j").read_text() + "\n" + initialization, 1)
        script = script.replace("    call APRestoreRace()", "    call APRestoreRace()\n    call APNagaStart()", 1)
        script = script.replace("    call APInitFactionAlly()\n", "", 1)
        script, count = re.subn(r"call MeleeInitVictoryDefeat\( *\)", "call MeleeInitVictoryDefeat()\n    call APNagaMeleeInit()", script)
        if count != 1:
            raise ValueError("Prototype needs the normal melee victory rules.")
        script = script.replace("local integer nextRace = ModuloInteger(apRace - 1 + GetRandomInt(1, 3), 4) + 1",
                                "local integer nextRace = 1", 1)
        script = script.replace("SetPlayerRaceSelectable(Player(0), true)", "SetPlayerRaceSelectable(Player(0), false)", 1)
        script = re.sub(r'SetMapName\("[^"]+"\)', f'SetMapName("{TITLE}")', script, count=1)
        script = re.sub(r'SetMapDescription\("[^"]+"\)', f'SetMapDescription("{DESCRIPTION}")', script, count=1)
        add_map_script(staged, script, smpq, scratch, ("war3map.w3i", "war3map.w3u"))
        replace_map_header(staged, TITLE, flags, len(positions))
        staged.replace(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "release" / "(8)Deadlock-AP-FFA.w3x")
    parser.add_argument("--output", type=Path, default=ROOT / "prototype")
    parser.add_argument("--smpq", default="smpq")
    args = parser.parse_args()
    smpq = shutil.which(args.smpq)
    if smpq is None:
        parser.error("smpq was not found.")
    print(build_naga(args.source.resolve(), args.output.resolve(), str(Path(smpq).resolve())))
