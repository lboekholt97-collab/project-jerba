"""Explicit projections: provider inputs never contain a global snapshot."""

from dataclasses import dataclass

from jerba.cognition import retrieve
from jerba.domain import Goal, Memory, World, can_enter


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


def observe(world: World, actor_id: str) -> Observation:
    actor = world.inhabitants[actor_id]
    room = world.rooms[actor.room]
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
    )
