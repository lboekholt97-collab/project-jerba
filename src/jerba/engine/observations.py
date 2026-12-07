"""Explicit projections: provider inputs never contain a global snapshot."""

from dataclasses import dataclass

from jerba.domain.cognition import retrieve
from jerba.domain.conversations import current, invite_allowed
from jerba.domain.world import CONVERSATION_VERSION, Claim, Goal, Memory, World, can_enter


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
        tuple(sorted(a.name for a in world.inhabitants.values() if a.room == actor.room)),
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
    )
