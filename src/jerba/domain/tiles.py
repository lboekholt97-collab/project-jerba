"""Static grid routing. Occupancy is resolved at execution, never baked into the route."""

from collections import deque

from jerba.domain.world import (
    M2C_PASS_THROUGH_VERSION,
    M2C_VERSION,
    M3B_DIALOGUE_VERSION,
    M3B_VERSION,
    Container,
    Grid,
    Position,
    World,
)

BLOCK_LIMIT = 3


def floor_steps(world: World, actor_id: str) -> dict[str, Position]:
    """Adjacent destinations inside this room, including ordinary floor tiles."""
    actor = world.inhabitants[actor_id]
    grid, start = world.rooms[actor.room].grid, actor.position
    if not world.rules.floor_steps or grid is None or start is None:
        return {}
    steps = {}
    for direction, dx, dy in (("north", 0, -1), ("east", 1, 0), ("south", 0, 1), ("west", -1, 0)):
        target = Position(start.x + dx, start.y + dy)
        if grid.walkable(target):
            steps[direction] = target
    return steps


def enabled(world: World) -> bool:
    return world.rules_version in {
        M2C_VERSION,
        M2C_PASS_THROUGH_VERSION,
        M3B_VERSION,
        M3B_DIALOGUE_VERSION,
    }


def spots_enabled(world: World) -> bool:
    return world.rules_version in {M3B_VERSION, M3B_DIALOGUE_VERSION}


def spot_here(world: World, actor_id: str) -> str | None:
    """The spot under the actor, if any; spot IDs are visited in sorted order."""
    actor = world.inhabitants[actor_id]
    grid = world.rooms[actor.room].grid
    if not spots_enabled(world) or grid is None:
        return None
    return next(
        (key for key in sorted(grid.spots) if grid.spots[key].position == actor.position), None
    )


def allows(world: World, actor_id: str, use: str) -> bool:
    """A function is tied to a spot only in a room that has a spot offering it."""
    actor = world.inhabitants[actor_id]
    grid = world.rooms[actor.room].grid
    if not spots_enabled(world) or grid is None:
        return True
    places = [s.position for s in grid.spots.values() if use in s.uses]
    return not places or actor.position in places


def at_container(world: World, actor_id: str, container: Container) -> bool:
    actor = world.inhabitants[actor_id]
    grid = world.rooms[container.room].grid
    if not spots_enabled(world) or container.spot is None or grid is None:
        return True
    return actor.room == container.room and actor.position == grid.spots[container.spot].position


def spot_path(world: World, actor_id: str, spot: str) -> list[Position] | None:
    """Route to a spot in the actor's room; empty when already there."""
    actor = world.inhabitants[actor_id]
    grid = world.rooms[actor.room].grid
    if not spots_enabled(world) or grid is None or actor.position is None:
        return None
    if spot not in grid.spots:
        return None
    return path(grid, actor.position, grid.spots[spot].position)


def blocking(world: World) -> bool:
    """Retain actor collisions only for replaying the original M2c rules."""
    return world.rules_version == M2C_VERSION


def path(grid: Grid, start: Position, target: Position) -> list[Position] | None:
    """Shortest static path, excluding start; ties visit north, east, south, west."""
    if not grid.walkable(start) or not grid.walkable(target):
        return None
    previous: dict[Position, Position | None] = {start: None}
    queue = deque([start])
    while queue:
        current = queue.popleft()
        if current == target:
            result = []
            while current != start:
                result.append(current)
                current = previous[current]
            return result[::-1]
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            neighbor = Position(current.x + dx, current.y + dy)
            if neighbor not in previous and grid.walkable(neighbor):
                previous[neighbor] = current
                queue.append(neighbor)
    return None


def exit_path(world: World, actor_id: str, target: str) -> list[Position] | None:
    actor = world.inhabitants[actor_id]
    grid = world.rooms[actor.room].grid
    if grid is None or actor.position is None or target not in grid.doorways:
        return None
    return path(grid, actor.position, grid.doorways[target])


def occupied(world: World, room: str, position: Position, actor_id: str) -> bool:
    return any(
        a.id != actor_id and a.room == room and a.position == position
        for a in world.inhabitants.values()
    )
