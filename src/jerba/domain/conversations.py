"""Bounded conversation protocol; only the engine assigns delivery and provenance."""

import unicodedata

from jerba.domain import items
from jerba.domain.cognition import remember
from jerba.domain.world import (
    CONVERSATION_VERSION,
    M3B_DIALOGUE_VERSION,
    Claim,
    Conversation,
    Event,
    World,
    can_enter,
)

SOCIAL_ACTIONS = frozenset({"invite", "accept", "decline", "end", "say"})
TURN_LIMIT = 6
TEXT_LIMIT = 240
CONTEXT_LIMIT = 4
INVITATION_TICKS = 4
CONVERSATION_TICKS = 16
COOLDOWN_TICKS = 8
# M2a: someone briefly busy can still be invited and keeps a pending invitation open.
BRIEF_ACTIONS = frozenset({"eat", "take", "put"})
# m3b-2 (ADR 0012): shorter talks, a rest per pair and no literal repeats in one talk.
# Fictional development values: 40 ticks are four simulated hours at 240 ticks per day.
DIALOGUE_TURN_LIMIT = 4
PAIR_COOLDOWN_TICKS = 40


def dialogue_rules(world: World) -> bool:
    return world.rules_version == M3B_DIALOGUE_VERSION


def turn_limit(world: World) -> int:
    return DIALOGUE_TURN_LIMIT if dialogue_rules(world) else TURN_LIMIT


def pair_key(a: str, b: str) -> str:
    return "|".join(sorted((a, b)))


def normalized(text: str) -> str:
    """Case, spacing and punctuation do not make a sentence new."""
    return "".join(ch for ch in text.casefold() if ch.isalnum())


def repeated(c: Conversation, text: str) -> bool:
    return any(normalized(claim.text) == normalized(text) for claim in c.claims)


def current(world: World, actor: str) -> Conversation | None:
    return next((c for c in world.conversations.values() if actor in c.participants), None)


def available(world: World, actor: str, room: str) -> bool:
    inhabitant = world.inhabitants[actor]
    free = SOCIAL_ACTIONS | {"wait"} | (BRIEF_ACTIONS if items.enabled(world) else frozenset())
    return (
        inhabitant.room == room
        and can_enter(world, actor, room)
        and (inhabitant.activity is None or inhabitant.activity.kind in free)
    )


def invite_allowed(world: World, actor: str, target: str) -> bool:
    if world.cognition_version != CONVERSATION_VERSION or target not in world.inhabitants:
        return False
    room = world.inhabitants[actor].room
    if any(p in (m.inviter, m.target) for m in world.meals.values() for p in (actor, target)):
        return False
    if dialogue_rules(world) and world.tick < world.pair_cooldowns.get(pair_key(actor, target), 0):
        return False
    return actor != target and all(
        available(world, a, room)
        and current(world, a) is None
        and world.tick >= world.inhabitants[a].conversation_cooldown
        for a in (actor, target)
    )


def allowed(
    world: World,
    actor: str,
    kind: str,
    target: str | None,
    conversation_id: str | None,
    text: str | None,
) -> bool:
    if world.cognition_version != CONVERSATION_VERSION:
        return False
    if kind == "invite":
        return target is not None and invite_allowed(world, actor, target)
    c = current(world, actor)
    if c is None or c.id != conversation_id or world.tick >= c.deadline:
        return False
    if not all(available(world, a, c.room) for a in c.participants):
        return False
    if kind == "end":
        return True
    if kind in {"accept", "decline"}:
        return c.status == "pending" and actor == c.participants[1]
    return (
        kind == "say"
        and c.status == "active"
        and c.next_speaker == actor
        and c.turns < turn_limit(world)
        and text is not None
        and 0 < len(text) <= TEXT_LIMIT
        and bool(text.strip())
        and not any(unicodedata.category(ch).startswith("C") for ch in text)
        and not (dialogue_rules(world) and repeated(c, text))
    )


def event(
    world: World,
    c: Conversation,
    actor: str,
    action_id: str,
    kind: str,
    claim: Claim | None = None,
) -> Event:
    result = Event(
        world.tick, actor, action_id, kind, "conversation", c.room, c.participants, claim
    )
    remember(world, result)
    return result


def close(world: World, c: Conversation, actor: str, action_id: str, reason: str) -> Event:
    from jerba.domain.living import archive_conversation

    archive_conversation(world, c)
    result = event(world, c, actor, action_id, f"conversation_{reason}")
    for participant in c.participants:
        world.inhabitants[participant].conversation_cooldown = world.tick + COOLDOWN_TICKS
    if dialogue_rules(world):
        world.pair_cooldowns[pair_key(*c.participants)] = world.tick + PAIR_COOLDOWN_TICKS
    del world.conversations[c.id]
    return result


def refresh(world: World) -> list[Event]:
    events = []
    for c in list(world.conversations.values()):
        reason = None
        if world.tick >= c.deadline:
            reason = "expired"
        elif not all(available(world, a, c.room) for a in c.participants):
            reason = "unavailable"
        if reason:
            events.append(close(world, c, c.participants[0], c.action_id, reason))
    return events


def apply_social(
    world: World,
    actor: str,
    action_id: str,
    kind: str,
    target: str | None,
    text: str | None,
) -> list[Event]:
    if kind == "invite":
        assert target is not None
        c = Conversation(
            f"conversation:{action_id}",
            action_id,
            (actor, target),
            world.inhabitants[actor].room,
            world.tick + INVITATION_TICKS,
        )
        world.conversations[c.id] = c
        return [event(world, c, actor, action_id, "conversation_invited")]
    c = current(world, actor)
    assert c is not None
    if kind in {"decline", "end"}:
        return [close(world, c, actor, action_id, "declined" if kind == "decline" else "ended")]
    if kind == "accept":
        c.status = "active"
        c.deadline = world.tick + CONVERSATION_TICKS
        c.next_speaker = c.participants[0]
        return [event(world, c, actor, action_id, "conversation_accepted")]
    assert kind == "say" and text is not None
    recipient = next(a for a in c.participants if a != actor)
    c.turns += 1
    claim = Claim(f"claim:{action_id}", c.id, c.turns, actor, (recipient,), world.tick, text)
    c.claims = (c.claims + [claim])[-CONTEXT_LIMIT:]
    c.next_speaker = recipient
    events = [event(world, c, actor, action_id, "claim", claim)]
    if c.turns == turn_limit(world):
        events.append(close(world, c, actor, action_id, "limit"))
    return events
