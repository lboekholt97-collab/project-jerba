"""Deterministic scheduling and authoritative transitions on plain domain state."""

from dataclasses import dataclass

from pydantic import ValidationError

from jerba.domain import conversations, items, living, tiles
from jerba.domain.cognition import goal_allowed, remember, start_goal, update_goal
from jerba.domain.world import Activity, Event, MealInvitation, Work, World, can_enter
from jerba.engine.actions import TRANSFERS, Action
from jerba.engine.movement import advance as advance_walk
from jerba.engine.movement import advance_to_spot


@dataclass(frozen=True)
class Outcome:
    actor: str
    action_id: str
    accepted: bool
    message: str
    action: str
    tick: int


def prepare(world: World) -> tuple[str, list[Event]]:
    """Advance only when all actors are busy; finish ties in stable actor order."""
    events: list[Event] = []
    actors = sorted(world.inhabitants)
    while all(a.activity is not None for a in world.inhabitants.values()):
        due = min(a.activity.end_tick for a in world.inhabitants.values() if a.activity)
        elapsed = due - world.tick
        rules = world.rules
        for actor in world.inhabitants.values():
            if living.enabled(world):
                actor.leisure = max(0, actor.leisure - elapsed * rules.leisure_decay)
            actor.hunger = min(100, actor.hunger + elapsed * rules.hunger_per_tick)
            if actor.activity is None or actor.activity.kind != "sleep":
                moving = actor.activity is not None and actor.activity.kind == "move"
                extra = rules.move_energy_extra if moving and not tiles.enabled(world) else 0
                actor.energy = max(0, actor.energy - elapsed * (rules.energy_per_tick + extra))
        items.restock(world, world.tick, due)
        world.tick = due
        for actor_id in actors:
            actor = world.inhabitants[actor_id]
            activity = actor.activity
            if activity is None or activity.end_tick != due:
                continue
            if (activity.kind == "move" and tiles.enabled(world)) or activity.kind == "go":
                walk = advance_walk if activity.kind == "move" else advance_to_spot
                movement = walk(world, actor_id)
                events.append(movement)
                if movement.kind in {"movement_step", "movement_wait"}:
                    continue
                remember(world, movement)
                if movement.kind == "completed":
                    events.extend(update_goal(world, actor_id, movement))
                actor.activity = None
                continue
            if activity.kind == "step":
                assert activity.target is not None
                actor.position = tiles.floor_steps(world, actor_id)[activity.target]
                actor.energy = max(0, actor.energy - world.rules.move_energy_extra)
            elif activity.kind == "move":
                assert activity.target is not None
                actor.room = activity.target
            elif activity.kind in {"eat", "meal"}:
                relief = (
                    world.item_kinds[activity.target].meal_relief
                    if activity.target is not None
                    else world.rules.meal_relief
                )
                actor.hunger = max(0, actor.hunger - relief)
            elif activity.kind == "sleep":
                actor.energy = min(100, actor.energy + world.rules.sleep_recovery)
            if activity.kind in {"leisure", "create", "meal"}:
                actor.leisure = min(100, actor.leisure + world.rules.leisure_recovery)
            if activity.kind == "create" and activity.work is not None:
                living.finish_work(world, activity.work)
            completed = Event(
                due,
                actor_id,
                activity.action_id,
                "completed",
                activity.kind,
                actor.room,
                (actor_id,) if activity.kind in conversations.SOCIAL_ACTIONS else None,
            )
            events.append(completed)
            remember(world, completed)
            events.extend(update_goal(world, actor_id, completed))
            actor.activity = None
        # A tile attempt may leave every actor busy. Timed social state must still be
        # refreshed at each due tick, identically in consultation, commit and replay.
        events.extend(_refresh(world, actors))
    events.extend(_refresh(world, actors))
    for offset in range(len(actors)):
        index = (world.cursor + offset) % len(actors)
        if world.inhabitants[actors[index]].activity is None:
            return actors[index], events
    raise RuntimeError("No decision opportunity")


def _refresh(world: World, actors: list[str]) -> list[Event]:
    events = []
    events.extend(conversations.refresh(world))
    if living.enabled(world):
        events.extend(living.refresh(world))
    for actor_id in actors:
        events.extend(update_goal(world, actor_id))
    return events


def legal(world: World, actor_id: str, action: Action) -> bool:
    actor = world.inhabitants.get(actor_id)
    if actor is None or actor.activity is not None:
        return False
    if action.kind in living.NEW_ACTIONS:
        if not living.enabled(world):
            return False
        if action.kind == "give":
            return living.can_give(world, actor_id, action.target, action.item, action.quantity)
        if action.kind == "leisure":
            return (
                tiles.allows(world, actor_id, "leisure")
                and action.hobby == "read"
                and action.hobby in actor.hobbies
                and actor.leisure <= world.rules.leisure_start_max
            )
        if action.kind == "create":
            return (
                tiles.allows(world, actor_id, "create")
                and action.content is not None
                and action.hobby in living.creative_options(world, actor_id)
            )
        if action.kind == "meal_invite":
            return living.meal_can_invite(world, actor_id, action.target)
        if action.kind == "meal_accept":
            return living.meal_can_accept(world, actor_id, action.meal_id)
        m = world.meals.get(action.meal_id)
        return m is not None and m.target == actor_id and world.tick < m.deadline
    if action.kind in conversations.SOCIAL_ACTIONS:
        return conversations.allowed(
            world, actor_id, action.kind, action.target, action.conversation_id, action.text
        )
    if action.goal and not goal_allowed(world, actor_id, action.goal.kind, action.goal.target):
        return False
    if action.kind == "step":
        return action.target in tiles.floor_steps(world, actor_id)
    if action.kind == "go":
        return bool(tiles.spot_path(world, actor_id, action.target))
    if action.kind == "move":
        return (
            action.target in world.rooms[actor.room].neighbors
            and can_enter(world, actor_id, action.target)
            and (
                not tiles.enabled(world)
                or tiles.exit_path(world, actor_id, action.target) is not None
            )
        )
    if action.kind in TRANSFERS:
        assert action.target is not None and action.item is not None and action.quantity
        check = items.can_take if action.kind == "take" else items.can_put
        return (
            items.enabled(world)
            and check(world, actor_id, action.target, action.item, action.quantity)
            and tiles.at_container(world, actor_id, world.containers[action.target])
        )
    if action.kind == "eat":
        if not tiles.allows(world, actor_id, "eat"):
            return False
        if items.enabled(world):
            return items.can_eat(world, actor_id, action.item)
        return (
            action.item is None
            and world.rooms[actor.room].food > 0
            and actor.hunger >= world.rules.eat_min_hunger
        )
    if action.kind == "sleep":
        return actor.room == actor.home and tiles.allows(world, actor_id, "sleep")
    return True


def apply(world: World, actor_id: str, action_id: str, raw: str) -> tuple[Outcome, list[Event]]:
    """One bounded proposal; invalid input becomes a one-action wait fallback."""
    actor = world.inhabitants[actor_id]
    if actor.activity is not None:
        raise ValueError("Actor is not ready")
    accepted = False
    action = Action(kind="wait")
    if isinstance(raw, str) and len(raw) <= 4096:
        try:
            proposal = Action.model_validate_json(raw)
            accepted = legal(world, actor_id, proposal)
            if accepted:
                action = proposal
        except ValidationError:
            pass
    events = []
    if accepted and action.kind in conversations.SOCIAL_ACTIONS:
        events.extend(
            conversations.apply_social(
                world, actor_id, action_id, action.kind, action.target, action.text
            )
        )
    elif accepted and action.kind in {"move", "eat", "sleep"} | TRANSFERS | living.NEW_ACTIONS:
        conversation = conversations.current(world, actor_id)
        if conversation:
            events.append(conversations.close(world, conversation, actor_id, action_id, "ended"))
    if accepted and action.goal:
        events.extend(start_goal(world, actor_id, action_id, action.goal.kind, action.goal.target))
    if not accepted:
        # Never echo validation details, guessed identifiers, or provider text to an actor.
        rejected = Event(world.tick, actor_id, action_id, "rejected", "wait", actor.room)
        events.append(rejected)
        remember(world, rejected)
    target = action.target
    work = None
    if action.kind == "eat" and action.item is not None:
        items.remove(actor.inventory, action.item, 1)
        target = action.item  # completion looks up this kind's meal relief
    elif action.kind == "eat":
        world.rooms[actor.room].food -= 1
    elif action.kind in TRANSFERS:
        assert action.target is not None and action.item is not None and action.quantity
        container = world.containers[action.target].items
        source, destination = (
            (container, actor.inventory) if action.kind == "take" else (actor.inventory, container)
        )
        items.remove(source, action.item, action.quantity)
        items.add(destination, action.item, action.quantity)
    elif action.kind == "give":
        items.remove(actor.inventory, action.item, action.quantity)
        items.add(world.inhabitants[action.target].inventory, action.item, action.quantity)
    elif action.kind == "create":
        if action.hobby == "craft":
            for kind, amount in world.craft_materials.items():
                items.remove(actor.inventory, kind, amount)
        work = Work(
            f"work:{action_id}",
            actor_id,
            actor_id,
            actor.room,
            world.tick,
            action.content.model_dump(exclude_none=True),
        )
    elif action.kind == "meal_invite":
        m = MealInvitation(
            f"meal:{action_id}",
            action_id,
            actor_id,
            action.target,
            actor.room,
            world.tick + conversations.INVITATION_TICKS,
        )
        world.meals[m.id] = m
        events.append(living.meal_event(world, m, actor_id, action_id, "meal_invited"))
    elif action.kind == "meal_decline":
        m = world.meals[action.meal_id]
        events.append(living.meal_event(world, m, actor_id, action_id, "meal_declined"))
        living.finish_invitation(world, m)
    elif action.kind == "meal_accept":
        events.extend(living.start_meal(world, world.meals[action.meal_id], action_id))
    if action.kind in conversations.SOCIAL_ACTIONS | {"meal_invite", "meal_decline", "meal_accept"}:
        duration = 1
    elif action.kind in {"step", "go"}:
        duration = 1
    elif action.kind == "move":
        assert action.target is not None
        duration = (
            1
            if tiles.enabled(world)
            else world.rooms[actor.room].travel.get(action.target, world.rules.move_ticks)
        )
    else:
        duration = getattr(world.rules, f"{action.kind}_ticks")
    if action.kind != "meal_accept":
        actor.activity = Activity(action_id, action.kind, world.tick + duration, target, work)
    actor.decisions += 1
    world.decisions += 1
    world.cursor = (sorted(world.inhabitants).index(actor_id) + 1) % len(world.inhabitants)
    started = Event(
        world.tick,
        actor_id,
        action_id,
        "started",
        action.kind,
        actor.room,
        (actor_id,) if action.kind in conversations.SOCIAL_ACTIONS else None,
    )
    events.append(started)
    remember(world, started)
    return Outcome(
        actor_id,
        action_id,
        accepted,
        "Actie gestart." if accepted else "Actie niet beschikbaar; wachten.",
        action.kind,
        world.tick,
    ), events
