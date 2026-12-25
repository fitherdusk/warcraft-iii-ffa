from .campaign import ARMY_CHECKS, ARMY_FIRST, CAMPAIGN_EXTRA, CAMPAIGN_RACES, EXTRA_CHECKS, stage_clear


GAME = "Warcraft III FFA"

LOCATIONS = {
    1: "Recruit a Hero",
    2: "Build a Racial Shop",
    3: "Establish an Expansion",
    4: "Reach Tier 2",
    5: "Reach Tier 3",
    6: "Win the FFA",
    7: "Build a Racial Altar",
    8: "Reach Hero Level 3",
    9: "Defeat a Neutral Creep",
    10: "Destroy an Enemy Building",
    11: "Train a Worker",
    12: "Build a Basic Military Building",
    13: "Field 25 Supply",
    14: "Destroy Three Enemy Buildings",
    15: "Reach Hero Level 2",
    16: "Field 15 Supply",
    17: "Defeat Five Neutral Creeps",
    **EXTRA_CHECKS,
    **{index: goal[0] for index, goal in enumerate(ARMY_CHECKS, ARMY_FIRST)},
    **{stage_clear(stage): f"Clear the {race} Stage" for stage, race in enumerate(CAMPAIGN_RACES, 1)},
    **CAMPAIGN_EXTRA,
}
REWARDS = {
    1: "Gold Cache",
    2: "Lumber Cache",
    3: "Expansion Fund",
    4: "War Chest",
    5: "Timber Stockpile",
    6: "Siege Supplies",
}
ARTIFACTS = {
    7: "Tier I Artifact - Ring of Protection +2",
    8: "Tier II Artifact - Medallion of Courage",
    9: "Tier III Artifact - Crown of Kings +5",
}
TRAPS = {
    1: "Base Demolition Trap",
    2: "Army Wipe Trap",
    3: "Hero Death Trap",
    4: "Race Reset Trap",
    5: "Creep Raid I Trap",
    6: "Creep Raid II Trap",
    7: "Creep Raid III Trap",
    8: "Creep Raid IV Trap",
    9: "Creep Raid V Trap",
    10: "Fog of War Trap",
    11: "Army Recall Trap",
    12: "Enemy Base Teleport Trap",
}
TRAP_IDS = {name: 8_557_030 + index for index, name in TRAPS.items()}
LOCATION_IDS = {name: (8_557_010 if index <= 17 else 8_558_000) + index for index, name in LOCATIONS.items()}
SUPPLIES = "Small Supplies"
ITEM_IDS = {name: 8_557_000 + index for index, name in (REWARDS | ARTIFACTS | {10: SUPPLIES}).items()}
GOAL = 6
STATUS_FILE = "WC3FFA-status.txt"
