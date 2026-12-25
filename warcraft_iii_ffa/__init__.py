from dataclasses import dataclass

from BaseClasses import Item, ItemClassification, Location, Region
from Options import Choice, DeathLink, DefaultOnToggle, PerGameCommonOptions, Range, Toggle
from worlds.AutoWorld import World
from worlds.LauncherComponents import Component, Type, components, launch

from .campaign import CAMPAIGN_CHECKS, LINEAR_STAGE_ORDER, stage_army_checks
from .data import ARTIFACTS, GAME, ITEM_IDS, LOCATION_IDS, LOCATIONS, REWARDS, SUPPLIES, TRAP_IDS, TRAPS
from .tech import UNLOCK_IDS, lock_mask, select_locks


class TrapItems(DefaultOnToggle):
    """Add the eight traps and eight additional objectives to the item pool."""

    display_name = "FFA Traps"


class RaidDifficulty(Range):
    """Strength of the neutral-creep raid included in the trap pool. Only applies when traps are enabled."""

    display_name = "Creep Raid Difficulty"
    range_start = 1
    range_end = 5
    default = 3


class Campaign(Toggle):
    """Play four FFA maps in order, each with its own race and objectives."""

    display_name = "FFA Campaign"


class CampaignOrder(Choice):
    """Play the chapters in linear order or shuffle them once when generating the seed (random)."""

    display_name = "Campaign Chapter Order"
    option_linear = 0
    option_shuffled = 1
    default = 0

    @classmethod
    def from_text(cls, text):
        # Archipelago's built-in "random" would roll a mode rather than shuffle the chapter order.
        if text.lower() == "random":
            return cls(cls.option_shuffled)
        return super().from_text(text)


@dataclass
class FFAOptions(PerGameCommonOptions):
    traps: TrapItems
    death_link: DeathLink
    raid_difficulty: RaidDifficulty
    campaign: Campaign
    campaign_order: CampaignOrder


class WarcraftFFAWorld(World):
    """One Warcraft III free-for-all match against computer players."""

    game = GAME
    options_dataclass = FFAOptions
    item_name_to_id = ITEM_IDS | TRAP_IDS | UNLOCK_IDS
    location_name_to_id = LOCATION_IDS

    def generate_early(self):
        self.chapter_order = LINEAR_STAGE_ORDER
        if self.options.campaign and self.options.campaign_order.value == CampaignOrder.option_shuffled:
            self.chapter_order = tuple(self.random.sample(LINEAR_STAGE_ORDER, len(LINEAR_STAGE_ORDER)))
        self.bot_seed = self.random.randrange(1, 65536) if self.options.campaign else 0
        self.tech_locks = select_locks(self.random) if self.options.campaign else ((),) * len(LINEAR_STAGE_ORDER)
        if self.multiworld.players > 1:
            artifacts = set(ARTIFACTS.values())
            self.options.local_items.value.difference_update(artifacts)
            self.options.non_local_items.value.update(artifacts)

    def create_regions(self):
        arena = Region("Menu", self.player, self.multiworld)
        self.goals = {}
        for index, name in LOCATIONS.items():
            if self.options.campaign:
                enabled = index in CAMPAIGN_CHECKS
            else:
                enabled = (index <= 6 or (7 <= index <= 14 and self.options.traps)
                           or (15 <= index <= 17 and self.multiworld.players > 1))
            if enabled:
                location = Location(self.player, name, LOCATION_IDS[name], arena)
                self.goals[index] = location
                arena.locations.append(location)
        victory = Location(self.player, "FFA Goal", None, arena)
        victory.place_locked_item(self.create_item("Victory"))
        arena.locations.append(victory)
        self.multiworld.regions.append(arena)

    def create_item(self, name):
        if name == SUPPLIES:
            classification = ItemClassification.filler
        elif name in TRAP_IDS:
            classification = ItemClassification.trap
        elif name in ITEM_IDS:
            classification = ItemClassification.useful
        else:
            classification = ItemClassification.progression
        return Item(name, classification, self.item_name_to_id.get(name), self.player)

    def create_items(self):
        items = list(REWARDS.values())
        if self.multiworld.players > 1:
            items.extend(ARTIFACTS.values())
        if self.options.traps:
            items.extend(TRAPS[kind] for kind in (1, 2, 3, 4, 10, 11, 12, 4 + self.options.raid_difficulty.value))
        if self.options.campaign:
            items.extend(dict.fromkeys(gate.item for chapter in self.tech_locks for gate in chapter))
            items.extend([SUPPLIES] * (len(CAMPAIGN_CHECKS) - len(items)))
        self.multiworld.itempool.extend(self.create_item(name) for name in items)

    def get_filler_item_name(self):
        return SUPPLIES if self.options.campaign else REWARDS[1]

    def set_rules(self):
        self.multiworld.completion_condition[self.player] = lambda state: state.has("Victory", self.player)
        for stage, locks in zip(LINEAR_STAGE_ORDER, self.tech_locks):
            if not locks:
                continue
            for index, (_, units, research) in stage_army_checks(stage).items():
                required = tuple(gate.item for gate in locks if gate.required_for(units, research))
                if required:
                    self.goals[index].access_rule = lambda state, names=required: state.has_all(names, self.player)

    def fill_slot_data(self):
        return {"death_link": bool(self.options.death_link), "campaign": bool(self.options.campaign),
                "chapter_order": list(self.chapter_order), "bot_seed": self.bot_seed,
                "tech_locks": [lock_mask(stage, {UNLOCK_IDS[gate.item] for gate in locks})
                               for stage, locks in zip(LINEAR_STAGE_ORDER, self.tech_locks)]}


def launch_client(*args):
    from .client import main

    launch(main, name="Warcraft III FFA Client", args=args)


components.append(Component("Warcraft III FFA Client", func=launch_client, component_type=Type.CLIENT))
