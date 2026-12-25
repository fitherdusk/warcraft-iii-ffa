from dataclasses import dataclass


@dataclass(frozen=True)
class Unlock:
    code: str
    name: str
    cap: int = 0
    related_units: tuple[str, ...] = ()
    mercenary_level: int = 0

    @property
    def item(self):
        return f"Unlock {self.name}"

    def required_for(self, units, research):
        return (any(code == self.code or code in self.related_units for code, _, _ in units)
                or any(code == self.code and level > self.cap for code, level in research))


def unlocks(*entries):
    return tuple(Unlock(*entry) for entry in entries)


TAVERN = unlocks(
    ("Nalc", "Goblin Alchemist"), ("Ntin", "Goblin Tinker"), ("Nfir", "Firelord"),
    ("Nngs", "Naga Sea Witch"), ("Nbrn", "Dark Ranger"), ("Npbm", "Pandaren Brewmaster"),
    ("Nplh", "Pit Lord"), ("Nbst", "Beastmaster"),
)

# Chapters are ordered by map ID here. Each entry uses the earliest normal tech tier.
ALTAR = (
    unlocks(("Udea", "Death Knight"), ("Ulic", "Lich"), ("Udre", "Dreadlord"), ("Ucrl", "Crypt Lord")),
    unlocks(("Hamg", "Archmage"), ("Hmkg", "Mountain King"), ("Hpal", "Paladin"), ("Hblm", "Blood Mage")),
    unlocks(("Obla", "Blademaster"), ("Ofar", "Far Seer"), ("Otch", "Tauren Chieftain"), ("Oshd", "Shadow Hunter")),
    unlocks(("Edem", "Demon Hunter", 0, ("Edmm",)), ("Ekee", "Keeper of the Grove"),
            ("Emoo", "Priestess of the Moon"), ("Ewar", "Warden")),
)
TIER_TWO = (
    unlocks(("ugar", "Gargoyle", 0, ("ugrm",)), ("umtw", "Meat Wagon"), ("unec", "Necromancer"),
            ("uban", "Banshee"), ("uobs", "Obsidian Statue", 0, ("ubsp",))),
    unlocks(("hmtm", "Mortar Team"), ("hgyr", "Flying Machine"), ("hmpr", "Priest"),
            ("hsor", "Sorceress"), ("hspt", "Spell Breaker"), ("hdhw", "Dragonhawk Rider")),
    unlocks(("ocat", "Demolisher"), ("oshm", "Shaman"), ("odoc", "Witch Doctor"), ("owyv", "Wind Rider"),
            ("otbr", "Troll Batrider"), ("orai", "Raider"), ("ospw", "Spirit Walker", 0, ("ospm",)),
            ("okod", "Kodo Beast")),
    unlocks(("edot", "Druid of the Talon", 0, ("edtm",)), ("edoc", "Druid of the Claw", 0, ("edcm",)),
            ("edry", "Dryad"), ("emtg", "Mountain Giant"),
            ("ehip", "Hippogryph", 0, ("ehpr",)), ("efdr", "Faerie Dragon")),
)
TIER_THREE = (
    unlocks(("uabo", "Abomination"), ("ufro", "Frost Wyrm"), ("Rusp", "Destroyer Form", 0, ("ubsp",))),
    unlocks(("hkni", "Knight"), ("hgry", "Gryphon Rider"), ("hmtt", "Siege Engine")),
    unlocks(("otau", "Tauren"), ("Robk", "Troll Berserker Upgrade")),
    unlocks(("echm", "Chimaera"), ("Redc", "Druid of the Claw Master Training", 1, ("edcm",))),
)
EQUIPMENT = (
    unlocks(("Rume", "Undead Melee Attack"), ("Rucr", "Undead Creature Attack"),
            ("Ruar", "Undead Unholy Armor"), ("Rura", "Undead Creature Carapace")),
    unlocks(("Rhme", "Human Melee Attack"), ("Rhra", "Human Ranged Attack"),
            ("Rhar", "Human Heavy Armor"), ("Rhla", "Human Light Armor")),
    unlocks(("Rome", "Orc Melee Attack"), ("Rora", "Orc Ranged Attack"), ("Roar", "Orc Armor")),
    unlocks(("Resm", "Night Elf Strength of the Moon"), ("Resw", "Night Elf Strength of the Wild"),
            ("Rema", "Night Elf Moon Armor"), ("Rerh", "Night Elf Reinforced Hide")),
)
MERCENARIES = unlocks(
    ("apM5", "Level 8 Mercenaries", 0, (), 8),
    ("apM6", "Level 9 Mercenaries", 0, (), 9),
    ("apM7", "Level 10 Mercenaries", 0, (), 10),
)
CHAPTER_TECH = tuple(TAVERN + altar + tier_two + tier_three + equipment
                        for altar, tier_two, tier_three, equipment in zip(ALTAR, TIER_TWO, TIER_THREE, EQUIPMENT))
CHAPTER_UNLOCKS = tuple(chapter + MERCENARIES for chapter in CHAPTER_TECH)
# Append shared unlocks after the existing item IDs and chapter mask positions.
_ordered_unlocks = tuple(dict.fromkeys(gate for chapter in CHAPTER_TECH for gate in chapter)) + MERCENARIES
UNLOCK_IDS = {gate.item: 8_560_000 + index for index, gate in
              enumerate(_ordered_unlocks, 1)}
TECH_STATUS_FILE = "WC3FFA-tech.txt"


def select_tier(catalog, percent, rng):
    sizes = [len(chapter) * percent for chapter in catalog]
    quotas = [size // 100 for size in sizes]
    remainder = (sum(sizes) + 50) // 100 - sum(quotas)
    priority = list(range(len(catalog)))
    rng.shuffle(priority)
    priority.sort(key=lambda index: sizes[index] % 100, reverse=True)
    for index in priority[:remainder]:
        quotas[index] += 1
    return tuple(tuple(rng.sample(chapter, count)) for chapter, count in zip(catalog, quotas))


def select_locks(rng):
    tier_two = select_tier(TIER_TWO, 25, rng)
    tier_three = select_tier(TIER_THREE, 70, rng)
    return tuple(TAVERN + (rng.choice(altar),) + units_two + units_three + equipment + MERCENARIES
                 for altar, units_two, units_three, equipment in zip(ALTAR, tier_two, tier_three, EQUIPMENT))


def lock_mask(stage, items):
    return sum(1 << index for index, gate in enumerate(CHAPTER_UNLOCKS[stage - 1])
               if UNLOCK_IDS[gate.item] in items)


def read_lock_masks(values):
    if isinstance(values, (list, tuple)) and len(values) == len(CHAPTER_UNLOCKS):
        if all(type(mask) is int and 0 <= mask < 1 << len(chapter)
               for mask, chapter in zip(values, CHAPTER_UNLOCKS)):
            return tuple(values)
    return (0,) * len(CHAPTER_UNLOCKS)
