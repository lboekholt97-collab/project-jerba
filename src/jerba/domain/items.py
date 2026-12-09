"""M2a item rules: access, quantities and deterministic supply. Pure; no I/O.

Every item unit is always in exactly one place, an inventory or a container. Units only appear
through restock and only disappear through eating; take and put move them. Tests check this
conservation invariant, so new rules must keep it.
"""

from jerba.domain.world import (
    M2A_VERSION,
    M2B_VERSION,
    M2C_PASS_THROUGH_VERSION,
    M2C_VERSION,
    M3B_DIALOGUE_VERSION,
    M3B_VERSION,
    Container,
    World,
    identities,
)

TRANSFER_LIMIT = 3  # most units one take or put may move


def enabled(world: World) -> bool:
    return world.rules_version in {
        M2A_VERSION,
        M2B_VERSION,
        M2C_VERSION,
        M2C_PASS_THROUGH_VERSION,
        M3B_VERSION,
        M3B_DIALOGUE_VERSION,
    }


def can_access(world: World, actor: str, container: Container) -> bool:
    """Owner, a member of the owning household, or anyone for a public container."""
    return container.owner is None or container.owner in identities(world, actor)


def total(items: dict[str, int]) -> int:
    return sum(items.values())


def add(items: dict[str, int], kind: str, quantity: int) -> None:
    items[kind] = items.get(kind, 0) + quantity


def remove(items: dict[str, int], kind: str, quantity: int) -> None:
    """Callers check availability first; an empty entry is deleted so states compare equal."""
    left = items[kind] - quantity
    if left < 0:
        raise ValueError("Negative quantity")
    if left:
        items[kind] = left
    else:
        del items[kind]


def edible(world: World, items: dict[str, int]) -> list[str]:
    """Edible kinds present, best meal first, then by ID for determinism."""
    kinds = [k for k, n in items.items() if n > 0 and world.item_kinds[k].edible]
    return sorted(kinds, key=lambda k: (-world.item_kinds[k].meal_relief, k))


def visible_containers(world: World, actor: str) -> list[Container]:
    room = world.inhabitants[actor].room
    return sorted((c for c in world.containers.values() if c.room == room), key=lambda c: c.id)


def food_reachable(world: World, actor: str) -> bool:
    """Edible food in the inventory or in an accessible container in the current room."""
    if edible(world, world.inhabitants[actor].inventory):
        return True
    return any(
        can_access(world, actor, c) and edible(world, c.items)
        for c in visible_containers(world, actor)
    )


def can_take(world: World, actor: str, container_id: str, kind: str, quantity: int) -> bool:
    inhabitant = world.inhabitants[actor]
    container = world.containers.get(container_id)
    return (
        container is not None
        and container.room == inhabitant.room
        and can_access(world, actor, container)
        and 1 <= quantity <= TRANSFER_LIMIT
        and container.items.get(kind, 0) >= quantity
        and total(inhabitant.inventory) + quantity <= world.rules.inventory_limit
    )


def can_put(world: World, actor: str, container_id: str, kind: str, quantity: int) -> bool:
    inhabitant = world.inhabitants[actor]
    container = world.containers.get(container_id)
    return (
        container is not None
        and container.room == inhabitant.room
        and can_access(world, actor, container)
        and 1 <= quantity <= TRANSFER_LIMIT
        and inhabitant.inventory.get(kind, 0) >= quantity
        and total(container.items) + quantity <= container.capacity
    )


def can_eat(world: World, actor: str, kind: str | None) -> bool:
    inhabitant = world.inhabitants[actor]
    return (
        kind is not None
        and kind in world.item_kinds
        and world.item_kinds[kind].edible
        and inhabitant.inventory.get(kind, 0) > 0
        and inhabitant.hunger >= world.rules.eat_min_hunger
    )


def restock(world: World, before: int, after: int) -> None:
    """Apply every restock boundary crossed when time moves from `before` to `after`.

    Boundaries are multiples of `every_ticks`, so the result depends only on the ticks, never on
    how often the scheduler happened to stop in between. Capacity is never exceeded.
    """
    for container in sorted(world.containers.values(), key=lambda c: c.id):
        rule = container.restock
        if rule is None:
            continue
        for _ in range(after // rule.every_ticks - before // rule.every_ticks):
            for kind in sorted(rule.limits):
                room = container.capacity - total(container.items)
                wanted = rule.limits[kind] - container.items.get(kind, 0)
                quantity = min(rule.amount, wanted, room)
                if quantity > 0:
                    add(container.items, kind, quantity)
