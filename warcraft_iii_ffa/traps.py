import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .data import TRAP_IDS, TRAPS


TRAP_KINDS = {TRAP_IDS[name]: kind for kind, name in TRAPS.items()}


def game_command(link, sequence, kind):
    if kind <= 4:
        return f"884{link:06d}{sequence:06d}{kind}"
    return f"886{link:06d}{sequence:06d}{kind:02d}"


def deathlink_command(link, sequence):
    return f"885{link:06d}{sequence:06d}"


def reward_command(link, kind):
    return f"887{link:06d}{kind:02d}"


def supplies_command(link, total, baseline):
    return f"888{link:06d}{total:03d}{baseline:03d}"



def find_xdotool():
    local = Path(sys.executable).resolve().parent / "libexec" / "xdotool"
    if local.is_file() and os.access(local, os.X_OK):
        return str(local)
    return shutil.which("xdotool")


def send_to_game(command):
    """Enter a numeric command in the focused Warcraft III Wine window."""
    xdotool = find_xdotool()
    if not xdotool or not os.environ.get("DISPLAY") or not re.fullmatch(
        r"(?:884[0-9]{12}[1-4]|885[0-9]{12}|886[0-9]{12}(?:0[5-9]|1[0-2])|887[0-9]{6}0[1-9]"
        r"|888[0-9]{12})", command
    ):
        return False
    try:
        found = subprocess.check_output(
            [xdotool, "search", "--onlyvisible", "--class", r"^(war3|warcraft iii)([.]exe)?$"],
            stderr=subprocess.DEVNULL, text=True, timeout=1,
        )
        focused = subprocess.check_output(
            [xdotool, "getwindowfocus"], stderr=subprocess.DEVNULL, text=True, timeout=1,
        ).strip()
        if focused not in found.split():
            return False
        title = subprocess.check_output(
            [xdotool, "getwindowname", focused], stderr=subprocess.DEVNULL, text=True, timeout=1,
        ).strip()
        if not re.fullmatch(r"Warcraft III®?(?:[: –-].*)?", title):
            return False
        subprocess.run(
            [xdotool, "key", "--window", focused, "--delay", "6", "Return", *command, "Return"],
            stderr=subprocess.DEVNULL, check=True, timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return True
