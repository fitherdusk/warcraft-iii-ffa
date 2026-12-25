"""Build the random mercenary contracts and their recruitable units."""

import struct


# Gold, lumber, first availability (seconds), and restock (seconds).
# Values are from the local EchoIslesAlltherandom.w3x (21 March 2023).
BALANCE = {
    3: (200, 20, 180, 120),
    4: (275, 40, 300, 150),
    5: (350, 70, 420, 180),
    6: (500, 100, 600, 300),
    7: (700, 150, 800, 360),
    8: (1000, 230, 1000, 420),
    9: (1400, 350, 1300, 600),
    10: (1900, 500, 1800, 900),
}

ROSTERS = {
    3: ("nftt", "nogr", "ngnw", "nhrr", "nrdk", "ntkh"),
    4: ("nfsh", "nftb", "nfrs", "ncim", "nmsn", "ners"),
    5: ("nomg", "nogm", "nlds", "nsog", "nhrh", "nwzg"),
    6: ("ngst", "nhyd", "nadk", "nftk", "nbds", "nfor"),
    7: ("nbld", "nfrg", "nogl", "nhrq", "nnwq", "ntrg"),
    8: ("nfra", "nbdo", "nmgr", "nsgb", "ncnk", "nfot"),
    9: ("nggr", "nerw", "nsgg", "nsrw", "nstw", "nwna"),
    10: ("nahy", "nbwm", "ndqs", "nfod", "nmgd", "ntrd"),
}

CAMPS = ("nmer", "nmr4", "nmr8", "nmrc")
GATED_LEVELS = (8, 9, 10)


def contract_code(level):
    return f"apM{level - 3}"


def recruit_code(level, index):
    return f"m{level:02d}{index}"


def object_data(base, new, fields):
    original_id = base.encode("ascii")
    new_id = new.encode("ascii") if new else bytes(4)
    result = bytearray(original_id + new_id + struct.pack("<I", len(fields)))
    for field, value in fields.items():
        result.extend(field.encode("ascii"))
        result.extend(struct.pack("<I", 3 if isinstance(value, str) else 0))
        if isinstance(value, str):
            result.extend(value.encode("ascii") + b"\0")
        else:
            result.extend(struct.pack("<i", value))
        result.extend(new_id if new else original_id)
    return bytes(result)


def mercenary_objects(campaign):
    stock = ",".join(contract_code(level) for level in BALANCE if not campaign or level not in GATED_LEVELS)
    camp_fields = {"useu": stock}
    if campaign:
        camp_fields["uabi"] = "Ane2,Avul,Asud"
    camps = [object_data(camp, None, camp_fields) for camp in CAMPS]
    recruits = []
    for level, (gold, lumber, start, restock) in BALANCE.items():
        button = level - 3
        contract = {
            "unam": f"Random Level {level} Mercenary",
            "utip": f"Hire Random Level {level} Mercenary",
            "utub": f"Recruit one random level {level} neutral combat unit. Uses {level} food.",
            "uico": r"ReplaceableTextures\CommandButtons\BTNMercenaryCamp.blp",
            "ugol": gold, "ulum": lumber, "ufoo": level, "ulev": level,
            "usma": 1, "usst": start, "usrg": restock,
            "ubpx": button % 4, "ubpy": button // 4,
            "usnd": "", "uabi": "",
        }
        recruits.append(object_data("nech", contract_code(level), contract))
        for index, base in enumerate(ROSTERS[level]):
            recruits.append(object_data(base, recruit_code(level, index), {"ufoo": level}))
    return (struct.pack("<II", 2, len(camps)) + b"".join(camps)
            + struct.pack("<I", len(recruits)) + b"".join(recruits))


def mercenary_roster_script():
    lines = ["function APSetupMercenaryRosters takes nothing returns nothing"]
    for level, units in ROSTERS.items():
        lines.append(f"    set apMercenaryRosterSize[{level}] = {len(units)}")
        for index in range(len(units)):
            lines.append(f"    set apMercenaryRoster[{level * 10 + index}] = '{recruit_code(level, index)}'")
    for level in GATED_LEVELS:
        start = BALANCE[level][2]
        lines.extend((f"    set apMercenaryFirstStock[{level}] = {start}",
                      f"    set apMercenaryContract[{level}] = '{contract_code(level)}'"))
    lines.append("endfunction")
    return "\n".join(lines)
