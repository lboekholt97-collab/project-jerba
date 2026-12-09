"""Deterministic needs policy: code handles urgent needs that have available means.

This is the hybrid architecture approved in PHASE_0_DECISION: the engine decides urgent needs,
the model chooses among what remains. In the Phase 0 baseline the model alone repeatedly ignored
urgent hunger and exhaustion. Thresholds equal the mock's conversation-exit rule (ADR 0003) and
are fictional development rules versioned m1c-1; they are not model judgments.
"""

from jerba.engine.actions import TRANSFERS, Action
from jerba.engine.observations import Observation

URGENT_HUNGER = 70
URGENT_ENERGY = 30


SPOT_USES = {"sleep": "sleep", "eat": "eat", "create": "create", "leisure": "leisure"}


def spot_for(o: Observation, use: str) -> str | None:
    """Spot to walk to before `use`; None when this room ties no spot to it or one is here."""
    places = [s for s in o.spots if use in s.uses]
    if not places or any(s.here for s in places):
        return None
    return places[0].id


def reach(o: Observation, raw: str) -> str:
    """M3b: walk first to the spot a proposed action needs, keeping its goal; else unchanged."""
    if not o.spots:
        return raw
    action = Action.model_validate_json(raw)
    target = spot_for(o, SPOT_USES[action.kind]) if action.kind in SPOT_USES else None
    if action.kind in TRANSFERS:
        c = next((c for c in o.containers if c.id == action.target), None)
        if c is not None and not c.here:
            target = c.spot
    if target is None:
        return raw
    return Action(kind="go", target=target, goal=action.goal).model_dump_json()


def urgent_action(o: Observation) -> str | None:
    urgent = _urgent(o)
    return reach(o, urgent) if urgent is not None else None


def _urgent(o: Observation) -> str | None:
    """Proposal JSON for an urgent need, or None when the model may choose freely.

    Energy outranks hunger. Only means visible in the observation are used: a bed means being
    at home, food means food in the current room (M2a: carried, or in an accessible container
    here). In M2a the way home follows the actor's own route. Without means the model still
    chooses, with the full set of legal actions.
    """
    if o.energy <= URGENT_ENERGY:
        if o.room == o.home:
            return Action(kind="sleep").model_dump_json()
        step = o.home if o.home in o.destinations else dict(o.routes).get(o.home)
        if step is not None:
            return Action(kind="move", target=step).model_dump_json()
    if o.hunger >= URGENT_HUNGER and o.items_enabled:
        return _urgent_food(o)
    if o.hunger >= URGENT_HUNGER and o.food > 0:
        return Action(kind="eat").model_dump_json()
    return None


def _urgent_food(o: Observation) -> str | None:
    """M2a: eat what is carried, else take food from an accessible container here."""
    for view in o.inventory:
        if view.edible:
            return Action(kind="eat", item=view.item).model_dump_json()
    if o.inventory_space:
        for c in o.containers:
            for view in c.items if c.accessible else ():
                if view.edible:
                    amount = min(2, o.inventory_space, view.quantity)
                    action = Action(kind="take", target=c.id, item=view.item, quantity=amount)
                    return action.model_dump_json()
    return None
