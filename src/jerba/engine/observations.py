"""Explicit projections: provider inputs never contain a global snapshot."""

from dataclasses import dataclass

from jerba.domain import items, routes
from jerba.domain.cognition import retrieve
from jerba.domain.conversations import current, invite_allowed
from jerba.domain.world import (
    CONVERSATION_VERSION,
    Claim,
    Goal,
    Inhabitant,
    Memory,
    World,
    can_enter,
)


@dataclass(frozen=True)
class ConversationView:
    id: str
    participants: tuple[str, str]
    status: str
    deadline: int
    next_speaker: str | None
    turns: int
    claims: tuple[Claim, ...]


@dataclass(frozen=True)
class ItemView:
    item: str
    quantity: int
    edible: bool


@dataclass(frozen=True)
class ContainerView:
    """A container in the actor's room. Contents and free space only with access (M2a)."""

    id: str
    name: str
    public: bool
    accessible: bool
    items: tuple[ItemView, ...]
    space: int


@dataclass(frozen=True)
class Observation:
    actor: str
    name: str
    tick: int
    decision: int
    room: str
    home: str
    hunger: int
    energy: int
    food: int
    private_note: str
    destinations: tuple[str, ...]
    present: tuple[str, ...]
    cognition: bool = False
    goal: Goal | None = None
    memories: tuple[Memory, ...] = ()
    conversations_enabled: bool = False
    conversation: ConversationView | None = None
    invitees: tuple[str, ...] = ()
    conversation_cooldown: int = 0
    items_enabled: bool = False
    eat_min_hunger: int = 0
    inventory: tuple[ItemView, ...] = ()
    inventory_space: int = 0
    containers: tuple[ContainerView, ...] = ()
    routes: tuple[tuple[str, str], ...] = ()  # M2a: (known room, neighbor to move to first)
    people: tuple[tuple[str, str], ...] = ()  # M2a: (ID, name) of others here, one form for all


def present(world: World, viewer: Inhabitant, other: Inhabitant) -> bool:
    """Same room; in M2a someone who has set off is on the way and no longer here."""
    leaving = other.activity is not None and other.activity.kind == "move"
    return other.room == viewer.room and (other is viewer or not (leaving and items.enabled(world)))


def item_views(world: World, held: dict[str, int]) -> tuple[ItemView, ...]:
    return tuple(ItemView(k, n, world.item_kinds[k].edible) for k, n in sorted(held.items()))


def container_views(world: World, actor_id: str) -> tuple[ContainerView, ...]:
    views = []
    for c in items.visible_containers(world, actor_id):
        access = items.can_access(world, actor_id, c)
        views.append(
            ContainerView(
                c.id,
                c.name,
                c.owner is None,
                access,
                item_views(world, c.items) if access else (),
                c.capacity - items.total(c.items) if access else 0,
            )
        )
    return tuple(views)


def observe(world: World, actor_id: str) -> Observation:
    actor = world.inhabitants[actor_id]
    room = world.rooms[actor.room]
    c = current(world, actor_id)
    return Observation(
        actor.id,
        actor.name,
        world.tick,
        actor.decisions,
        actor.room,
        actor.home,
        actor.hunger,
        actor.energy,
        room.food,
        actor.private_note,
        tuple(sorted(r for r in room.neighbors if can_enter(world, actor_id, r))),
        tuple(sorted(a.name for a in world.inhabitants.values() if present(world, actor, a))),
        world.cognition_version is not None,
        actor.goal,
        retrieve(world, actor_id) if world.cognition_version else (),
        world.cognition_version == CONVERSATION_VERSION,
        ConversationView(
            c.id, c.participants, c.status, c.deadline, c.next_speaker, c.turns, tuple(c.claims)
        )
        if c
        else None,
        tuple(sorted(a for a in world.inhabitants if invite_allowed(world, actor_id, a))),
        actor.conversation_cooldown,
        items.enabled(world),
        world.rules.eat_min_hunger,
        item_views(world, actor.inventory),
        world.rules.inventory_limit - items.total(actor.inventory) if items.enabled(world) else 0,
        container_views(world, actor_id),
        tuple(routes.first_steps(world, actor_id).items()) if items.enabled(world) else (),
        tuple(
            (a.id, a.name)
            for a in sorted(world.inhabitants.values(), key=lambda a: a.id)
            if a is not actor and present(world, actor, a)
        )
        if items.enabled(world)
        else (),
    )
