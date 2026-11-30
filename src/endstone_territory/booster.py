"""Factory booster: a hard block on the factory. The owner breaks it N times (the block stays),
and the next M drops of that factory are multiplied. Placed by an admin with /territory booster.

Pedestal (16.11.2026): the booster stands one block above the floor, wrapped by 8 stairs of the
floor's material, high side towards the booster. Old boosters (in the floor) are raised by
keep_blocks() as soon as their chunk is loaded; every changed block is kept in boosters.json
("decor" with the original block) so /territory booster remove puts everything back."""

import json
import math
from pathlib import Path

from endstone import Player
from endstone.level import Location

from .i18n import tr


class Boosters:
    def __init__(self, plugin, config: dict) -> None:
        self.plugin = plugin
        self.block = str(config.get("booster_block") or "minecraft:crying_obsidian")
        self.hits_needed = max(1, int(config.get("booster_hits", 3)))
        self.multiplier = max(2, int(config.get("booster_multiplier", 3)))
        self.boosted_drops = max(1, int(config.get("booster_drops", 2)))
        self.pedestal = bool(config.get("booster_pedestal", True))
        self._path = Path(plugin.data_folder) / "boosters.json"
        self.positions: dict[int, dict] = self._load()
        self.hits: dict[int, int] = {}
        self.left: dict[int, int] = {}

    # ---- storage ----

    def _load(self) -> dict[int, dict]:
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            return {int(k): dict(v) for k, v in raw.items()}
        except FileNotFoundError:
            return {}
        except Exception:
            self.plugin.logger.exception("Не вдалося прочитати boosters.json")
            return {}

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps({str(k): v for k, v in self.positions.items()}, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- admin ----

    def place(self, player: Player) -> str:
        loc = player.location
        bx, bz = math.floor(loc.x), math.floor(loc.z)
        point = self.plugin.storage.overlap(loc.dimension.name, bx, bz, bx, bz)
        self.plugin.logger.info(
            f"/territory booster від {player.name} на {bx} {math.floor(loc.y)} {bz} ({loc.dimension.name}): "
            f"{'завод «' + point.name + '»' if point and point.reward else 'не на заводі'}"
        )
        if point is None or not point.reward:
            return self._nearest_hint(loc.dimension.name, bx, bz)
        floor_y = math.floor(loc.y) - 1
        old = self.positions.get(point.id)
        if old is not None:
            self._restore(old)
        try:
            floor = loc.dimension.get_block_at(bx, floor_y, bz)
            floor_type = str(floor.type)
            if self.pedestal:
                y = floor_y + 1
                block = loc.dimension.get_block_at(bx, y, bz)
            else:
                y, block = floor_y, floor
            original = str(block.type)
            block.set_type(self.block)
        except Exception:
            self.plugin.logger.exception("Не вдалося поставити підсилювач")
            return "§cНе вдалося поставити блок."
        pos = {"dimension": loc.dimension.name, "x": bx, "y": y, "z": bz, "original": original}
        if self.pedestal:
            pos["pedestal"] = True
            pos["decor"] = self._stairs(loc.dimension, bx, y, bz, floor_type)
            # Step off: the booster now fills the block where the admin stood.
            try:
                player.teleport(Location(loc.dimension, bx + 0.5, y + 1, bz - 1.5))
            except Exception:
                pass
        self.positions[point.id] = pos
        self._save()
        return f"§aПідсилювач заводу §f«{point.name}» §aпоставлено ({bx} {y} {bz})."

    # ---- pedestal ----

    STAIRS = {
        "mossy_stone_bricks": "minecraft:mossy_stone_brick_stairs",
        "stone_bricks": "minecraft:stone_brick_stairs",
        "cobblestone": "minecraft:stone_brick_stairs",
        "mossy_cobblestone": "minecraft:mossy_cobblestone_stairs",
        "tuff_bricks": "minecraft:tuff_brick_stairs",
        "polished_tuff": "minecraft:polished_tuff_stairs",
        "tuff": "minecraft:tuff_stairs",
        "deepslate_bricks": "minecraft:deepslate_brick_stairs",
        "polished_deepslate": "minecraft:polished_deepslate_stairs",
        "polished_blackstone_bricks": "minecraft:polished_blackstone_brick_stairs",
        "bricks": "minecraft:brick_stairs",
        "sandstone": "minecraft:sandstone_stairs",
        "stone": "minecraft:stone_stairs",
    }
    # (dx, dz, weirdo_direction): the high side faces the booster. 0 = east, 1 = west, 2 = south, 3 = north.
    # Corners take one of the two directions; Bedrock draws them as outer corners next to the side stairs.
    RING = (
        (0, -1, 2), (0, 1, 3), (-1, 0, 0), (1, 0, 1),
        (-1, -1, 2), (1, -1, 2), (-1, 1, 3), (1, 1, 3),
    )

    def stairs_for(self, floor_type: str) -> str:
        return self.STAIRS.get(floor_type.split(":")[-1], "minecraft:stone_brick_stairs")

    def _stairs(self, dimension, x: int, y: int, z: int, floor_type: str) -> list[dict]:
        """Puts 8 stairs around (x, y, z) where the space is free. Returns what was replaced."""
        stair = self.stairs_for(floor_type)
        decor = []
        for dx, dz, direction in self.RING:
            try:
                block = dimension.get_block_at(x + dx, y, z + dz)
                before = str(block.type)
                if before.split(":")[-1] not in ("air", "short_grass", "tall_grass", "snow_layer"):
                    continue
                data = self.plugin.server.create_block_data(stair, {"weirdo_direction": direction, "upside_down_bit": False})
                block.set_data(data)
                decor.append({"x": x + dx, "y": y, "z": z + dz, "original": before})
            except Exception:
                self.plugin.logger.exception("Не вдалося поставити сходинку підсилювача")
        return decor

    def _raise(self, point_id: int, pos: dict, dimension) -> None:
        """Old booster in the floor: floor block back, booster one block up, stairs around."""
        x, y, z = pos["x"], pos["y"], pos["z"]
        floor_type = pos.get("original") or "minecraft:stone_bricks"
        above = dimension.get_block_at(x, y + 1, z)
        if str(above.type).split(":")[-1] != "air":
            self.plugin.logger.warning(f"Підсилювач {point_id}: над ним не повітря ({above.type}), не піднімаю")
            pos["pedestal"] = "blocked"
            self._save()
            return
        dimension.get_block_at(x, y, z).set_type(floor_type)
        above.set_type(self.block)
        pos.update({"y": y + 1, "original": "minecraft:air", "pedestal": True})
        pos["decor"] = self._stairs(dimension, x, y + 1, z, floor_type)
        self.hits.pop(point_id, None)
        self._save()
        self.plugin.logger.info(f"Підсилювач {point_id} піднято на постамент ({x} {y + 1} {z}), сходинок: {len(pos['decor'])}")

    def _nearest_hint(self, dimension: str, x: int, z: int) -> str:
        factories = [p for p in self.plugin.storage.points.values() if p.reward and p.dimension == dimension]
        if not factories:
            return "§cЗаводів у цьому вимірі немає."
        def dist(p):
            dx = max(p.min_x - x, 0, x - p.max_x)
            dz = max(p.min_z - z, 0, z - p.max_z)
            return (dx * dx + dz * dz) ** 0.5
        near = min(factories, key=dist)
        return (
            f"§cВи не на заводі (ви на {x} {z}). Найближчий — §f«{near.name}»§c за §f{dist(near):.0f} §cблоків: "
            f"X {near.min_x}..{near.max_x}, Z {near.min_z}..{near.max_z}. Станьте всередині цих меж."
        )

    def remove(self, player: Player) -> str:
        loc = player.location
        point = self.plugin.storage.overlap(loc.dimension.name, loc.block_x, loc.block_z, loc.block_x, loc.block_z)
        if point is None or point.id not in self.positions:
            return "§cНа цьому заводі підсилювача немає."
        self._restore(self.positions.pop(point.id))
        self._save()
        self.hits.pop(point.id, None)
        self.left.pop(point.id, None)
        return f"§aПідсилювач заводу §f«{point.name}» §aприбрано."

    def _restore(self, pos: dict) -> None:
        try:
            dimension = self.plugin.server.level.get_dimension(pos["dimension"])
            dimension.get_block_at(pos["x"], pos["y"], pos["z"]).set_type(pos.get("original") or "minecraft:stone")
            for item in pos.get("decor") or []:
                dimension.get_block_at(item["x"], item["y"], item["z"]).set_type(item.get("original") or "minecraft:air")
        except Exception:
            pass

    # ---- gameplay ----

    def point_at(self, dimension: str, x: int, y: int, z: int) -> int | None:
        for point_id, pos in self.positions.items():
            if pos["dimension"] == dimension and pos["x"] == x and pos["y"] == y and pos["z"] == z:
                return point_id
        return None

    def hit(self, player: Player, point_id: int) -> None:
        point = self.plugin.storage.points.get(point_id)
        if point is None:
            return
        from .logic import pid

        if point.owner_id != pid(player):
            player.send_message(tr(player, "ely.territory.booster.owner_only"))
            return
        if self.left.get(point_id, 0) > 0:
            player.send_message(tr(player, "ely.territory.booster.active", self.left[point_id], self.multiplier))
            return
        hits = self.hits.get(point_id, 0) + 1
        if hits < self.hits_needed:
            self.hits[point_id] = hits
            player.send_message(tr(player, "ely.territory.booster.hits", hits, self.hits_needed))
            return
        self.hits[point_id] = 0
        self.left[point_id] = self.boosted_drops
        player.send_message(tr(player, "ely.territory.booster.charged", self.boosted_drops, self.multiplier))

    def take(self, point_id: int) -> int:
        """Multiplier for the drop happening now (1 if no boost)."""
        left = self.left.get(point_id, 0)
        if left <= 0:
            return 1
        self.left[point_id] = left - 1
        return self.multiplier

    def reset(self, point_id: int) -> None:
        """New owner: charge and progress do not carry over."""
        self.hits.pop(point_id, None)
        self.left.pop(point_id, None)

    def keep_blocks(self) -> None:
        """Puts the booster back if something removed it (explosion, admin tools)."""
        for point_id, pos in list(self.positions.items()):
            try:
                dimension = self.plugin.server.level.get_dimension(pos["dimension"])
                chunk = (pos["x"] >> 4, pos["z"] >> 4)
                if chunk not in {(c.x, c.z) for c in dimension.loaded_chunks}:
                    continue
                if self.pedestal and not pos.get("pedestal"):
                    self._raise(point_id, pos, dimension)
                    continue
                block = dimension.get_block_at(pos["x"], pos["y"], pos["z"])
                if str(block.type) != self.block:
                    block.set_type(self.block)
            except Exception:
                continue
