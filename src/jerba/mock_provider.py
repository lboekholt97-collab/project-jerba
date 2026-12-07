"""Pure deterministic mock: no GPU, SDK, network, host tools, or mutable context."""

from typing import Protocol

from jerba.observations import Observation
from jerba.simulation import Action


class Provider(Protocol):
    def decide(self, observation: Observation) -> str: ...


class MockProvider:
    def decide(self, observation: Observation) -> str:
        o = observation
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
