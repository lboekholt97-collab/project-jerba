"""Ports the engine depends on; adapters implement them."""

from typing import Protocol

from jerba.engine.observations import Observation


class Provider(Protocol):
    """Proposes one action as JSON text. May raise; the caller falls back to waiting."""

    def decide(self, observation: Observation) -> str: ...
