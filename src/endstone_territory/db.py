import re
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS points (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    dimension   TEXT NOT NULL,
    min_x       INTEGER NOT NULL,
    min_z       INTEGER NOT NULL,
    max_x       INTEGER NOT NULL,
    max_z       INTEGER NOT NULL,
    anchor_y    INTEGER NOT NULL,
    created_at  INTEGER NOT NULL,
    reward      TEXT
);
"""

REWARDS = ("iron", "gold", "diamond")


@dataclass
class Point:
    id: int
    name: str
    dimension: str
    min_x: int
    min_z: int
    max_x: int
    max_z: int
    anchor_y: int
    reward: str | None = None
    owner_id: str | None = None
    owner_name: str | None = None
    income_left: int = 0
    notify_wait: int = 0
    progress: dict[str, int] = field(default_factory=dict)

    def contains(self, x: int, z: int) -> bool:
        return self.min_x <= x <= self.max_x and self.min_z <= z <= self.max_z

    def overlaps(self, dimension: str, min_x: int, min_z: int, max_x: int, max_z: int) -> bool:
        if dimension != self.dimension:
            return False
        return not (max_x < self.min_x or min_x > self.max_x or max_z < self.min_z or min_z > self.max_z)

    @property
    def center_x(self) -> float:
        return (self.min_x + self.max_x + 1) / 2

    @property
    def center_z(self) -> float:
        return (self.min_z + self.max_z + 1) / 2

    @property
    def is_free(self) -> bool:
        return self.owner_id is None

    @property
    def is_factory(self) -> bool:
        return self.reward in REWARDS


def choose_currency(iron: int, gold: int, diamond: int, roll: int) -> str | None:
    """roll is 1..100. Anything past the three chances is an empty payout."""
    if roll <= iron:
        return "iron"
    if roll <= iron + gold:
        return "gold"
    if roll <= iron + gold + diamond:
        return "diamond"
    return None


def clean_name(text: str) -> str:
    return " ".join(re.sub(r"§.", "", str(text)).split())[:32]


class Storage:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode = WAL")
        self._db.executescript(SCHEMA)
        self._ensure_reward_column()
        self._db.commit()
        self.points: dict[int, Point] = {}
        self._load()

    def _ensure_reward_column(self) -> None:
        columns = {row[1] for row in self._db.execute("PRAGMA table_info(points)")}
        if "reward" not in columns:
            self._db.execute("ALTER TABLE points ADD COLUMN reward TEXT")

    def close(self) -> None:
        self._db.commit()
        self._db.close()

    def _load(self) -> None:
        self.points.clear()
        for row in self._db.execute("SELECT * FROM points ORDER BY id"):
            point = Point(
                id=row["id"],
                name=row["name"],
                dimension=row["dimension"],
                min_x=row["min_x"],
                min_z=row["min_z"],
                max_x=row["max_x"],
                max_z=row["max_z"],
                anchor_y=row["anchor_y"],
                reward=row["reward"],
            )
            self.points[point.id] = point

    def overlap(self, dimension: str, min_x: int, min_z: int, max_x: int, max_z: int) -> Point | None:
        for point in self.points.values():
            if point.overlaps(dimension, min_x, min_z, max_x, max_z):
                return point
        return None

    def count_reward(self, reward: str) -> int:
        return sum(1 for point in self.points.values() if point.reward == reward)

    def create(
        self,
        name: str,
        dimension: str,
        min_x: int,
        min_z: int,
        max_x: int,
        max_z: int,
        anchor_y: int,
        reward: str | None = None,
    ) -> Point:
        now = int(time.time())
        label = "Завод" if reward else "Точка"
        cur = self._db.execute(
            "INSERT INTO points(name, dimension, min_x, min_z, max_x, max_z, anchor_y, created_at, reward) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (name or label, dimension, min_x, min_z, max_x, max_z, anchor_y, now, reward),
        )
        point_id = int(cur.lastrowid)
        if not name:
            name = f"{label} {point_id}"
            self._db.execute("UPDATE points SET name = ? WHERE id = ?", (name, point_id))
        self._db.commit()
        point = Point(
            id=point_id,
            name=name,
            dimension=dimension,
            min_x=min_x,
            min_z=min_z,
            max_x=max_x,
            max_z=max_z,
            anchor_y=anchor_y,
            reward=reward,
        )
        self.points[point_id] = point
        return point

    def rename(self, point: Point, name: str) -> None:
        point.name = name
        self._db.execute("UPDATE points SET name = ? WHERE id = ?", (name, point.id))
        self._db.commit()

    def delete(self, point: Point) -> None:
        self.points.pop(point.id, None)
        self._db.execute("DELETE FROM points WHERE id = ?", (point.id,))
        self._db.commit()
