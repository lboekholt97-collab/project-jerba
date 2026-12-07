"""Pure deterministic mock: no GPU, SDK, network, host tools, or mutable context."""

from typing import Protocol

from jerba.engine.observations import Observation
from jerba.engine.simulation import Action, GoalProposal


class Provider(Protocol):
    def decide(self, observation: Observation) -> str: ...


class MockProvider:
    def decide(self, observation: Observation) -> str:
        o = observation
        if o.conversations_enabled:
            social = self._social(o)
            if social is not None:
                return social.model_dump_json()
        if o.cognition:
            return self._cognitive(o).model_dump_json()
        if o.energy <= 30 and o.room == o.home:
            action = Action(kind="sleep")
        elif o.energy <= 30 and o.home in o.destinations:
            action = Action(kind="move", target=o.home)
        elif o.hunger >= 35 and o.food:
            action = Action(kind="eat")
        elif o.destinations and o.decision % 3 == 0:
            action = Action(kind="move", target=o.destinations[o.decision % len(o.destinations)])
        else:
            action = Action(kind="wait")
        return action.model_dump_json()

    @staticmethod
    def _social(o: Observation) -> Action | None:
        c = o.conversation
        urgent = o.energy <= 30 or o.hunger >= 70
        if c:
            if urgent:
                kind = (
                    "decline" if c.status == "pending" and o.actor == c.participants[1] else "end"
                )
                return Action(kind=kind, conversation_id=c.id)
            if c.status == "pending":
                if o.actor == c.participants[1]:
                    return Action(kind="accept", conversation_id=c.id)
                return Action(kind="wait")
            if c.next_speaker == o.actor:
                lines = (
                    "Ik vind het hier rustig.",
                    "Dat klinkt prettig.",
                    "Ik neem straks weer wat tijd voor mezelf.",
                    "Prima, dat doe ik ook.",
                    "Fijn dat we even konden praten.",
                    "Tot later!",
                )
                return Action(kind="say", conversation_id=c.id, text=lines[c.turns])
            return Action(kind="wait")
        if not urgent and o.invitees:
            return Action(kind="invite", target=o.invitees[0])
        return None

    @staticmethod
    def _cognitive(o: Observation) -> Action:
        proposal = None
        if o.goal and o.goal.status == "active":
            kind, target = o.goal.kind, o.goal.target
        else:
            if o.energy <= 30:
                kind, target = "rest", o.home
            elif o.hunger >= 35 and o.food:
                kind, target = "eat", o.room
            elif o.destinations:
                # Prefer a destination not recently visited in this actor's retrieved memories.
                visits = {
                    room: max(
                        (
                            m.tick
                            for m in o.memories
                            if m.actor == o.actor
                            and m.action == "move"
                            and m.kind == "completed"
                            and m.room == room
                        ),
                        default=-1,
                    )
                    for room in o.destinations
                }
                kind, target = "visit", min(o.destinations, key=lambda room: (visits[room], room))
            else:
                return Action(kind="wait")
            proposal = GoalProposal(kind=kind, target=target)
        if o.energy <= 15 and o.room == o.home:
            action = Action(kind="sleep")
        elif o.hunger >= 70 and o.food:
            action = Action(kind="eat")
        elif target != o.room and target in o.destinations:
            action = Action(kind="move", target=target)
        elif target == o.room and kind == "rest":
            action = Action(kind="sleep")
        elif target == o.room and kind == "eat" and o.food:
            action = Action(kind="eat")
        else:
            action = Action(kind="wait")
        return action.model_copy(update={"goal": proposal})
