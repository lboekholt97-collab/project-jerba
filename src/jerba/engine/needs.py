"""Deterministic needs policy: code handles urgent needs that have available means.

This is the hybrid architecture approved in PHASE_0_DECISION: the engine decides urgent needs,
the model chooses among what remains. In the Phase 0 baseline the model alone repeatedly ignored
urgent hunger and exhaustion. Thresholds equal the mock's conversation-exit rule (ADR 0003) and
are fictional development rules versioned m1c-1; they are not model judgments.
"""

from jerba.engine.observations import Observation
from jerba.engine.simulation import Action

URGENT_HUNGER = 70
URGENT_ENERGY = 30


def urgent_action(o: Observation) -> str | None:
    """Proposal JSON for an urgent need, or None when the model may choose freely.

    Energy outranks hunger. Only means visible in the observation are used: a bed means being
    at home, food means food in the current room. Without means the model still chooses,
    with the full set of legal actions.
    """
    if o.energy <= URGENT_ENERGY:
        if o.room == o.home:
            return Action(kind="sleep").model_dump_json()
        if o.home in o.destinations:
            return Action(kind="move", target=o.home).model_dump_json()
    if o.hunger >= URGENT_HUNGER and o.food > 0:
        return Action(kind="eat").model_dump_json()
    return None
