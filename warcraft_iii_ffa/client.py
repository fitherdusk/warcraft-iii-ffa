import asyncio
import json
import os
import re
import secrets
import tempfile
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from time import monotonic, time

import Utils
from CommonClient import CommonContext, ClientCommandProcessor, get_base_parser, logger, mark_raw, server_loop
from NetUtils import ClientStatus

from .campaign import (CAMPAIGN_RACES, CAMPAIGN_TITLE, HUB_REQUEST_FILE, HUB_RESPONSE_FILE,
                       LINEAR_STAGE_ORDER, chapter_title, defeat_threshold, stage_checks, stage_clear)
from .data import ARTIFACTS, GAME, GOAL, ITEM_IDS, LOCATION_IDS, LOCATIONS, REWARDS, STATUS_FILE, SUPPLIES, TRAPS
from .tech import TECH_STATUS_FILE, lock_mask, read_lock_masks
from .traps import (TRAP_KINDS, deathlink_command, find_xdotool, game_command,
                    reward_command, send_to_game, supplies_command)


STATUS = re.compile(
    rb'(?m)^\s*call Preload\(\s*"WC3FFA([3-7]) ([1-9][0-9]{5}) (\d{1,6}) ([01])'
    rb' ([1-9]\d{0,9}) (\d{1,10}) (\d{1,6})(?: R(\d{1,3}))?'
    rb'(?: C([0-4]) F([0-2]) S(\d{1,3}) N(\d{1,6}))?((?: (?:73|[1-6][0-9]|[1-9]))*) END"\s*\)'
)
CAMPAIGN_STATUS_CHECKS = re.compile(
    rb'(?m)^\s*call Preload\(\s*"WC3FFAC ([1-9][0-9]{5}) ([1-9]\d{0,9})((?: [1-9]\d{0,2})*) END"\s*\)'
)
TRAP_STATUS = re.compile(
    rb'(?m)^\s*call Preload\(\s*"WC3FFA2 ([1-9][0-9]{5}) (\d{1,6}) ([01])'
    rb'((?: (?:10|[1-9]))*) END"\s*\)'
)
LEGACY_STATUS = re.compile(rb'(?m)^\s*call Preload\(\s*"WC3FFA1 ([1-9][0-9]{5})((?: [1-6])*) END"\s*\)')
HUB_STATUS = re.compile(rb'(?m)^\s*call Preload\(\s*"WC3FFAH ([1-9][0-9]{0,9}) ([1-9][0-9]{0,8}) END"\s*\)')
TRAP_HISTORY = "warcraft_iii_ffa_traps"
REWARD_KINDS = {ITEM_IDS[name]: kind for kind, name in (REWARDS | ARTIFACTS).items()}
CHECK_IDS = {index: LOCATION_IDS[name] for index, name in LOCATIONS.items()}
COMMAND_FILE = "WC3FFA-command.txt"
NOTICE_FILE = "WC3FFA-notice.txt"
INCOMING_DEATHLINK_CHANCE = 20


@dataclass(frozen=True)
class Snapshot:
    checks: set[int]
    ack: int
    active: bool
    modified: float
    match_id: int = 0
    hero_deaths: int = 0
    deathlink_ack: int = 0
    reward_mask: int | None = None
    stage: int = 0
    result: int = 0
    supply_ack: int = 0
    notice_ack: int = 0
    mailbox: Path | None = None


def read_status(path, link):
    try:
        with path.open("rb") as stream:
            data = stream.read(4096)
            modified = os.fstat(stream.fileno()).st_mtime
    except OSError:
        return None
    match = STATUS.search(data)
    if (match and int(match[2]) == link and (match[1] in (b"5", b"6", b"7")) == (match[8] is not None)
            and (match[1] in (b"6", b"7")) == (match[9] is not None)):
        reward_mask = int(match[8]) if match[8] is not None else None
        extras = tuple(map(int, match.group(9, 10, 11, 12))) if match[9] is not None else ()
        codes = match[13]
        if match[1] in (b"6", b"7"):
            checks = CAMPAIGN_STATUS_CHECKS.search(data)
            if not checks or checks.group(1, 2) != match.group(2, 5):
                return None
            codes = checks[3]
        return Snapshot(set(map(int, codes.split())) & LOCATIONS.keys(), int(match[3]), match[4] == b"1", modified,
                        int(match[5]), int(match[6]), int(match[7]), reward_mask, *extras,
                        mailbox=path.parent if match[1] == b"7" else None)
    match = TRAP_STATUS.search(data)
    if match and int(match[1]) == link:
        return Snapshot(set(map(int, match[4].split())), int(match[2]), match[3] == b"1", modified)
    legacy = LEGACY_STATUS.search(data)
    if legacy and int(legacy[1]) == link:
        return Snapshot(set(map(int, legacy[2].split())), 0, False, modified)
    return None


def status_paths(directory):
    return [directory / child / STATUS_FILE for child in ("", "Logs", "CustomMapData")]


def read_hub_request(path):
    try:
        with path.open("rb") as stream:
            request = HUB_STATUS.search(stream.read(512))
            modified = os.fstat(stream.fileno()).st_mtime
    except OSError:
        return None
    if request and 0 <= time() - modified < 5:
        return int(request[1]), int(request[2]), modified
    return None


def write_preload(path, calls):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8",
                                         delete=False) as stream:
            temporary = Path(stream.name)
            stream.write("function PreloadFiles takes nothing returns nothing\n")
            for call in calls:
                stream.write(f"    call {call}\n")
            stream.write("endfunction\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_hub_response(path, values):
    write_preload(path, (f"SetPlayerTechMaxAllowed(Player(0), {field}, {value})"
                         for field, value in enumerate(values, 401)))


def write_match_packet(path, link, match, sequence, message):
    # Keep user-controlled names and item names inside a single plain JASS string.
    message = "".join(c for c in message if c.isprintable()).translate(str.maketrans('"\\|', "'/!"))
    message = message.encode("utf-8")[:125].decode("utf-8", "ignore")
    write_preload(path, (
        f"SetPlayerTechMaxAllowed(Player(0), 451, {link})",
        f"SetPlayerTechMaxAllowed(Player(0), 452, {match})",
        f"SetPlayerTechMaxAllowed(Player(0), 453, {sequence})",
        f'SetPlayerName(Player(0), "{message}")',
    ))


def default_paths():
    home = Path.home()
    portable_documents = "WarcraftIII_Linux/WarcraftIII/documents/Documents_Multilocale/Warcraft III"
    directories = [
        home / "Documents" / "Warcraft III",
        home / portable_documents,
        *home.glob(f"*/{portable_documents}"),
        home / "Downloads" / "wc3ft",
        home / "Загрузки" / "wc3ft",
        Path.cwd(),
    ]
    return [path for directory in directories for path in status_paths(directory)]


class FFACommands(ClientCommandProcessor):
    def _cmd_link(self):
        """Show the command to link the current Warcraft III match."""
        self.output(f"Enter in Warcraft III chat: -ap link {self.ctx.link}")
        return True

    @mark_raw
    def _cmd_watch(self, raw=""):
        """Set the Warcraft III directory or the full path to WC3FFA-status.txt."""
        if not raw:
            for path in self.ctx.paths:
                self.output(str(path))
            return True
        path = Path(raw.strip().strip('"')).expanduser()
        self.ctx.paths = [path] if path.name.lower() == STATUS_FILE.lower() else status_paths(path)
        self.output(f"Watching {path}. In Warcraft III, enter -ap status to write a new snapshot.")
        return True

    def _cmd_rewards(self):
        """Show rewards delivered to the map and manual codes for pending rewards."""
        self.ctx.print_rewards(all_rewards=True)
        return True

    def _cmd_campaign(self, number=""):
        """Show the current campaign map, next-map requirements, and its objectives."""
        stage = self.ctx.current_stage()
        if not self.ctx.campaign:
            self.output("This slot uses the single-match FFA mode.")
            return True
        if number:
            unlocked = tuple(map(str, self.ctx.unlocked_stages(stage)))
            if number not in unlocked:
                self.output(f"Use /campaign or /campaign <chapter>. Open chapters: {', '.join(unlocked)}.")
                return False
            stage = int(number)
        self.output(self.ctx.chapter_order_message())
        if stage is None:
            self.output("All four campaign maps are cleared.")
        else:
            self.output(self.ctx.stage_message(stage))
            for index in sorted(stage_checks(stage)):
                state = "Done" if CHECK_IDS[index] in self.ctx.checked_locations else "Open"
                self.output(f"[{state}] {LOCATIONS[index]}")
        return True

    def _cmd_traps(self):
        """Show the next pending trap and the manual delivery code if needed."""
        pending = self.ctx.next_trap()
        if pending is None:
            self.output("No Warcraft III FFA traps pending.")
        else:
            sequence, kind = pending
            command = game_command(self.ctx.link, sequence, kind)
            self.output(f"{TRAPS[kind]} is pending. Manual Warcraft III chat code: {command}")
        return True

    def _cmd_deathlink(self, mode=""):
        """Show DeathLink status or override the slot setting with /deathlink on or off."""
        if mode in ("on", "off"):
            self.ctx.deathlink_override = mode == "on"
            self.ctx.set_deathlink(self.ctx.deathlink_override)
        elif mode:
            self.output("Use /deathlink, /deathlink on or /deathlink off.")
            return False
        if self.ctx.deathlink_enabled:
            self.output(f"DeathLink is on. Incoming events have a {INCOMING_DEATHLINK_CHANCE}% chance to kill a hero.")
        else:
            self.output("DeathLink is off.")
        if self.ctx.pending_deathlinks:
            receipt = self.ctx.deathlink_receipt
            if receipt is not None:
                self.output(f"Manual Warcraft III chat code: {deathlink_command(self.ctx.link, receipt[1])}")
            else:
                self.output("A DeathLink is waiting for a linked match.")
        return True

    def _cmd_check(self, number=""):
        """Manually report a completed check if the game cannot write its status file."""
        if number not in {str(index) for index in LOCATIONS}:
            self.output(f"Use /check 1 through /check {len(LOCATIONS)} after completing the corresponding map objective.")
            return False
        if self.ctx.slot is None:
            self.output("Connect to your Archipelago slot first.")
            return False
        if self.ctx.campaign:
            stage = self.ctx.reward_snapshot.stage if self.ctx.reward_snapshot else self.ctx.current_stage()
            if stage is None or int(number) not in stage_checks(stage):
                self.output("Only regular objectives on the linked map can be reported manually.")
                return False
        self.ctx.pending_checks.add(int(number))
        return True


class FFAContext(CommonContext):
    game = GAME
    items_handling = 0b111
    command_processor = FFACommands

    def __init__(self, server_address, password):
        super().__init__(server_address, password)
        self.paths = default_paths()
        self.link = self.new_link()
        self.synced = False
        self.goal_sent = False
        self.identity = None
        self.trap_history_key = None
        self.trap_ack = 0
        self.trap_notice = 0
        self.command_retry_at = 0.0
        self.pending_checks = set()
        self.printed_rewards = set()
        self.reward_snapshot = None
        self.deathlink_enabled = False
        self.deathlink_override = None
        self.pending_deathlinks = 0
        self.deathlink_receipt = None
        self.recent_deathlinks = deque(maxlen=256)
        self.death_match = 0
        self.hero_deaths = 0
        self.campaign = False
        self.chapter_order = LINEAR_STAGE_ORDER
        self.bot_seed = 0
        self.campaign_stage_notice = 0
        self.blocked_chapter = None
        self.defeat_notice = None
        self.supply_ack = 0
        self.hub_response = None
        self.hub_write_failed = None
        self.tech_locks = read_lock_masks(None)
        self.tech_response = None
        self.command_serial = secrets.randbelow(1_000_000_000)
        self.notices = deque(maxlen=128)
        self.notice_inflight = None
        self.notice_written = None
        self.notice_after = 0.0
        self.mailbox_errors = set()

    @staticmethod
    def new_link():
        return 100000 + secrets.randbelow(900000)

    async def server_auth(self, password_requested=False):
        if password_requested and not self.password:
            await super().server_auth(password_requested)
        await self.get_username()
        await self.send_connect()

    def on_package(self, command, args):
        if command == "Connected":
            identity = self.connected_identity
            if identity != self.identity:
                self.trap_history_key = json.dumps(identity)
                history = Utils.persistent_load().get(TRAP_HISTORY, {}).get(self.trap_history_key, {})
                self.link = history.get("link") or self.new_link()
                self.trap_ack = history.get("ack", 0)
                self.trap_notice = 0
                self.command_retry_at = 0.0
                self.pending_deathlinks = 0
                self.deathlink_receipt = None
                self.recent_deathlinks.clear()
                self.death_match = history.get("death_match", 0)
                self.hero_deaths = history.get("hero_deaths", 0)
                self.supply_ack = history.get("supplies", 0)
                self.synced = False
                self.pending_checks.clear()
                self.printed_rewards.clear()
                self.reward_snapshot = None
                self.notices.clear()
                self.notice_inflight = None
                self.notice_written = None
                self.notice_after = 0.0
                self.save_trap_history()
            self.identity = identity
            self.goal_sent = False
            slot_data = args.get("slot_data") or {}
            self.campaign = bool(slot_data.get("campaign", False))
            self.tech_locks = read_lock_masks(slot_data.get("tech_locks"))
            self.tech_response = None
            bot_seed = slot_data.get("bot_seed")
            self.bot_seed = bot_seed if type(bot_seed) is int and 1 <= bot_seed <= 65535 else self.link % 65535 + 1
            order = slot_data.get("chapter_order")
            self.chapter_order = LINEAR_STAGE_ORDER
            if isinstance(order, (list, tuple)) and all(type(stage) is int for stage in order):
                if tuple(sorted(order)) == LINEAR_STAGE_ORDER:
                    self.chapter_order = tuple(order)
            self.campaign_stage_notice = 0
            self.blocked_chapter = None
            self.defeat_notice = None
            self.hub_response = None
            enabled = self.deathlink_override
            if enabled is None:
                enabled = bool(slot_data.get("death_link", False))
            self.set_deathlink(enabled)
            if self.campaign:
                logger.info(self.chapter_order_message())
                logger.info("Open the Chapter Select map in %s. For individual maps: -ap link %s",
                            CAMPAIGN_TITLE, self.link)
            else:
                logger.info("Link this Warcraft III match with: -ap link %s", self.link)
        elif command == "ReceivedItems":
            self.print_rewards()

    def on_print_json(self, args):
        if args.get("type") == "ItemSend":
            item = args.get("item")
            sender = getattr(item, "player", None)
            receiver = args.get("receiving")
            if sender == receiver or self.slot not in (sender, receiver):
                return
            if sender in self.player_names and receiver in self.player_names:
                other = receiver if sender == self.slot else sender
                direction = f"To {self.player_names[other][:32]}" if sender == self.slot else f"From {self.player_names[other][:32]}"
                name = self.item_names.lookup_in_slot(item.item, receiver)
                category = "Trap" if item.flags & 4 else "Reward"
                self.notices.append(f"{direction}: {category} - {name}")
        super().on_print_json(args)

    def current_stage(self):
        if self.campaign:
            for stage in self.chapter_order:
                if CHECK_IDS[stage_clear(stage)] not in self.checked_locations:
                    return stage
        return None

    def unlocked_stages(self, current):
        if current is None:
            return self.chapter_order
        return self.chapter_order[:self.chapter_order.index(current) + 1]

    def chapter_order_message(self):
        races = (CAMPAIGN_RACES[stage - 1] for stage in self.chapter_order)
        return "Campaign order: " + " -> ".join(races)

    def stage_message(self, stage):
        goals = stage_checks(stage)
        completed = sum(CHECK_IDS[index] in self.checked_locations for index in goals)
        position = self.chapter_order.index(stage) + 1
        return (f"Campaign {position}/{len(self.chapter_order)}: choose {chapter_title(stage)} "
                f"on the Chapter Select map under {CAMPAIGN_TITLE}. "
                f"Objectives {completed}/{len(goals)}. Win or be defeated with at least "
                f"{defeat_threshold(stage)} objectives complete.")

    def find_hub(self):
        newest = None
        for directory in dict.fromkeys(path.parent for path in self.paths):
            request = read_hub_request(directory / HUB_REQUEST_FILE)
            if request and (newest is None or request[2] > newest[1][2]):
                newest = directory / HUB_RESPONSE_FILE, request
        return newest

    def update_hub(self, hub, stage):
        path, (nonce, tick, _) = hub
        cleared = tuple(int(CHECK_IDS[stage_clear(chapter)] in self.checked_locations)
                        for chapter in LINEAR_STAGE_ORDER)
        counts = tuple(sum(CHECK_IDS[index] in self.checked_locations for index in stage_checks(chapter))
                       for chapter in LINEAR_STAGE_ORDER)
        items = {item.item for item in self.items_received}
        owned = tuple(lock_mask(chapter, items) & locks for chapter, locks in zip(LINEAR_STAGE_ORDER, self.tech_locks))
        values = (nonce, tick, self.link, stage or 0, *self.chapter_order, *cleared, *counts, self.bot_seed,
                  *self.tech_locks, *owned)
        response = path, values
        if response == self.hub_response:
            return
        try:
            write_hub_response(path, values)
        except OSError:
            if path != self.hub_write_failed:
                logger.warning("Could not send campaign progress to %s.", path)
                self.hub_write_failed = path
        else:
            self.hub_response = response
            self.hub_write_failed = None

    def update_tech(self, snapshot):
        if snapshot is None or snapshot.mailbox is None or not snapshot.active or not snapshot.stage:
            return
        if time() - snapshot.modified >= 6:
            return
        path = snapshot.mailbox / TECH_STATUS_FILE
        locks = self.tech_locks[snapshot.stage - 1]
        owned = lock_mask(snapshot.stage, {item.item for item in self.items_received}) & locks
        values = self.link, snapshot.match_id, locks, owned
        response = path, values
        if response == self.tech_response:
            return
        try:
            write_preload(path, (f"SetPlayerTechMaxAllowed(Player(0), {field}, {value})"
                                 for field, value in enumerate(values, 471)))
        except OSError:
            if path not in self.mailbox_errors:
                logger.warning("Could not send tech unlocks to %s.", path)
                self.mailbox_errors.add(path)
            return
        self.mailbox_errors.discard(path)
        self.tech_response = response

    def set_deathlink(self, enabled):
        self.deathlink_enabled = enabled
        if not enabled:
            self.pending_deathlinks = 0
            self.deathlink_receipt = None
        asyncio.create_task(self.update_death_link(enabled))

    def on_deathlink(self, data):
        source = data.get("source")
        if not self.deathlink_enabled or self.slot is None or source == self.player_names.get(self.slot):
            return
        event = (source, data["time"])
        if event in self.recent_deathlinks:
            return
        self.recent_deathlinks.append(event)
        super().on_deathlink(data)
        if secrets.randbelow(100) < INCOMING_DEATHLINK_CHANCE:
            self.pending_deathlinks += 1
        else:
            logger.info("The incoming DeathLink from %s missed your heroes.", source)

    def received_rewards(self):
        rewards = set()
        for item in self.items_received:
            kind = REWARD_KINDS.get(item.item)
            if kind in REWARDS or (kind in ARTIFACTS and item.player != self.slot and item.location >= 0):
                rewards.add(kind)
        return rewards

    def print_rewards(self, all_rewards=False):
        received = self.received_rewards()
        snapshot = self.reward_snapshot
        for kind in sorted(received if all_rewards else received - self.printed_rewards):
            name = (REWARDS | ARTIFACTS)[kind]
            if snapshot and snapshot.reward_mask is None:
                if kind in REWARDS:
                    logger.info("%s: enter -ap claim %s in your older Warcraft III map.", name, kind)
                else:
                    logger.info("%s: update your Warcraft III map to deliver this artifact.", name)
            elif all_rewards and snapshot and snapshot.reward_mask & (1 << (kind - 1)):
                logger.info("%s: delivered to the linked match.", name)
            else:
                logger.info("%s: automatic delivery pending. Manual Warcraft III chat code: %s",
                            name, reward_command(self.link, kind))
            self.printed_rewards.add(kind)
        supplies = self.supplies_received()
        if all_rewards and supplies:
            logger.info("Small Supplies: %s/%s delivered.", self.supply_ack, supplies)
            if supplies > self.supply_ack:
                logger.info("Manual Warcraft III chat code: %s", supplies_command(self.link, supplies, self.supply_ack))
        if all_rewards and not received and not supplies:
            logger.info("No Warcraft III FFA rewards received yet.")

    async def deliver_rewards(self, snapshot):
        if snapshot is None or snapshot.reward_mask is None or not snapshot.active:
            return
        for kind in sorted(self.received_rewards()):
            if not snapshot.reward_mask & (1 << (kind - 1)):
                await self.deliver_game_command(snapshot, reward_command(self.link, kind))
                break

    def supplies_received(self):
        return sum(item.item == ITEM_IDS[SUPPLIES] for item in self.items_received)

    async def deliver_supplies(self, snapshot):
        if not self.campaign or snapshot is None:
            return
        total = self.supplies_received()
        if self.supply_ack < snapshot.supply_ack <= total:
            self.supply_ack = snapshot.supply_ack
            self.save_trap_history()
        if self.supply_ack < total:
            await self.deliver_game_command(snapshot, supplies_command(self.link, total, self.supply_ack))

    def save_trap_history(self):
        try:
            Utils.persistent_store(TRAP_HISTORY, self.trap_history_key, {
                "link": self.link, "ack": self.trap_ack, "death_match": self.death_match,
                "hero_deaths": self.hero_deaths, "supplies": self.supply_ack,
            })
        except OSError:
            logger.warning("Could not save Warcraft III trap delivery history.", exc_info=True)

    def next_trap(self):
        for index, item in enumerate(self.items_received, 1):
            if index > self.trap_ack and item.item in TRAP_KINDS:
                return index, TRAP_KINDS[item.item]
        return None

    async def deliver_trap(self, snapshot):
        if snapshot and self.trap_ack < snapshot.ack <= len(self.items_received):
            if self.items_received[snapshot.ack - 1].item in TRAP_KINDS:
                self.trap_ack = snapshot.ack
                self.save_trap_history()
                logger.info("Warcraft III confirmed trap delivery #%s.", self.trap_ack)

        pending = self.next_trap()
        if pending is None:
            return
        sequence, kind = pending
        if sequence != self.trap_notice:
            self.trap_notice = sequence
            logger.info("%s received. It applies in the linked Warcraft III match. Use /traps for its status.", TRAPS[kind])
        await self.deliver_game_command(snapshot, game_command(self.link, sequence, kind))

    async def deliver_game_command(self, snapshot, command):
        if snapshot and snapshot.active and time() - snapshot.modified < 6 and monotonic() >= self.command_retry_at:
            if snapshot.mailbox is not None:
                self.command_serial = self.command_serial % 1_999_999_999 + 1
                sent = self.write_packet(snapshot, COMMAND_FILE, self.command_serial, command)
            else:
                sent = await asyncio.to_thread(send_to_game, command)
            self.command_retry_at = monotonic() + (4 if sent else 2)

    def write_packet(self, snapshot, filename, sequence, message):
        path = snapshot.mailbox / filename
        try:
            write_match_packet(path, self.link, snapshot.match_id, sequence, message)
        except OSError:
            if path not in self.mailbox_errors:
                logger.warning("Could not communicate with Warcraft III through %s.", path)
                self.mailbox_errors.add(path)
            return False
        self.mailbox_errors.discard(path)
        return True

    def deliver_notice(self, snapshot):
        if not snapshot or snapshot.mailbox is None or not snapshot.active or time() - snapshot.modified >= 6:
            return
        current = self.notice_inflight
        if current and current[0] == snapshot.match_id and snapshot.notice_ack >= current[1]:
            self.notice_inflight = current = None
            self.notice_after = monotonic() + 1.5
        if current is None:
            if not self.notices or monotonic() < self.notice_after:
                return
            current = (snapshot.match_id, snapshot.notice_ack + 1, self.notices.popleft())
        elif current[0] != snapshot.match_id:
            current = (snapshot.match_id, snapshot.notice_ack + 1, current[2])
        self.notice_inflight = current
        packet = (snapshot.mailbox, *current)
        if packet != self.notice_written and self.write_packet(snapshot, NOTICE_FILE, current[1], current[2]):
            self.notice_written = packet

    async def sync_deathlink(self, snapshot):
        if snapshot is None or not snapshot.match_id or time() - snapshot.modified >= 6:
            return
        previous = self.hero_deaths if self.death_match == snapshot.match_id else 0
        if self.death_match != snapshot.match_id or snapshot.hero_deaths > previous:
            self.death_match = snapshot.match_id
            self.hero_deaths = snapshot.hero_deaths
            self.save_trap_history()
            if self.deathlink_enabled:
                for _ in range(previous, snapshot.hero_deaths):
                    await self.send_death(f"{self.player_names[self.slot]}'s hero fell in Warcraft III.")

        receipt = self.deathlink_receipt
        if receipt and receipt[0] == snapshot.match_id and snapshot.deathlink_ack >= receipt[1]:
            self.pending_deathlinks -= 1
            self.deathlink_receipt = receipt = None
        if self.pending_deathlinks and snapshot.active:
            if receipt is None or receipt[0] != snapshot.match_id:
                self.deathlink_receipt = receipt = (snapshot.match_id, snapshot.deathlink_ack + 1)
            await self.deliver_game_command(snapshot, deathlink_command(self.link, receipt[1]))

    async def watch(self):
        while not self.exit_event.is_set():
            if self.slot is not None:
                stage = self.current_stage()
                unlocked = self.unlocked_stages(stage) if self.campaign else (0,)
                hub = self.find_hub() if self.campaign else None
                if self.campaign and stage != self.campaign_stage_notice:
                    self.campaign_stage_notice = stage
                    if stage is not None:
                        logger.info(self.stage_message(stage))
                    else:
                        logger.info("Campaign complete. All four maps are cleared.")
                current = None
                for path in self.paths:
                    snapshot = read_status(path, self.link)
                    if snapshot is not None and bool(snapshot.stage) == self.campaign:
                        if current is None or snapshot.modified > current.modified:
                            current = snapshot
                            current_path = path
                if current and current.active and hub and hub[1][2] > current.modified:
                    current = None
                if current and current.stage not in unlocked:
                    blocked = (current.stage, stage)
                    if blocked != self.blocked_chapter:
                        logger.warning("Chapter %s is locked in this seed. %s", current.stage, self.stage_message(stage))
                    self.blocked_chapter = blocked
                    self.synced = False
                    current = None
                elif current:
                    self.blocked_chapter = None
                    if not self.synced:
                        logger.info("Map linked: %s", current_path)
                        self.synced = True

                if current:
                    allowed = stage_checks(current.stage) if self.campaign else range(1, 18)
                    self.pending_checks.update(current.checks.intersection(allowed))
                new_checks = {CHECK_IDS[index] for index in self.pending_checks} & self.missing_locations
                if stage is not None and current and current.stage == stage and current.result:
                    goals = stage_checks(stage)
                    objectives = sum(CHECK_IDS[index] in self.checked_locations or index in self.pending_checks
                                     for index in goals)
                    if current.result == 1 or objectives >= defeat_threshold(stage):
                        new_checks.add(CHECK_IDS[stage_clear(stage)])
                    elif self.defeat_notice != current.match_id:
                        self.defeat_notice = current.match_id
                        logger.info("Defeat on stage %s with %s/%s objectives. Replay the same map. "
                                    "Completed objectives count toward the next attempt.", stage, objectives, len(goals))
                if new_checks:
                    await self.check_locations(new_checks)
                elif hub:
                    self.update_hub(hub, stage)
                goal_reached = stage is None if self.campaign else GOAL in self.pending_checks
                if goal_reached and not self.goal_sent:
                    await self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])
                    self.goal_sent = True

                self.reward_snapshot = current
                self.update_tech(current)
                await self.sync_deathlink(current)
                await self.deliver_trap(current)
                await self.deliver_rewards(current)
                await self.deliver_supplies(current)
                self.deliver_notice(current)

            try:
                await asyncio.wait_for(self.exit_event.wait(), timeout=0.75)
            except TimeoutError:
                pass


async def run(args):
    context = FFAContext(args.connect, args.password)
    context.server_task = asyncio.create_task(server_loop(context), name="Archipelago server")
    watcher = asyncio.create_task(context.watch(), name="Warcraft III status")
    if Utils.gui_enabled and not args.nogui:
        context.run_gui()
    context.run_cli()
    logger.info("Connect to your Warcraft III FFA slot. Use /link, /campaign, /watch, /rewards and /deathlink.")
    if not os.environ.get("DISPLAY") or not find_xdotool():
        logger.info("Updated maps receive items directly. Older maps need X11 and xdotool or the manual codes.")
    await context.exit_event.wait()
    await watcher
    await context.shutdown()


def main(*args):
    parser = get_base_parser(description="Warcraft III FFA Client")
    options = parser.parse_args(args)
    Utils.init_logging("WarcraftIIIFFAClient")
    asyncio.run(run(options))
