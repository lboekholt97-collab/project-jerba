"""Static grid routing. Occupancy is resolved at execution, never baked into the route."""

from collections import deque

from jerba.domain.world import M2C_PASS_THROUGH_VERSION, M2C_VERSION, Grid, Position, World

BLOCK_LIMIT = 3


def enabled(world: World) -> bool:
    return world.rules_version in {M2C_VERSION, M2C_PASS_THROUGH_VERSION}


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
