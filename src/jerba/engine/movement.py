"""One authoritative tile attempt; called only at a scheduled movement tick."""

from jerba.domain import tiles
from jerba.domain.world import Event, World, can_enter


def advance_to_spot(world: World, actor_id: str) -> Event:
    """One tile towards a spot in the same room. The static route is recomputed each tick."""
    actor = world.inhabitants[actor_id]
    activity = actor.activity
    assert activity is not None and activity.kind == "go" and activity.target is not None
    route = tiles.spot_path(world, actor_id, activity.target)
    kind = "movement_failed"
    if route:
        actor.position = route[0]
        actor.energy = max(0, actor.energy - world.rules.move_energy_extra)
        kind = "completed" if len(route) == 1 else "movement_step"
    if kind == "movement_step":
        activity.end_tick = world.tick + 1
    return Event(
        world.tick,
        actor_id,
        activity.action_id,
        kind,
        "go",
        actor.room,
        None if kind == "completed" else (actor_id,),
    )


def advance(world: World, actor_id: str) -> Event:
    actor = world.inhabitants[actor_id]
    activity = actor.activity
    assert activity is not None and activity.kind == "move" and activity.target is not None
    route = tiles.exit_path(world, actor_id, activity.target)
    kind = "movement_failed"
    destination = actor.room
    position = None
    crossing = route == []
    if route:
        position = route[0]
    elif crossing and can_enter(world, actor_id, activity.target):
        grid = world.rooms[activity.target].grid
        if grid is not None:
            position = grid.doorways.get(actor.room)
            if position is not None and not grid.walkable(position):
                position = None
        destination = activity.target
    if position is not None:
        if tiles.blocking(world) and tiles.occupied(world, destination, position, actor_id):
            activity.blocked_attempts += 1
            if activity.blocked_attempts < tiles.BLOCK_LIMIT:
                kind = "movement_wait"
        else:
            actor.room = destination
            actor.position = position
            activity.blocked_attempts = 0
            actor.energy = max(0, actor.energy - world.rules.move_energy_extra)
            kind = "completed" if crossing else "movement_step"
    if kind in {"movement_step", "movement_wait"}:
        activity.end_tick = world.tick + 1
    # Intermediate steps are administrator events, not new decisions or repeated memories.
    # Failure never names the destination, blocker, permission or private layout.
    return Event(
        world.tick,
        actor_id,
        activity.action_id,
        kind,
        "move",
        actor.room,
        None if kind == "completed" else (actor_id,),
    )
