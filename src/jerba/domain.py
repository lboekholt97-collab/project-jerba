"""M1a world types; no persistence, UI or provider dependencies."""

from dataclasses import dataclass, field

RULES_VERSION = "m1a-1"


@dataclass
class Rules:
    wait_ticks: int = 1
    move_ticks: int = 2
    eat_ticks: int = 2
    sleep_ticks: int = 8
    hunger_per_tick: int = 1
    energy_per_tick: int = 1
    meal_relief: int = 35
    sleep_recovery: int = 55


@dataclass
class Room:
    id: str
    name: str
    public: bool
    allowed: list[str]
    neighbors: list[str]
    food: int


@dataclass
class Activity:
    action_id: str
    kind: str
    end_tick: int
    target: str | None = None


@dataclass
class Inhabitant:
    id: str
    name: str
    home: str
    room: str
    hunger: int
    energy: int
    private_note: str
    activity: Activity | None = None
    decisions: int = 0


@dataclass
class World:
    rooms: dict[str, Room]
    inhabitants: dict[str, Inhabitant]
    rules: Rules = field(default_factory=Rules)
    tick: int = 0
    decisions: int = 0
    cursor: int = 0
    rules_version: str = RULES_VERSION


@dataclass(frozen=True)
class Event:
    tick: int
    actor: str
    action_id: str
    kind: str
    action: str
    room: str


def can_enter(world: World, actor: str, room: str) -> bool:
    destination = world.rooms.get(room)
    return destination is not None and (destination.public or actor in destination.allowed)
