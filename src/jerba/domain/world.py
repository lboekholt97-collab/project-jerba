"""M1a world types; no persistence, UI or provider dependencies."""

from dataclasses import dataclass, field

RULES_VERSION = "m1a-1"
COGNITION_VERSION = "m1b1-1"
CONVERSATION_VERSION = "m1b2-1"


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
    memories: list[Memory] = field(default_factory=list)
    goal: Goal | None = None
    conversation_cooldown: int = 0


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


def can_enter(world: World, actor: str, room: str) -> bool:
    destination = world.rooms.get(room)
    return destination is not None and (destination.public or actor in destination.allowed)
