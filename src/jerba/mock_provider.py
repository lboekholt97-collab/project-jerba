"""Pure deterministic mock: no GPU, SDK, network, host tools, or mutable context."""

from typing import Protocol

from jerba.observations import Observation
from jerba.simulation import Action, GoalProposal


class Provider(Protocol):
    def decide(self, observation: Observation) -> str: ...


class MockProvider:
    def decide(self, observation: Observation) -> str:
        o = observation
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
