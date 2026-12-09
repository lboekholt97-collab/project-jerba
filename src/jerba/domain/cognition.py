"""Bounded, deterministic cognition rules; no I/O or model dependencies."""

from dataclasses import replace

from jerba.domain import items, routes
from jerba.domain.world import (
    M2B_VERSION,
    M2C_PASS_THROUGH_VERSION,
    M2C_VERSION,
    M3B_DIALOGUE_VERSION,
    M3B_VERSION,
    Event,
    Goal,
    Memory,
    World,
    can_enter,
)

MEMORY_LIMIT = 32
RETRIEVAL_LIMIT = 5
GOAL_TICKS = 32


def remember(world: World, event: Event) -> None:
    """Project at event time, never from a later location or the global admin log."""
    if world.cognition_version is None:
        return
    private = event.kind == "rejected" or event.kind.startswith("goal_")
    memory = Memory(
        f"{event.action_id}:{event.kind}"
        + (
            f":{event.actor}"
            if world.rules_version
            in {
                M2B_VERSION,
                M2C_VERSION,
                M2C_PASS_THROUGH_VERSION,
                M3B_VERSION,
                M3B_DIALOGUE_VERSION,
            }
            else ""
        ),
        event.tick,
        event.actor,
        event.kind,
        event.action,
        event.room,
        event.claim,
    )
    for actor in world.inhabitants.values():
        if event.recipients is not None and actor.id not in event.recipients:
            continue
        if actor.id != event.actor:
            if private or actor.room != event.room or not can_enter(world, actor.id, event.room):
                continue
            # Sleeping inhabitants do not witness other people's activity, and in M2a
            # neither does someone already on the way out (they have left the room).
            if actor.activity and actor.activity.kind == "sleep":
                continue
            if items.enabled(world) and actor.activity and actor.activity.kind == "move":
                continue
        if all(m.event_id != memory.event_id for m in actor.memories):
            actor.memories.append(memory)
            actor.memories[:] = actor.memories[-MEMORY_LIMIT:]


def retrieve(world: World, actor_id: str) -> tuple[Memory, ...]:
    actor = world.inhabitants[actor_id]
    target = actor.goal.target if actor.goal and actor.goal.status == "active" else actor.room
    ranked = sorted(
        enumerate(actor.memories),
        key=lambda item: (
            item[1].room == target,
            item[1].kind == "completed" and item[1].action != "wait",
            item[0],
        ),
        reverse=True,
    )
    return tuple(memory for _, memory in ranked[:RETRIEVAL_LIMIT])


def goal_allowed(world: World, actor_id: str, kind: str, target: str) -> bool:
    actor = world.inhabitants[actor_id]
    if world.cognition_version is None or not can_enter(world, actor_id, target):
        return False
    known = {actor.room, actor.home, *world.rooms[actor.room].neighbors}
    if items.enabled(world):
        known = {actor.room, *routes.first_steps(world, actor_id)}  # M2a: the whole known map
    if target not in known:
        return False
    if kind == "rest" and target != actor.home:
        return False
    if kind not in {"visit", "eat", "rest"}:
        return False
    current = actor.goal
    return (
        current is None
        or current.status != "active"
        or (current.kind == kind and current.target == target)
    )


def food_here(world: World, actor_id: str) -> bool:
    if items.enabled(world):
        return items.food_reachable(world, actor_id)
    return world.rooms[world.inhabitants[actor_id].room].food > 0


def start_goal(world: World, actor_id: str, action_id: str, kind: str, target: str) -> list[Event]:
    actor = world.inhabitants[actor_id]
    if actor.goal and actor.goal.status == "active":
        return []
    actor.goal = Goal(kind, target, action_id, world.tick, world.tick + GOAL_TICKS)
    event = Event(world.tick, actor_id, action_id, "goal_started", kind, target)
    remember(world, event)
    return [event]


def update_goal(world: World, actor_id: str, completed: Event | None = None) -> list[Event]:
    actor = world.inhabitants[actor_id]
    goal = actor.goal
    if goal is None or goal.status != "active":
        return []
    needed = {"visit": "move", "eat": "eat", "rest": "sleep"}[goal.kind]
    if (
        completed is not None
        and completed.kind == "completed"
        and completed.action == needed
        and completed.room == goal.target
        and world.tick <= goal.deadline_tick
    ):
        status = "completed"
    elif world.tick >= goal.deadline_tick:
        status = "expired"
    elif not can_enter(world, actor_id, goal.target):
        status = "blocked"
    elif (
        goal.kind == "eat"
        and actor.room == goal.target
        and not food_here(world, actor_id)
        and not (actor.activity and actor.activity.kind in {"eat", "take"})
    ):
        status = "blocked"
    else:
        return []
    actor.goal = replace(goal, status=status)
    event = Event(world.tick, actor_id, goal.action_id, f"goal_{status}", goal.kind, goal.target)
    remember(world, event)
    return [event]
