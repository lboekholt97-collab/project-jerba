"""World types; no persistence, UI or provider dependencies.

Later fields default to values that let historical checkpoints load and replay unchanged.
Rules versions, rather than the presence of optional data, enable each milestone's semantics.
"""

from dataclasses import dataclass, field

RULES_VERSION = "m1a-1"
COGNITION_VERSION = "m1b1-1"
CONVERSATION_VERSION = "m1b2-1"
M2A_VERSION = "m2a-1"
M2B_VERSION = "m2b-1"
M2C_VERSION = "m2c-1"
M2C_PASS_THROUGH_VERSION = "m2c-2"
M3B_VERSION = "m3b-1"  # pass-through tiles plus spots (ADR 0012)
M3B_DIALOGUE_VERSION = "m3b-2"  # m3b-1 plus shorter, non-repeating conversations


@dataclass(frozen=True)
class Position:
    x: int
    y: int


@dataclass(frozen=True)
class Spot:
    """A tile where one or more functions happen, such as a bed or a table."""

    name: str
    position: Position
    uses: tuple[str, ...] = ()


@dataclass
class Grid:
    width: int
    height: int
    blocked: list[Position] = field(default_factory=list)
    doorways: dict[str, Position] = field(default_factory=dict)
    spots: dict[str, Spot] = field(default_factory=dict)

    def walkable(self, position: Position) -> bool:
        return (
            0 <= position.x < self.width
            and 0 <= position.y < self.height
            and position not in self.blocked
        )


@dataclass(frozen=True)
class Claim:
    id: str
    conversation_id: str
    turn: int
    speaker: str
    recipients: tuple[str, ...]
    tick: int
    text: str


@dataclass
class Conversation:
    id: str
    action_id: str
    participants: tuple[str, str]
    room: str
    deadline: int
    status: str = "pending"
    next_speaker: str | None = None
    turns: int = 0
    claims: list[Claim] = field(default_factory=list)


@dataclass(frozen=True)
class Memory:
    event_id: str
    tick: int
    actor: str
    kind: str
    action: str
    room: str
    claim: Claim | None = None


@dataclass(frozen=True)
class Goal:
    kind: str
    target: str
    action_id: str
    created_tick: int
    deadline_tick: int
    status: str = "active"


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
    # M2a rules (ADR 0007). Defaults are neutral for M1 worlds.
    eat_min_hunger: int = 0
    move_energy_extra: int = 0
    inventory_limit: int = 5
    take_ticks: int = 1
    put_ticks: int = 1
    give_ticks: int = 1
    leisure_ticks: int = 6
    create_ticks: int = 8
    meal_ticks: int = 3
    leisure_decay: int = 1
    leisure_recovery: int = 40
    leisure_start_max: int = 70
    day_ticks: int = 240
    start_hour: int = 8
    works_per_actor: int = 12
    floor_steps: bool = False


@dataclass
class Room:
    id: str
    name: str
    public: bool
    allowed: list[str]
    neighbors: list[str]
    food: int
    travel: dict[str, int] = field(default_factory=dict)  # neighbor -> ticks; else move_ticks
    grid: Grid | None = None
    # Top-left corner on a shared presentation map. Viewers only; never used by the rules.
    map: Position | None = None
    # Hidden even from the administrator viewer (ADR 0013); access rules are unchanged.
    secret: bool = False


@dataclass
class Activity:
    action_id: str
    kind: str
    end_tick: int
    target: str | None = None
    work: "Work | None" = None
    blocked_attempts: int = 0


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
    memories: list[Memory] = field(default_factory=list)
    goal: Goal | None = None
    conversation_cooldown: int = 0
    inventory: dict[str, int] = field(default_factory=dict)  # item kind -> quantity > 0
    leisure: int = 70
    hobbies: list[str] = field(default_factory=list)
    history: dict[str, list[list[Claim]]] = field(default_factory=dict)
    position: Position | None = None


@dataclass
class Work:
    id: str
    maker: str
    owner: str
    room: str
    tick: int
    content: dict


@dataclass
class MealInvitation:
    id: str
    action_id: str
    inviter: str
    target: str
    room: str
    deadline: int


@dataclass(frozen=True)
class ItemKind:
    id: str
    name: str
    edible: bool = False
    meal_relief: int = 0


@dataclass(frozen=True)
class Restock:
    """Every `every_ticks` ticks each listed kind gains `amount`, capped at its limit."""

    every_ticks: int
    amount: int
    limits: dict[str, int]


@dataclass
class Container:
    id: str
    name: str
    room: str
    owner: str | None  # None is public; otherwise an inhabitant or household ID
    capacity: int
    items: dict[str, int] = field(default_factory=dict)  # item kind -> quantity > 0
    restock: Restock | None = None
    spot: str | None = None  # M3b: used while standing on this spot in its room


@dataclass(frozen=True)
class Household:
    id: str
    name: str
    members: tuple[str, ...]


@dataclass
class World:
    rooms: dict[str, Room]
    inhabitants: dict[str, Inhabitant]
    rules: Rules = field(default_factory=Rules)
    tick: int = 0
    decisions: int = 0
    cursor: int = 0
    rules_version: str = RULES_VERSION
    cognition_version: str | None = None
    conversations: dict[str, Conversation] = field(default_factory=dict)
    item_kinds: dict[str, ItemKind] = field(default_factory=dict)
    containers: dict[str, Container] = field(default_factory=dict)
    households: dict[str, Household] = field(default_factory=dict)
    language: str = "en"
    works: dict[str, Work] = field(default_factory=dict)
    meals: dict[str, MealInvitation] = field(default_factory=dict)
    craft_materials: dict[str, int] = field(default_factory=dict)
    pair_cooldowns: dict[str, int] = field(default_factory=dict)  # "a|b" -> first free tick


@dataclass(frozen=True)
class Event:
    tick: int
    actor: str
    action_id: str
    kind: str
    action: str
    room: str
    recipients: tuple[str, ...] | None = None
    claim: Claim | None = None


def identities(world: World, actor: str) -> set[str]:
    """The actor plus every household it belongs to: the IDs a permission may name."""
    return {actor} | {h.id for h in world.households.values() if actor in h.members}


def can_enter(world: World, actor: str, room: str) -> bool:
    destination = world.rooms.get(room)
    return destination is not None and (
        destination.public or bool(identities(world, actor) & set(destination.allowed))
    )
