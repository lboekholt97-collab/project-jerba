"""Deterministic scheduling and authoritative transitions on plain domain state."""

from dataclasses import dataclass
from typing import Literal

from pydantic import ValidationError, model_validator

from jerba.domain import conversations
from jerba.domain.cognition import goal_allowed, remember, start_goal, update_goal
from jerba.domain.world import Activity, Event, World, can_enter
from jerba.engine.configuration import Boundary, Identifier


class GoalProposal(Boundary):
    kind: Literal["visit", "eat", "rest"]
    target: Identifier


class Action(Boundary):
    kind: Literal["wait", "move", "eat", "sleep", "invite", "accept", "decline", "end", "say"]
    target: Identifier | None = None
    goal: GoalProposal | None = None
    conversation_id: str | None = None
    text: str | None = None

    @model_validator(mode="after")
    def target_shape(self) -> "Action":
        if (self.kind in {"move", "invite"}) != (self.target is not None):
            raise ValueError("Action target mismatch")
        if (self.kind in {"accept", "decline", "end", "say"}) != (self.conversation_id is not None):
            raise ValueError("Conversation ID mismatch")
        if (self.kind == "say") != (self.text is not None):
            raise ValueError("Text mismatch")
        if self.kind in conversations.SOCIAL_ACTIONS and self.goal is not None:
            raise ValueError("Social actions cannot propose goals")
        return self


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
    if all(a.activity is not None for a in world.inhabitants.values()):
        due = min(a.activity.end_tick for a in world.inhabitants.values() if a.activity)
        elapsed = due - world.tick
        for actor in world.inhabitants.values():
            actor.hunger = min(100, actor.hunger + elapsed * world.rules.hunger_per_tick)
            if actor.activity is None or actor.activity.kind != "sleep":
                actor.energy = max(0, actor.energy - elapsed * world.rules.energy_per_tick)
        world.tick = due
        for actor_id in actors:
            actor = world.inhabitants[actor_id]
            activity = actor.activity
            if activity is None or activity.end_tick != due:
                continue
            if activity.kind == "move":
                assert activity.target is not None
                actor.room = activity.target
            elif activity.kind == "eat":
                actor.hunger = max(0, actor.hunger - world.rules.meal_relief)
            elif activity.kind == "sleep":
                actor.energy = min(100, actor.energy + world.rules.sleep_recovery)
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
    events.extend(conversations.refresh(world))
    for actor_id in actors:
        events.extend(update_goal(world, actor_id))
    for offset in range(len(actors)):
        index = (world.cursor + offset) % len(actors)
        if world.inhabitants[actors[index]].activity is None:
            return actors[index], events
    raise RuntimeError("No decision opportunity")


def legal(world: World, actor_id: str, action: Action) -> bool:
    actor = world.inhabitants.get(actor_id)
    if actor is None or actor.activity is not None:
        return False
    if action.kind in conversations.SOCIAL_ACTIONS:
        return conversations.allowed(
            world, actor_id, action.kind, action.target, action.conversation_id, action.text
        )
    if action.goal and not goal_allowed(world, actor_id, action.goal.kind, action.goal.target):
        return False
    if action.kind == "move":
        return action.target in world.rooms[actor.room].neighbors and can_enter(
            world, actor_id, action.target
        )
    if action.kind == "eat":
        return world.rooms[actor.room].food > 0
    if action.kind == "sleep":
        return actor.room == actor.home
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
    elif accepted and action.kind in {"move", "eat", "sleep"}:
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
    if action.kind == "eat":
        world.rooms[actor.room].food -= 1
    duration = (
        1
        if action.kind in conversations.SOCIAL_ACTIONS
        else getattr(world.rules, f"{action.kind}_ticks")
    )
    actor.activity = Activity(action_id, action.kind, world.tick + duration, action.target)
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
