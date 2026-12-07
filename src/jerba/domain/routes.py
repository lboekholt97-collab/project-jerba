"""M2a routes: inhabitants know the way through rooms they may enter. Pure; no I/O.

A route never passes through a room the actor cannot enter, so knowing it reveals nothing the
actor could not walk into. Ties are broken by room ID, so routes are deterministic.
"""

import heapq

from jerba.domain.world import World, can_enter


def first_steps(world: World, actor: str) -> dict[str, str]:
    """Every reachable room except the current one -> neighbor to move to first."""
    start = world.inhabitants[actor].room
    best: dict[str, tuple[int, str]] = {}
    queue: list[tuple[int, str, str]] = []
    for neighbor in sorted(world.rooms[start].neighbors):
        if can_enter(world, actor, neighbor):
            ticks = world.rooms[start].travel.get(neighbor, world.rules.move_ticks)
            heapq.heappush(queue, (ticks, neighbor, neighbor))
    while queue:
        distance, room, first = heapq.heappop(queue)
        if room == start or room in best:
            continue
        best[room] = (distance, first)
        for neighbor in sorted(world.rooms[room].neighbors):
            if neighbor not in best and can_enter(world, actor, neighbor):
                ticks = world.rooms[room].travel.get(neighbor, world.rules.move_ticks)
                heapq.heappush(queue, (distance + ticks, neighbor, first))
    return {room: first for room, (_, first) in sorted(best.items())}
