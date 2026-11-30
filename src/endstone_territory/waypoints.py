"""Locator bar markers (the strip above the hotbar).

The markers themselves are drawn by the script of the behavior pack `elysium_waypoints`
(Script API LocatorBar, stable in @minecraft/server 2.7+). This module only tells the script
where they are: factories and capture points come from this plugin, the spawn and the mine
from [waypoints.places] in config.toml. The list is sent as
`scriptevent elyzium:waypoints <json>` a few seconds after start and then every minute,
so new or deleted points show up on their own. The script ignores a list it already has.

Players themselves are hidden from the bar by the world game rule `playerWaypoints = off`.
"""

import json

DEFAULT_COLORS = {
    "diamond": "#33E6D9",  # turquoise
    "gold": "#FFD21A",     # yellow
    "iron": "#FFFFFF",     # white
    "point": "#FF8C1A",    # orange: capture points
    "spawn": "#33E633",    # green
    "mine": "#B45CFF",     # purple
}
DEFAULT_TEXTURES = {
    "diamond": "minecraft:square",
    "gold": "minecraft:square",
    "iron": "minecraft:square",
    "point": "minecraft:circle",
    "spawn": "minecraft:small_star",
    "mine": "minecraft:small_square",
}
TEXTURES = {"minecraft:circle", "minecraft:small_square", "minecraft:small_star", "minecraft:square"}
EVENT = "elyzium:waypoints"


def rgb(text: str) -> list[float]:
    raw = str(text).strip().lstrip("#")
    try:
        value = int(raw, 16)
    except ValueError:
        value = 0xFFFFFF
    return [round(((value >> shift) & 0xFF) / 255, 3) for shift in (16, 8, 0)]


class Waypoints:
    def __init__(self, plugin, config: dict) -> None:
        self.plugin = plugin
        section = dict(config.get("waypoints") or {})
        self.enabled = bool(section.get("enabled", True))
        self.hide = {str(kind) for kind in list(section.get("hide") or [])}
        self.colors = dict(DEFAULT_COLORS)
        self.colors.update({str(k): str(v) for k, v in dict(section.get("colors") or {}).items()})
        self.textures = dict(DEFAULT_TEXTURES)
        for key, value in dict(section.get("textures") or {}).items():
            if str(value) in TEXTURES:
                self.textures[str(key)] = str(value)
        self.places = []
        for raw in list(section.get("places") or []):
            item = dict(raw)
            try:
                self.places.append(
                    (str(item.get("kind") or "spawn"), str(item.get("dimension") or "overworld"),
                     float(item["x"]), float(item["y"]), float(item["z"]))
                )
            except (KeyError, TypeError, ValueError):
                plugin.logger.warning(f"Мітка без координат у [waypoints.places]: {item}")

    def start(self) -> None:
        if not self.enabled:
            return
        scheduler = self.plugin.server.scheduler
        scheduler.run_task(self.plugin, self.push, delay=200, period=1200)

    def _item(self, kind: str, dimension: str, x: float, y: float, z: float) -> dict:
        return {
            "d": dimension.lower(),
            "x": round(x, 1),
            "y": round(y, 1),
            "z": round(z, 1),
            "t": self.textures.get(kind, "minecraft:circle"),
            "c": rgb(self.colors.get(kind, "#FFFFFF")),
        }

    def payload(self) -> str:
        items = []
        for kind, dimension, x, y, z in self.places:
            if kind not in self.hide:
                items.append(self._item(kind, dimension, x, y, z))
        for point in sorted(self.plugin.storage.points.values(), key=lambda p: p.id):
            kind = point.reward if point.is_factory else "point"
            if kind in self.hide:
                continue
            items.append(self._item(kind, point.dimension, point.center_x, point.anchor_y + 1, point.center_z))
        return json.dumps({"p": items}, separators=(",", ":"), ensure_ascii=True)

    def push(self) -> None:
        raw = self.payload()
        if len(raw) > 30000:
            self.plugin.logger.warning("Забагато міток для панелі локатора, список не надіслано.")
            return
        from endstone.command import CommandSenderWrapper

        console = self.plugin.server.command_sender
        try:
            sender = CommandSenderWrapper(console, on_message=lambda _m: None, on_error=lambda m: self._error(m))
        except Exception:
            sender = console
        try:
            self.plugin.server.dispatch_command(sender, f"scriptevent {EVENT} {raw}")
        except Exception:
            self.plugin.logger.exception("Не вдалося надіслати мітки на панель локатора")

    def _error(self, message) -> None:
        self.plugin.logger.warning(f"Мітки панелі локатора: {message}")
