"""M2b time, leisure, gifts, shared meals and completed works. Pure world rules."""

from jerba.domain import conversations, items
from jerba.domain.cognition import remember
from jerba.domain.world import (
    M2B_VERSION,
    M2C_PASS_THROUGH_VERSION,
    M2C_VERSION,
    M3B_DIALOGUE_VERSION,
    M3B_VERSION,
    Activity,
    Event,
    MealInvitation,
    Work,
    World,
    can_enter,
)

NEW_ACTIONS = {"give", "leisure", "create", "meal_invite", "meal_accept", "meal_decline"}


def enabled(world: World) -> bool:
    return world.rules_version in {
        M2B_VERSION,
        M2C_VERSION,
        M2C_PASS_THROUGH_VERSION,
        M3B_VERSION,
        M3B_DIALOGUE_VERSION,
    }


def clock(world: World) -> tuple[int, int, str]:
    minutes = world.rules.start_hour * 60 + world.tick * 1440 // world.rules.day_ticks
    hour = minutes // 60 % 24
    period = (
        "night" if hour < 6 else "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"
    )
    return minutes // 1440 + 1, minutes % 1440, period


def here(world: World, actor: str, other: str) -> bool:
    a, b = world.inhabitants[actor], world.inhabitants.get(other)
    return (
        b is not None
        and actor != other
        and a.room == b.room
        and can_enter(world, other, a.room)
        and not (b.activity and b.activity.kind == "move")
    )


def can_give(world: World, actor: str, target: str, item: str, quantity: int) -> bool:
    return (
        here(world, actor, target)
        and 1 <= quantity <= items.TRANSFER_LIMIT
        and world.inhabitants[actor].inventory.get(item, 0) >= quantity
        and items.total(world.inhabitants[target].inventory) + quantity
        <= world.rules.inventory_limit
    )


def creative_options(world: World, actor: str) -> tuple[str, ...]:
    a = world.inhabitants[actor]
    if a.leisure > world.rules.leisure_start_max:
        return ()
    if (
        a.room != a.home
        or sum(w.maker == actor for w in world.works.values()) >= world.rules.works_per_actor
    ):
        return ()
    return tuple(
        h
        for h in a.hobbies
        if h in {"draw", "beat", "craft"}
        and (
            h != "craft"
            or (
                world.craft_materials
                and all(a.inventory.get(k, 0) >= n for k, n in world.craft_materials.items())
            )
        )
    )


def meal_for(world: World, actor: str) -> MealInvitation | None:
    return next((m for m in world.meals.values() if actor in (m.inviter, m.target)), None)


def meal_ready(world: World, actor: str) -> bool:
    a = world.inhabitants[actor]
    return (
        a.hunger >= world.rules.eat_min_hunger
        and bool(items.edible(world, a.inventory))
        and conversations.current(world, actor) is None
        and (a.activity is None or a.activity.kind in {"wait", "meal_invite"})
    )


def meal_can_invite(world: World, actor: str, target: str) -> bool:
    # Do not expose the target's hunger or private food through the invitation schema.
    return (
        here(world, actor, target)
        and meal_ready(world, actor)
        and meal_for(world, actor) is None
        and meal_for(world, target) is None
        and conversations.current(world, target) is None
        and world.tick >= world.inhabitants[actor].conversation_cooldown
        and world.tick >= world.inhabitants[target].conversation_cooldown
    )


def meal_can_accept(world: World, actor: str, meal_id: str) -> bool:
    m = world.meals.get(meal_id)
    return bool(
        m
        and m.target == actor
        and world.tick < m.deadline
        and world.inhabitants[actor].room == m.room
        and here(world, actor, m.inviter)
        and meal_ready(world, actor)
        and meal_ready(world, m.inviter)
    )


def meal_event(world: World, m: MealInvitation, actor: str, action_id: str, kind: str) -> Event:
    event = Event(world.tick, actor, action_id, kind, "meal", m.room, (m.inviter, m.target))
    remember(world, event)
    return event


def finish_invitation(world: World, m: MealInvitation) -> None:
    del world.meals[m.id]
    for pid in (m.inviter, m.target):
        world.inhabitants[pid].conversation_cooldown = world.tick + conversations.COOLDOWN_TICKS


def refresh(world: World) -> list[Event]:
    events = []
    for m in list(world.meals.values()):
        if (
            world.tick >= m.deadline
            or not here(world, m.inviter, m.target)
            or any(
                world.inhabitants[p].activity
                and world.inhabitants[p].activity.kind
                not in {"wait", "meal_invite", "meal_decline"}
                for p in (m.inviter, m.target)
            )
        ):
            events.append(meal_event(world, m, m.inviter, m.action_id, "meal_expired"))
            finish_invitation(world, m)
    return events


def start_meal(world: World, m: MealInvitation, action_id: str) -> list[Event]:
    """Reserve both portions atomically; both scheduled activities finish at the same tick."""
    events = [meal_event(world, m, m.target, action_id, "meal_accepted")]
    for pid in (m.inviter, m.target):
        actor = world.inhabitants[pid]
        if actor.activity:
            old = actor.activity
            event = Event(
                world.tick, pid, old.action_id, "interrupted", old.kind, actor.room, (pid,)
            )
            remember(world, event)
            events.append(event)
        food = items.edible(world, actor.inventory)[0]
        items.remove(actor.inventory, food, 1)
        actor.activity = Activity(action_id, "meal", world.tick + world.rules.meal_ticks, food)
    finish_invitation(world, m)
    return events


def finish_work(world: World, work: Work) -> None:
    # ID comes from the scheduled action, never from a model-supplied filename or identifier.
    if work.id in world.works:
        raise ValueError("Duplicate work")
    work.tick = world.tick
    world.works[work.id] = work


def archive_conversation(world: World, c: conversations.Conversation) -> None:
    if not enabled(world) or not c.claims:
        return
    for pid in c.participants:
        other = next(p for p in c.participants if p != pid)
        # Only claims delivered to this participant or spoken by them are retained.
        claims = [claim for claim in c.claims if claim.speaker == pid or pid in claim.recipients]
        history = world.inhabitants[pid].history
        history[other] = (history.get(other, []) + [claims[-4:]])[-2:]
