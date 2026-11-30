import random
import re
import time

from endstone import Player
from endstone.boss import BarColor, BarStyle
from endstone.inventory import ItemStack
from endstone.level import Location

from .db import REWARDS, choose_currency
from .i18n import lang_of, text, tr

REWARD_WORDS = {"iron": "заліза", "gold": "золота", "diamond": "діамантів"}
# Іконки валют у тексті: гліфи з паку меню (font/glyph_E3.png). §f перед гліфом — щоб колір тексту його не фарбував.
GLYPH = {"iron": "§f\ue300", "gold": "§f\ue301", "diamond": "§f\ue302"}
REWARD_COLORS = {"iron": "§f", "gold": "§6", "diamond": "§b"}
REWARD_NAMES = {"iron": "Залізо", "gold": "Золото", "diamond": "Діаманти"}
REWARD_WORDS_EN = {"iron": "iron", "gold": "gold", "diamond": "diamonds"}
REWARD_NAMES_EN = {"iron": "Iron", "gold": "Gold", "diamond": "Diamonds"}


def rname(reward: str, lang: str = "uk") -> str:
    return (REWARD_NAMES if lang == "uk" else REWARD_NAMES_EN)[reward]


def rword(reward: str, lang: str = "uk") -> str:
    return (REWARD_WORDS if lang == "uk" else REWARD_WORDS_EN)[reward]
REWARD_ITEMS = {
    "iron": "minecraft:iron_ingot",
    "gold": "minecraft:gold_ingot",
    "diamond": "minecraft:diamond",
}
def _actor_type(actor) -> str:
    try:
        return str(actor.type).lower()
    except Exception:
        return ""


def _is_villager(actor) -> bool:
    return "villager" in _actor_type(actor)


# Custom NPC models (pack «Elysium Leaderboards» 1.1.0+): an ore spirit of the factory's metal.
SPIRITS = {"iron": "elyzium:spirit_iron", "gold": "elyzium:spirit_gold", "diamond": "elyzium:spirit_diamond"}


def _spirit_of(point) -> str:
    return SPIRITS.get(point.reward, "elyzium:spirit_iron")


def _is_spirit(actor, want: str) -> bool:
    """The factory keeper: the spirit type of this factory. An unreadable type counts only with our tag."""
    kind = _actor_type(actor).strip()
    if kind:
        return kind == want
    return _actor_point_id(actor) is not None


def _is_old_npc(actor) -> bool:
    kind = _actor_type(actor).strip()
    return kind == "minecraft:npc" or kind == "npc"


def _is_real_npc(actor) -> bool:
    kind = _actor_type(actor).strip()
    if "villager" in kind:
        return False
    # Інколи type у щойно створеного NPC не читається, лишається стандартне ім'я NPC.
    if "npc" in kind:
        return True
    try:
        plain = _plain(str(actor.name_tag)).casefold()
    except Exception:
        plain = ""
    if plain == "npc" or plain.startswith("npc "):
        return True
    try:
        tags = list(actor.scoreboard_tags)
    except Exception:
        return False
    return any(isinstance(tag, str) and tag.startswith("tf") and tag[2:].isdigit() for tag in tags)


def _near(actor, home: tuple[float, float, float], radius: float) -> bool:
    try:
        loc = actor.location
    except Exception:
        return False
    dx = loc.x - home[0]
    dy = loc.y - home[1]
    dz = loc.z - home[2]
    return dx * dx + dy * dy + dz * dz <= radius * radius


def pid(player: Player) -> str:
    return player.xuid or str(player.unique_id)


def dimension_label(name: str, lang: str = "uk") -> str:
    key = name.lower().replace("minecraft:", "").replace("_", "")
    if key not in ("overworld", "nether", "theend"):
        return name
    return text(lang, f"ely.territory.dim.{key}")


def format_time(seconds: int) -> str:
    seconds = max(0, int(seconds))
    minutes, secs = divmod(seconds, 60)
    return f"{minutes}:{secs:02d}"


class TerritoryLogic:
    def __init__(self, plugin) -> None:
        self.plugin = plugin
        self._bars: dict[str, object] = {}
        self._bar_hold: dict[str, float] = {}
        self._particle_tick = 0
        self._economy_warned = False
        self._npcs: dict[int, object] = {}
        self._npc_cooldown: dict[int, int] = {}
        self._factory_state: dict[tuple[int, str], bool] = {}
        self._limit_said: dict[str, float] = {}

    def capture_limit(self, point) -> int:
        if point.reward in REWARDS:
            return self.plugin.factory_capture_seconds
        return self.plugin.capture_seconds

    def occupants(self, point) -> list[Player]:
        found = []
        for player in self.plugin.server.online_players:
            location = player.location
            if location.dimension.name == point.dimension and point.contains(location.block_x, location.block_z):
                found.append(player)
        return found

    def status_line(self, point, lang: str = "uk") -> str:
        people = self.occupants(point)
        capturing = [player for player in people if pid(player) != point.owner_id]
        if len(people) >= 2 and capturing:
            return text(lang, "ely.territory.status.paused")
        if len(capturing) == 1 and len(people) == 1:
            left = self.capture_limit(point) - point.progress.get(pid(capturing[0]), 0)
            return text(lang, "ely.territory.status.capturing", format_time(left))
        if point.owner_name:
            return f"§f{point.owner_name}"
        return text(lang, "ely.territory.status.free")

    def tick(self) -> None:
        try:
            self._tick()
        except Exception:
            self.plugin.logger.exception("Помилка тіку територій")

    def _tick(self) -> None:
        occupancy = self._occupancy()
        just_captured: set[int] = set()
        for point in list(self.plugin.storage.points.values()):
            if self._advance_capture(point, occupancy.get(point.id, [])):
                just_captured.add(point.id)
        self._advance_income(just_captured)
        self._notify_owners(occupancy)
        self._update_bars(occupancy)
        self._maintain_npcs()
        self._booster_tick = getattr(self, "_booster_tick", 0) + 1
        if self._booster_tick >= 10:
            self._booster_tick = 0
            self.plugin.boosters.keep_blocks()
        self._particle_tick += 1
        if self._particle_tick >= self.plugin.particle_interval:
            self._particle_tick = 0
            self._draw_borders()

    def _occupancy(self) -> dict[int, list[Player]]:
        occupancy: dict[int, list[Player]] = {}
        for player in self.plugin.server.online_players:
            location = player.location
            point = self.plugin.storage.overlap(
                location.dimension.name, location.block_x, location.block_z, location.block_x, location.block_z
            )
            if point is not None:
                occupancy.setdefault(point.id, []).append(player)
        return occupancy

    def _advance_capture(self, point, people: list[Player]) -> bool:
        present = {pid(player) for player in people}
        for xuid in list(point.progress):
            if xuid not in present or xuid == point.owner_id:
                del point.progress[xuid]
        if len(people) != 1:
            return False
        player = people[0]
        xuid = pid(player)
        if xuid == point.owner_id:
            return False
        if self.at_limit(xuid, point):
            point.progress.pop(xuid, None)
            self._limit_notice(player)
            return False
        point.progress[xuid] = point.progress.get(xuid, 0) + 1
        if point.progress[xuid] < self.capture_limit(point):
            return False
        self._complete(point, player)
        return True

    def owned_count(self, xuid: str) -> int:
        """Points only: factories are not limited."""
        return sum(
            1 for point in self.plugin.storage.points.values()
            if point.owner_id == xuid and point.reward not in REWARDS
        )

    def at_limit(self, xuid: str, point=None) -> bool:
        if point is not None and point.reward in REWARDS:
            return False
        limit = self.plugin.max_owned
        return limit > 0 and self.owned_count(xuid) >= limit

    def _limit_notice(self, player: Player) -> None:
        key = pid(player)
        now = time.monotonic()
        if now - self._limit_said.get(key, 0.0) < 15:
            return
        self._limit_said[key] = now
        player.send_message(tr(player, "ely.territory.limit", self.plugin.max_owned))

    def _complete(self, point, player: Player) -> None:
        previous_id = point.owner_id
        previous_name = point.owner_name
        point.owner_id = pid(player)
        point.owner_name = player.name
        point.progress.clear()
        self.plugin.boosters.reset(point.id)
        point.income_left = self.plugin.income_period(point.reward)
        point.notify_wait = 0
        player.send_message(self._captured_message(point, player))
        self._flash_success(player)
        if previous_id and previous_id != point.owner_id:
            previous = self._online(previous_id)
            if previous is not None:
                previous.send_message(tr(previous, "ely.territory.lost", point.name, player.name))
            elif previous_name:
                self.plugin.logger.info(f"{player.name} захопив «{point.name}» у {previous_name}, якого вже немає онлайн")
        self.plugin.logger.info(f"{player.name} захопив територію «{point.name}» (#{point.id})")

    def _advance_income(self, skip: set[int]) -> None:
        online = {pid(player): player for player in self.plugin.server.online_players}
        for point in self.plugin.storage.points.values():
            if not point.owner_id or point.id in skip:
                continue
            owner = online.get(point.owner_id)
            if owner is None:
                point.owner_id = None
                point.owner_name = None
                point.progress.clear()
                continue
            point.owner_name = owner.name
            if point.reward in REWARDS:
                on_point = self._owner_on_point(point, owner)
                self._factory_notice(point, owner, on_point)
                if not on_point:
                    continue
            point.income_left -= 1
            if point.income_left > 0:
                continue
            point.income_left = self.plugin.income_period(point.reward)
            self._payout(point, owner)

    # Factories count height: standing in a cave under the factory or flying high above it is
    # not "on the factory" (players got drops after leaving the diamond factory).
    FACTORY_BELOW = 4
    FACTORY_ABOVE = 16

    def _owner_on_point(self, point, owner: Player) -> bool:
        location = owner.location
        if location.dimension.name != point.dimension or not point.contains(location.block_x, location.block_z):
            return False
        if point.reward in REWARDS:
            return point.anchor_y - self.FACTORY_BELOW <= location.y <= point.anchor_y + self.FACTORY_ABOVE
        return True

    def _factory_notice(self, point, owner: Player, on_point: bool) -> None:
        key = (point.id, pid(owner))
        was = self._factory_state.get(key)
        self._factory_state[key] = on_point
        if was is None or was == on_point:
            return
        if on_point:
            owner.send_message(tr(owner, "ely.territory.factory.on", point.name))
        else:
            owner.send_message(tr(owner, "ely.territory.factory.off", point.name))

    def _captured_message(self, point, player) -> str:
        if point.reward in REWARDS:
            return tr(player, "ely.territory.captured.factory", point.name, self.plugin.income_period(point.reward),
                      rword(point.reward, lang_of(player)))
        return tr(player, "ely.territory.captured.point", point.name, self.plugin.income_seconds)

    def _payout(self, point, owner: Player) -> None:
        if point.reward in REWARDS:
            self._drop_reward(point, owner)
            return
        economy = self._economy()
        if economy is None:
            return
        currency = choose_currency(
            self.plugin.iron_chance,
            self.plugin.gold_chance,
            self.plugin.diamond_chance,
            random.randint(1, 100),
        )
        if currency is None:
            return
        amount = random.randint(self.plugin.income_min, self.plugin.income_max)
        if not economy.credit(owner, currency, amount):
            return
        color = REWARD_COLORS[currency]
        word = rword(currency, lang_of(owner))
        owner.send_message(tr(owner, "ely.territory.income.point", point.name, f"{GLYPH[currency]} {color}+{amount} {word}"))

    @staticmethod
    def _drop_y(dimension, point) -> float:
        """First free block above the anchor: an item spawned inside a block keeps popping out
        for a while and looks like the factory still drops after the owner left."""
        x, z = int(point.center_x), int(point.center_z)
        y = point.anchor_y + 1
        for _ in range(12):
            try:
                block_type = str(dimension.get_block_at(x, y, z).type)
            except Exception:
                break
            if block_type.endswith("air"):
                return y + 0.2
            y += 1
        return point.anchor_y + 1

    def _drop_reward(self, point, owner: Player) -> None:
        amount = random.randint(self.plugin.income_min, self.plugin.income_max)
        boost = self.plugin.boosters.take(point.id)
        amount *= boost
        try:
            dimension = owner.location.dimension
            spot = Location(dimension, point.center_x, self._drop_y(dimension, point), point.center_z)
            dimension.drop_item(spot, ItemStack(REWARD_ITEMS[point.reward], amount))
        except Exception:
            self.plugin.logger.exception(f"Не вдалося викинути ресурс заводу «{point.name}»")
            return
        color = REWARD_COLORS[point.reward]
        word = rword(point.reward, lang_of(owner))
        extra = " " + tr(owner, "ely.territory.income.boost", boost) if boost > 1 else ""
        owner.send_message(tr(owner, "ely.territory.income.factory", point.name, f"{GLYPH[point.reward]} {color}{amount} {word}{extra}"))

    def _economy(self):
        try:
            plugin = self.plugin.server.plugin_manager.get_plugin("economy")
        except Exception:
            plugin = None
        if plugin is None or not plugin.is_enabled:
            if not self._economy_warned:
                self.plugin.logger.warning("Економіка недоступна, виплати за території пропущено.")
                self._economy_warned = True
            return None
        self._economy_warned = False
        return plugin

    def _notify_owners(self, occupancy: dict[int, list[Player]]) -> None:
        online = {pid(player): player for player in self.plugin.server.online_players}
        for point in self.plugin.storage.points.values():
            if point.notify_wait > 0:
                point.notify_wait -= 1
            if not point.owner_id:
                continue
            people = occupancy.get(point.id, [])
            if len(people) != 1 or pid(people[0]) == point.owner_id:
                continue
            owner = online.get(point.owner_id)
            if owner is None or pid(owner) == pid(people[0]):
                continue
            if point.notify_wait > 0:
                continue
            captor = people[0]
            left = self.capture_limit(point) - point.progress.get(pid(captor), 0)
            owner.send_message(tr(owner, "ely.territory.under_attack", captor.name, point.name,
                                  f"{point.min_x}, {point.anchor_y}, {point.min_z}, {dimension_label(point.dimension, lang_of(owner))}",
                                  format_time(left)))
            point.notify_wait = self.plugin.notify_cooldown

    def on_quit(self, player: Player) -> None:
        xuid = pid(player)
        self._clear_bar(xuid)
        self._bar_hold.pop(xuid, None)
        for point in self.plugin.storage.points.values():
            point.progress.pop(xuid, None)
            if point.owner_id == xuid:
                point.owner_id = None
                point.owner_name = None
                point.income_left = 0
                point.notify_wait = 0

    def _update_bars(self, occupancy: dict[int, list[Player]]) -> None:
        now = time.monotonic()
        standing: dict[str, tuple] = {}
        for point_id, people in occupancy.items():
            point = self.plugin.storage.points.get(point_id)
            if point is None:
                continue
            for player in people:
                standing[pid(player)] = (point, people)
        for player in self.plugin.server.online_players:
            xuid = pid(player)
            hold = self._bar_hold.get(xuid)
            if hold is not None and now < hold:
                continue
            self._bar_hold.pop(xuid, None)
            state = standing.get(xuid)
            if state is None:
                self._clear_bar(xuid)
                continue
            self._apply_bar(player, state[0], state[1])

    def _apply_bar(self, player: Player, point, people: list[Player]) -> None:
        xuid = pid(player)
        total = max(1, self.capture_limit(point))
        if point.owner_id == xuid:
            others = [other for other in people if pid(other) != xuid]
            if not others:
                self._clear_bar(xuid)
                return
            threat = max((point.progress.get(pid(other), 0) for other in others), default=0)
            self._set_bar(player, BarColor.RED, threat / total, tr(player, "ely.territory.bar.threat"))
            return
        progress = point.progress.get(xuid, 0)
        if len(people) == 1 and self.at_limit(xuid, point):
            self._set_bar(player, BarColor.RED, 0.0, tr(player, "ely.territory.bar.limit", self.plugin.max_owned))
            return
        if len(people) == 1:
            left = total - progress
            self._set_bar(player, BarColor.YELLOW, progress / total, tr(player, "ely.territory.bar.capture", format_time(left)))
        else:
            self._set_bar(player, BarColor.RED, progress / total, tr(player, "ely.territory.bar.paused"))

    def _flash_success(self, player: Player) -> None:
        self._set_bar(player, BarColor.GREEN, 1.0, tr(player, "ely.territory.bar.done"))
        self._bar_hold[pid(player)] = time.monotonic() + 2.0

    def _set_bar(self, player: Player, color: BarColor, progress: float, title: str) -> None:
        xuid = pid(player)
        bar = self._bars.get(xuid)
        if bar is None:
            bar = self.plugin.server.create_boss_bar(title, color, BarStyle.SOLID)
            bar.add_player(player)
            self._bars[xuid] = bar
        else:
            try:
                if player not in bar.players:
                    bar.add_player(player)
            except Exception:
                bar.add_player(player)
        bar.color = color
        bar.title = title
        bar.progress = min(1.0, max(0.0, progress))
        bar.is_visible = True

    def _clear_bar(self, xuid: str) -> None:
        bar = self._bars.pop(xuid, None)
        if bar is not None:
            bar.remove_all()

    def clear_all_bars(self) -> None:
        for xuid in list(self._bars):
            self._clear_bar(xuid)
        self._bar_hold.clear()

    def on_interact(self, event) -> None:
        point = self._point_from_actor(event.actor)
        if point is None or point.reward not in REWARDS:
            return
        event.cancel()
        from . import ui

        ui.open_exchange(self.plugin, event.player, point)

    def on_damage(self, event) -> None:
        if self._point_from_actor(event.actor) is not None:
            event.cancel()

    def forget_npc(self, point) -> None:
        cached = self._npcs.pop(point.id, None)
        if cached is not None:
            _try_remove(cached)
        try:
            dimension = self.plugin.server.level.get_dimension(point.dimension)
            actors = list(dimension.actors)
        except Exception:
            return
        tag = f"tf{point.id}"
        for actor in actors:
            try:
                if tag in actor.scoreboard_tags:
                    actor.remove()
            except Exception:
                continue

    def _point_from_actor(self, actor):
        point_id = _actor_point_id(actor)
        if point_id is None:
            return None
        return self.plugin.storage.points.get(point_id)

    def _maintain_npcs(self) -> None:
        factories = [point for point in self.plugin.storage.points.values() if point.reward in REWARDS]
        if not factories:
            return
        loaded = {}
        for player in self.plugin.server.online_players:
            loaded.setdefault(player.location.dimension.name, player.location.dimension)
        grouped: dict[str, list] = {}
        for point in factories:
            grouped.setdefault(point.dimension, []).append(point)
        for dimension_name, group in grouped.items():
            dimension = loaded.get(dimension_name)
            if dimension is None:
                continue
            found: dict[int, list] = {}
            try:
                actors = list(dimension.actors)
            except Exception:
                continue
            for actor in actors:
                point_id = _actor_point_id(actor)
                if point_id is not None:
                    found.setdefault(point_id, []).append(actor)
            for point in group:
                home = _npc_home(point)
                want = _spirit_of(point)
                for actor in found.get(point.id, []):
                    if _alive(actor) and not _is_spirit(actor, want):
                        _try_remove(actor)  # old vanilla NPC or a spirit of another metal
                for actor in actors:
                    if _alive(actor) and (_is_villager(actor) and _near(actor, home, 16) or _is_old_npc(actor) and _near(actor, home, 6)):
                        _try_remove(actor)
                crew = [actor for actor in found.get(point.id, []) if _alive(actor) and _is_spirit(actor, want)]
                if not crew:
                    crew = [
                        actor
                        for actor in actors
                        if _alive(actor) and _actor_type(actor).strip() == want and _near(actor, home, 6)
                    ]
                keeper = crew[0] if crew else None
                for actor in crew[1:]:
                    _try_remove(actor)
                if keeper is None:
                    left = self._npc_cooldown.get(point.id, 0)
                    if left > 0:
                        self._npc_cooldown[point.id] = left - 1
                        continue
                    self._spawn_npc(point, dimension)
                else:
                    self._npc_cooldown.pop(point.id, None)
                    self._npcs[point.id] = keeper
                    self._leash(keeper, point, dimension)

    def _spawn_npc(self, point, dimension) -> None:
        x, y, z = _npc_home(point)
        home = (x, y, z)
        try:
            actors = list(dimension.actors)
        except Exception:
            actors = []
        want = _spirit_of(point)
        existing = [actor for actor in actors if _alive(actor) and _actor_type(actor).strip() == want and _near(actor, home, 6)]
        actor = existing[0] if existing else None
        for extra in existing[1:]:
            _try_remove(extra)
        if actor is None:
            try:
                actor = dimension.spawn_actor(Location(dimension, x, y, z), want)
            except Exception:
                self._npc_cooldown[point.id] = 30
                return
            if actor is not None and _is_villager(actor):
                _try_remove(actor)
                self._npc_cooldown[point.id] = 30
                return
        if actor is None:
            self._npc_cooldown[point.id] = 30
            return
        self._npc_cooldown.pop(point.id, None)
        self._dress_npc(actor, point)
        self._npcs[point.id] = actor

    def _dress_npc(self, actor, point) -> None:
        try:
            actor.name_tag = _npc_title(point)
            actor.is_name_tag_visible = True
            actor.is_name_tag_always_visible = True
            actor.add_scoreboard_tag(f"tf{point.id}")
        except Exception:
            self.plugin.logger.exception(f"Не вдалося підписати NPC заводу «{point.name}»")

    def _leash(self, actor, point, dimension) -> None:
        x, y, z = _npc_home(point)
        try:
            loc = actor.location
            if abs(loc.x - x) > 0.8 or abs(loc.z - z) > 0.8 or abs(loc.y - y) > 1.2:
                actor.teleport(Location(dimension, x, y, z))
            title = _npc_title(point)
            if actor.name_tag != title:
                actor.name_tag = title
        except Exception:
            self._npcs.pop(point.id, None)

    def _draw_borders(self) -> None:
        radius = self.plugin.particle_radius
        radius_sq = radius * radius
        particle = self.plugin.particle
        for player in self.plugin.server.online_players:
            location = player.location
            for point in self.plugin.storage.points.values():
                if location.dimension.name != point.dimension:
                    continue
                dx = location.x - point.center_x
                dz = location.z - point.center_z
                if dx * dx + dz * dz > radius_sq:
                    continue
                y = location.y
                for x, z in _border(point):
                    try:
                        player.spawn_particle(particle, x + 0.5, y, z + 0.5)
                    except Exception:
                        continue

    def teleport(self, player: Player, point) -> None:
        try:
            dimension = self.plugin.server.level.get_dimension(point.dimension)
        except Exception:
            player.send_message(tr(player, "ely.territory.tp.no_dim"))
            return
        destination = Location(dimension, point.center_x, point.anchor_y + 1, point.center_z)
        player.teleport(destination)
        player.send_message(tr(player, "ely.territory.tp.done", point.name))

    def _online(self, xuid: str) -> Player | None:
        for player in self.plugin.server.online_players:
            if pid(player) == xuid:
                return player
        return None


def _border(point, step: int = 2) -> list[tuple[int, int]]:
    columns: set[tuple[int, int]] = set()
    xs = list(range(point.min_x, point.max_x + 1, step))
    zs = list(range(point.min_z, point.max_z + 1, step))
    if point.max_x not in xs:
        xs.append(point.max_x)
    if point.max_z not in zs:
        zs.append(point.max_z)
    for x in xs:
        columns.add((x, point.min_z))
        columns.add((x, point.max_z))
    for z in zs:
        columns.add((point.min_x, z))
        columns.add((point.max_x, z))
    return list(columns)


def _plain(text: str) -> str:
    return re.sub(r"§.", "", text)


def _npc_home(point) -> tuple[float, float, float]:
    return point.center_x + 2, float(point.anchor_y + 1), point.center_z


def _npc_title(point) -> str:
    return f"§e{point.name} §7· {REWARD_NAMES[point.reward]}"


def _actor_point_id(actor) -> int | None:
    try:
        tags = actor.scoreboard_tags
    except Exception:
        return None
    for tag in tags:
        if isinstance(tag, str) and tag.startswith("tf") and tag[2:].isdigit():
            return int(tag[2:])
    return None


def _alive(actor) -> bool:
    try:
        return bool(actor.is_valid) and not actor.is_dead
    except Exception:
        return False


def _try_remove(actor) -> None:
    try:
        actor.remove()
    except Exception:
        return
