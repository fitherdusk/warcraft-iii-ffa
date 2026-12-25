from math import ceil


# (terrain archive, race index, ordinary objectives)
STAGES = (
    ("Deadlock", 2, (1, 4, 5, 8, 9, 17, 18)),
    ("MarketSquare", 0, (2, 3, 7, 11, 12, 15, 19)),
    ("GoldRush", 1, (10, 13, 14, 16, 20, 21, 22)),
    ("TwilightRuins", 3, (23, 24, 25, 26, 27, 28, 73)),
)
LINEAR_STAGE_ORDER = tuple(range(1, len(STAGES) + 1))
CAMPAIGN_RACES = ("Undead", "Human", "Orc", "Night Elf")
CAMPAIGN_TITLE = "Archipelago FFA Campaign"
CAMPAIGN_ARCHIVE = "Archipelago-FFA-Campaign.w3n"
HUB_REQUEST_FILE = "WC3FFA-hub.txt"
HUB_RESPONSE_FILE = "WC3FFA-campaign.txt"
EXTRA_CHECKS = {
    18: "Field 40 Supply", 19: "Field 30 Supply", 20: "Destroy Five Enemy Buildings",
    21: "Field 55 Supply", 22: "Field Twelve Workers", 23: "Reach Hero Level 4",
    24: "Reach Hero Level 5", 25: "Defeat Twelve Neutral Creeps", 26: "Defeat Twenty-five Neutral Creeps",
    27: "Save 900 Gold", 28: "Save 500 Lumber", 73: "Field 45 Supply",
}

# Each unit requirement is a rawcode, minimum hero level (zero for units), and count.
# Each research requirement is a rawcode and a research level.
ARMY_CHECKS = (
    ("Field Four Ghouls", (("ugho", 0, 4),), ()),
    ("Field a Dreadlord", (("Udre", 1, 1),), ()),
    ("Dreadlord and Six Ghouls", (("Udre", 1, 1), ("ugho", 0, 6)), ()),
    ("Research Ghoul Frenzy", (), (("Rugf", 1),)),
    ("Dreadlord and Ten Frenzied Ghouls", (("Udre", 1, 1), ("ugho", 0, 10)), (("Rugf", 1),)),
    ("Death Knight and Four Crypt Fiends", (("Udea", 1, 1), ("ucry", 0, 4)), ()),
    ("Six Crypt Fiends with Web", (("ucry", 0, 6),), (("Ruwb", 1),)),
    ("Field Two Obsidian Statues", (("uobs", 0, 2),), ()),
    ("Level 3 Lich and Two Abominations", (("Ulic", 3, 1), ("uabo", 0, 2)), ()),
    ("Field Two Frost Wyrms", (("ufro", 0, 2),), ()),
    ("Field Six Footmen", (("hfoo", 0, 6),), ()),
    ("Field a Paladin", (("Hpal", 1, 1),), ()),
    ("Archmage and Four Priests", (("Hamg", 1, 1), ("hmpr", 0, 4)), ()),
    ("Eight Footmen with Defend", (("hfoo", 0, 8),), (("Rhde", 1),)),
    ("Field Six Riflemen", (("hrif", 0, 6),), ()),
    ("Eight Riflemen with Long Rifles", (("hrif", 0, 8),), (("Rhri", 1),)),
    ("Two Spell Breakers and Two Sorceresses", (("hspt", 0, 2), ("hsor", 0, 2)), ()),
    ("Level 3 Mountain King and Three Knights", (("Hmkg", 3, 1), ("hkni", 0, 3)), ()),
    ("Field Two Mortar Teams", (("hmtm", 0, 2),), ()),
    ("Field Two Gryphon Riders", (("hgry", 0, 2),), ()),
    ("Field Five Grunts", (("ogru", 0, 5),), ()),
    ("Field a Far Seer", (("Ofar", 1, 1),), ()),
    ("Far Seer and Five Headhunters", (("Ofar", 1, 1), ("ohun", 0, 5)), ()),
    ("Three Raiders with Ensnare", (("orai", 0, 3),), (("Roen", 1),)),
    ("Shadow Hunter and Three Shamans", (("Oshd", 1, 1), ("oshm", 0, 3)), ()),
    ("Two Kodo Beasts and Six Grunts", (("okod", 0, 2), ("ogru", 0, 6)), ()),
    ("Field Four Wind Riders", (("owyv", 0, 4),), ()),
    ("Tauren Chieftain and Three Tauren", (("Otch", 1, 1), ("otau", 0, 3)), ()),
    ("Field Two Spirit Walkers", (("ospw", 0, 2),), ()),
    ("Field Three Demolishers", (("ocat", 0, 3),), ()),
    ("Field Six Archers", (("earc", 0, 6),), ()),
    ("Field a Demon Hunter", (("Edem", 1, 1),), ()),
    ("Demon Hunter and Four Huntresses", (("Edem", 1, 1), ("esen", 0, 4)), ()),
    ("Eight Archers with Improved Bows", (("earc", 0, 8),), (("Reib", 1),)),
    ("Keeper of the Grove and Four Dryads", (("Ekee", 1, 1), ("edry", 0, 4)), ()),
    ("Three Druids of the Claw with Master Training", (("edoc", 0, 3),), (("Redc", 2),)),
    ("Priestess of the Moon and Six Huntresses", (("Emoo", 1, 1), ("esen", 0, 6)), ()),
    ("Field Three Hippogryph Riders", (("ehpr", 0, 3),), ()),
    ("Field Three Chimaeras", (("echm", 0, 3),), ()),
    ("Field Four Mountain Giants", (("emtg", 0, 4),), ()),
)
ARMY_FIRST = 29
STAGE_CLEAR_FIRST = 69
EXTRA_FIRST = 74


# Each stage adds eight economy or battlefield goals and 26 faction goals.
FIELD_CHECKS = (
    (("Field 20 Supply", "supply", 20), ("Field 32 Supply", "supply", 32),
     ("Field Nine Acolytes and Lumber Workers", "workers", 9), ("Save 160 Lumber", "lumber", 160),
     ("Field Two Heroes", "heroes", 2), ("Field Twelve Combat Units", "army", 12),
     ("Defeat Eight Neutral Creeps", "creeps", 8), ("Own Eight Structures", "buildings", 8)),
    (("Field 20 Supply", "supply", 20), ("Field 42 Supply", "supply", 42),
     ("Field Twelve Workers", "workers", 12), ("Save 600 Gold", "gold", 600),
     ("Own Seven Structures", "buildings", 7), ("Field Two Heroes", "heroes", 2),
     ("Defeat Ten Neutral Creeps", "creeps", 10), ("Save 260 Lumber", "lumber", 260)),
    (("Field 35 Supply", "supply", 35), ("Field 45 Supply", "supply", 45),
     ("Field Ten Combat Units", "army", 10), ("Field Sixteen Combat Units", "army", 16),
     ("Defeat Eight Neutral Creeps", "creeps", 8), ("Destroy Two Enemy Buildings", "enemy", 2),
     ("Field Two Heroes", "heroes", 2), ("Own Eight Structures", "buildings", 8)),
    (("Field 20 Supply", "supply", 20), ("Field 32 Supply", "supply", 32),
     ("Field Ten Workers", "workers", 10), ("Field Two Heroes", "heroes", 2),
     ("Save 220 Lumber", "lumber", 220), ("Defeat Six Neutral Creeps", "creeps", 6),
     ("Destroy Three Enemy Buildings", "enemy", 3), ("Own Nine Structures", "buildings", 9)),
)

# A missing research column means the composition needs only the listed units.
FACTION_CHECKS = (
    (
        ("Open a Crypt", {"usep": 1}),
        ("Build a Graveyard", {"ugrv": 1}),
        ("Build a Tomb of Relics", {"utom": 1}),
        ("Build a Slaughterhouse", {"uslh": 1}),
        ("Build a Temple of the Damned", {"utod": 1}),
        ("Build a Boneyard", {"ubon": 1}),
        ("Field Eight Ghouls", {"ugho": 8}),
        ("Field Three Crypt Fiends", {"ucry": 3}),
        ("Field Four Gargoyles", {"ugar": 4}),
        ("Field Two Meat Wagons", {"umtw": 2}),
        ("Field Three Necromancers", {"unec": 3}),
        ("Field Two Banshees", {"uban": 2}),
        ("Field an Abomination", {"uabo": 1}),
        ("Field a Frost Wyrm", {"ufro": 1}),
        ("Field a Destroyer", {"ubsp": 1}),
        ("Dreadlord and Four Gargoyles", {"Udre": 1, "ugar": 4}),
        ("Death Knight and Two Statues", {"Udea": 1, "uobs": 2}),
        ("Lich and Four Crypt Fiends", {"Ulic": 1, "ucry": 4}),
        ("Crypt Lord and Six Ghouls", {"Ucrl": 1, "ugho": 6}),
        ("Four Ghouls with Frenzy", {"ugho": 4}, {"Rugf": 1}),
        ("Three Crypt Fiends with Web", {"ucry": 3}, {"Ruwb": 1}),
        ("Train Necromancer Adepts", {"unec": 2}, {"Rune": 1}),
        ("Two Meat Wagons and Two Necromancers", {"umtw": 2, "unec": 2}),
        ("Two Abominations and Two Statues", {"uabo": 2, "uobs": 2}),
        ("Dreadlord and Death Knight", {"Udre": 1, "Udea": 1}),
        ("Armored Front Line", {"ugho": 6}, {"Ruar": 1}),
    ),
    (
        ("Build a Lumber Mill", {"hlum": 1}),
        ("Build a Blacksmith", {"hbla": 1}),
        ("Build an Arcane Sanctum", {"hars": 1}),
        ("Build a Workshop", {"harm": 1}),
        ("Build a Gryphon Aviary", {"hgra": 1}),
        ("Bring a Keep Online", {"hkee": 1}),
        ("Bring a Castle Online", {"hcas": 1}),
        ("Field Four Footmen", {"hfoo": 4}),
        ("Field Four Riflemen", {"hrif": 4}),
        ("Field Two Priests", {"hmpr": 2}),
        ("Field Two Sorceresses", {"hsor": 2}),
        ("Field Two Spell Breakers", {"hspt": 2}),
        ("Field Two Knights", {"hkni": 2}),
        ("Field Two Flying Machines", {"hgyr": 2}),
        ("Field Two Dragonhawk Riders", {"hdhw": 2}),
        ("Field a Siege Engine", {"hmtt": 1}),
        ("Paladin and Six Footmen", {"Hpal": 1, "hfoo": 6}),
        ("Mountain King and Five Riflemen", {"Hmkg": 1, "hrif": 5}),
        ("Blood Mage and Three Spell Breakers", {"Hblm": 1, "hspt": 3}),
        ("Archmage and Two Sorceresses", {"Hamg": 1, "hsor": 2}),
        ("Four Footmen with Defend", {"hfoo": 4}, {"Rhde": 1}),
        ("Four Riflemen with Long Rifles", {"hrif": 4}, {"Rhri": 1}),
        ("Three Adept Priests", {"hmpr": 3}, {"Rhpt": 1}),
        ("Two Mortar Teams and Four Riflemen", {"hmtm": 2, "hrif": 4}),
        ("Paladin and Two Knights", {"Hpal": 1, "hkni": 2}),
        ("Gryphon and Two Dragonhawks", {"hgry": 1, "hdhw": 2}),
    ),
    (
        ("Build a War Mill", {"ofor": 1}),
        ("Build a Beastiary", {"obea": 1}),
        ("Build a Spirit Lodge", {"osld": 1}),
        ("Build a Tauren Totem", {"otto": 1}),
        ("Build a Voodoo Lounge", {"ovln": 1}),
        ("Bring a Stronghold Online", {"ostr": 1}),
        ("Bring a Fortress Online", {"ofrt": 1}),
        ("Field Three Grunts", {"ogru": 3}),
        ("Field Eight Grunts", {"ogru": 8}),
        ("Field Four Headhunters", {"ohun": 4}),
        ("Field Three Raiders", {"orai": 3}),
        ("Field Two Shamans", {"oshm": 2}),
        ("Field Three Witch Doctors", {"odoc": 3}),
        ("Field Two Batriders", {"otbr": 2}),
        ("Field Two Wind Riders", {"owyv": 2}),
        ("Field Two Tauren", {"otau": 2}),
        ("Blademaster and Four Grunts", {"Obla": 1, "ogru": 4}),
        ("Tauren Chieftain and Two Kodo Beasts", {"Otch": 1, "okod": 2}),
        ("Far Seer and Two Raiders", {"Ofar": 1, "orai": 2}),
        ("Shadow Hunter and Two Witch Doctors", {"Oshd": 1, "odoc": 2}),
        ("Two Raiders with Ensnare", {"orai": 2}, {"Roen": 1}),
        ("Two Adept Shamans", {"oshm": 2}, {"Rost": 1}),
        ("Two Adept Witch Doctors", {"odoc": 2}, {"Rowd": 1}),
        ("One Kodo Beast and Four Headhunters", {"okod": 1, "ohun": 4}),
        ("Two Demolishers and Five Grunts", {"ocat": 2, "ogru": 5}),
        ("Two Spirit Walkers and Two Tauren", {"ospw": 2, "otau": 2}),
    ),
    (
        ("Build an Ancient of War", {"eaom": 1}),
        ("Build a Hunter's Hall", {"edob": 1}),
        ("Build an Ancient of Lore", {"eaoe": 1}),
        ("Build an Ancient of Wind", {"eaow": 1}),
        ("Build a Chimaera Roost", {"edos": 1}),
        ("Build an Ancient of Wonders", {"eden": 1}),
        ("Bring a Tree of Ages Online", {"etoa": 1}),
        ("Bring a Tree of Eternity Online", {"etoe": 1}),
        ("Field Four Archers", {"earc": 4}),
        ("Field Three Huntresses", {"esen": 3}),
        ("Field Two Dryads", {"edry": 2}),
        ("Field Two Druids of the Talon", {"edot": 2}),
        ("Field Two Mountain Giants", {"emtg": 2}),
        ("Field Two Glaive Throwers", {"ebal": 2}),
        ("Field Three Faerie Dragons", {"efdr": 3}),
        ("Field Two Hippogryph Riders", {"ehpr": 2}),
        ("Field a Chimaera", {"echm": 1}),
        ("Demon Hunter and Six Archers", {"Edem": 1, "earc": 6}),
        ("Keeper and Two Druids of the Claw", {"Ekee": 1, "edoc": 2}),
        ("Warden and Four Huntresses", {"Ewar": 1, "esen": 4}),
        ("Priestess and Four Archers", {"Emoo": 1, "earc": 4}),
        ("Four Archers with Improved Bows", {"earc": 4}, {"Reib": 1}),
        ("Two Adept Druids of the Talon", {"edot": 2}, {"Redt": 1}),
        ("Two Adept Druids of the Claw", {"edoc": 2}, {"Redc": 1}),
        ("Two Mountain Giants and Three Dryads", {"emtg": 2, "edry": 3}),
        ("Two Glaive Throwers and Four Huntresses", {"ebal": 2, "esen": 4}),
    ),
)


def stage_extra_first(stage):
    return EXTRA_FIRST + sum(len(field) + len(army) for field, army in zip(FIELD_CHECKS[:stage - 1], FACTION_CHECKS[:stage - 1]))


def stage_field_checks(stage):
    return dict(enumerate(FIELD_CHECKS[stage - 1], stage_extra_first(stage)))


def stage_army_checks(stage):
    first = ARMY_FIRST + (stage - 1) * 10
    goals = dict(enumerate(ARMY_CHECKS[first - ARMY_FIRST:first - ARMY_FIRST + 10], first))
    extended = stage_extra_first(stage) + len(FIELD_CHECKS[stage - 1])
    for index, (name, units, *research) in enumerate(FACTION_CHECKS[stage - 1], extended):
        goals[index] = (name, tuple((kind, 0, count) for kind, count in units.items()),
                        tuple(research[0].items()) if research else ())
    return goals


def campaign_filename(stage):
    return f"AP FFA {stage} - {CAMPAIGN_RACES[stage - 1]} - {STAGES[stage - 1][0]}.w3x"


def chapter_title(stage):
    return f"{CAMPAIGN_RACES[stage - 1]} - {STAGES[stage - 1][0]}"


def stage_checks(stage):
    return frozenset((*STAGES[stage - 1][2], *stage_field_checks(stage), *stage_army_checks(stage)))


def stage_clear(stage):
    return STAGE_CLEAR_FIRST + stage - 1


def defeat_threshold(stage):
    return ceil(len(stage_checks(stage)) * 9 / 10)


CAMPAIGN_CHECKS = frozenset(index for stage in range(1, len(STAGES) + 1)
                            for index in (*stage_checks(stage), stage_clear(stage)))
CAMPAIGN_EXTRA = {
    index: f"{CAMPAIGN_RACES[stage - 1]} - {goal[0]}"
    for stage in range(1, len(STAGES) + 1)
    for index, goal in (stage_field_checks(stage) | stage_army_checks(stage)).items()
    if index >= EXTRA_FIRST
}
