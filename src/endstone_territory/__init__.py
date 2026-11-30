from pathlib import Path

from endstone import Player
from endstone.command import Command, CommandSender
from endstone.event import (
    ActorDamageEvent,
    BlockBreakEvent,
    EventPriority,
    PlayerInteractActorEvent,
    PlayerQuitEvent,
    event_handler,
)
from endstone.plugin import Plugin

from . import ui
from .i18n import tr
from .booster import Boosters
from .waypoints import Waypoints
from .db import Storage
from .logic import TerritoryLogic

__all__ = ["TerritoryPlugin"]


def _int(config: dict, key: str, default: int, minimum: int = 1) -> int:
    try:
        value = int(config.get(key, default))
    except (TypeError, ValueError):
        value = default
    return max(minimum, value)


class TerritoryPlugin(Plugin):
    prefix = "Territory"
    api_version = "0.11"
    soft_depend = ["economy"]

    commands = {
        "territory": {
            "description": "ely.cmd.territory",
            # Free-text args: literal words "booster" and "booster remove" made two enums with one name,
            # and the client rejected "/territory booster" with a syntax error.
            "usages": ["/territory", "/territory <action: str> [option: str]"],
            "permissions": ["territory.use"],
        }
    }

    permissions = {
        "territory.use": {
            "description": "Меню захвату територій",
            "default": True,
        },
        "territory.admin": {
            "description": "Створення, перейменування і видалення точок захвату",
            "default": False,
        },
    }

    def on_enable(self) -> None:
        self.save_default_config()
        config = self.config or {}
        database = config.get("database") or {}

        self.size = _int(config, "size", 10)
        self.capture_seconds = _int(config, "capture_seconds", 120)
        self.income_seconds = _int(config, "income_seconds", 30)
        self.income_min = _int(config, "income_min", 1)
        self.income_max = max(self.income_min, _int(config, "income_max", 3))
        self.iron_chance = _int(config, "iron_chance", 50, minimum=0)
        self.gold_chance = _int(config, "gold_chance", 30, minimum=0)
        self.diamond_chance = _int(config, "diamond_chance", 10, minimum=0)
        self.notify_cooldown = _int(config, "notify_cooldown", 10, minimum=0)
        # Скільки точок може тримати один гравець (заводи не рахуються). 0 — без обмеження.
        self.max_owned = _int(config, "max_owned", 2, minimum=0)
        self.particle = str(config.get("particle") or "minecraft:villager_happy")
        self.particle_interval = _int(config, "particle_interval", 2)
        self.particle_radius = _int(config, "particle_radius", 48)
        self.factory_size = _int(config, "factory_size", 20)
        self.factory_capture_seconds = _int(config, "factory_capture_seconds", 240)
        self.factory_caps = {
            "iron": _int(config, "factory_iron", 3, minimum=0),
            "gold": _int(config, "factory_gold", 2, minimum=0),
            "diamond": _int(config, "factory_diamond", 1, minimum=0),
        }
        self.factory_income = {
            "iron": _int(config, "factory_iron_seconds", 30),
            "gold": _int(config, "factory_gold_seconds", 45),
            "diamond": _int(config, "factory_diamond_seconds", 60),
        }
        # Старий config.toml на сервері лишає villager, і тоді спавн щоразу дає жителя.
        self.npc_type = "minecraft:npc"

        self.storage = Storage(Path(self.data_folder) / str(database.get("file", "territory.db")))
        self.boosters = Boosters(self, config)
        self.logic = TerritoryLogic(self)
        self.register_events(self)
        self.get_command("territory").executor = self
        self.server.scheduler.run_task(self, self.logic.tick, delay=20, period=20)
        self.waypoints = Waypoints(self, config)
        self.waypoints.start()
        factories = sum(1 for point in self.storage.points.values() if point.reward)
        self.logger.info(f"Завантажено точок: {len(self.storage.points) - factories}, заводів: {factories}")

    def income_period(self, reward: str | None) -> int:
        """Секунди між виплатами. У заводів свій інтервал, у точок загальний."""
        if reward in self.factory_income:
            return self.factory_income[reward]
        return self.income_seconds

    def on_disable(self) -> None:
        logic = getattr(self, "logic", None)
        if logic is not None:
            logic.clear_all_bars()
        self.server.scheduler.cancel_tasks(self)
        storage = getattr(self, "storage", None)
        if storage is not None:
            storage.close()

    def capture_seconds_for(self, point) -> int:
        return self.logic.capture_limit(point)

    @event_handler
    def on_quit(self, event: PlayerQuitEvent) -> None:
        self.logic.on_quit(event.player)

    @event_handler
    def on_interact_actor(self, event: PlayerInteractActorEvent) -> None:
        self.logic.on_interact(event)

    @event_handler
    def on_actor_damage(self, event: ActorDamageEvent) -> None:
        self.logic.on_damage(event)

    @event_handler(priority=EventPriority.HIGH)
    def on_block_break(self, event: BlockBreakEvent) -> None:
        block = event.block
        point_id = self.boosters.point_at(block.dimension.name, block.x, block.y, block.z)
        if point_id is None:
            return
        event.cancel()  # the booster block stays; each finished break counts as one hit
        self.boosters.hit(event.player, point_id)

    def on_command(self, sender: CommandSender, command: Command, args: list[str]) -> bool:
        if not isinstance(sender, Player):
            sender.send_message(tr(sender, "ely.territory.players_only"))
            return True
        if args and args[0].lower() == "booster":
            if not sender.has_permission("territory.admin"):
                sender.send_message(tr(sender, "ely.territory.no_permission"))
                return True
            if len(args) > 1 and args[1].lower() == "remove":
                sender.send_message(self.boosters.remove(sender))
            else:
                sender.send_message(self.boosters.place(sender))
            return True
        if args and args[0].lower() == "admin":
            ui.open_admin(self, sender)
            return True
        ui.open_menu(self, sender)
        return True
