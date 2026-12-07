"""One decision turn without storage: ask rules or provider, apply breaker rules.

Everything here works on a world and a breaker state passed in, so it needs no database.
The result is only a proposal; the caller commits it atomically if the world is unchanged.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass

from jerba.domain.world import World
from jerba.engine.observations import Observation, observe
from jerba.engine.ports import Provider
from jerba.engine.provider_guard import BreakerState, is_open, record
from jerba.engine.simulation import prepare

MAX_PROPOSAL_CHARS = 4096
Needs = Callable[[Observation], str | None]


@dataclass(frozen=True)
class Proposal:
    """A provider answer obtained outside the write transaction, not yet authoritative."""

    decisions: int
    actor: str
    raw: str
    reason: str | None
    latency_ms: int
    details: dict
    source: str = "provider"  # "rules" when code answered an urgent need without the model


def bounded(raw: object) -> str:
    return raw if isinstance(raw, str) and len(raw) <= MAX_PROPOSAL_CHARS else ""


def consult(
    world: World, breaker: BreakerState, provider: Provider, needs: Needs | None = None
) -> Proposal:
    """Ask rules first, then the provider unless the breaker is open. No retries.

    Mutates `world` in memory (prepare); the committed state is recomputed identically later.
    """
    actor, _ = prepare(world)
    observation = observe(world, actor)
    forced = needs(observation) if needs is not None else None
    if forced is not None:
        # Urgent needs are served by rules even while the breaker is open; the provider is
        # neither called nor judged, so the breaker state is left alone.
        return Proposal(world.decisions, actor, bounded(forced), None, 0, {}, "rules")
    if is_open(breaker, world.tick):
        return Proposal(world.decisions, actor, "", "breaker_open", 0, {})
    started = time.monotonic()
    raw, reason = "", None
    try:
        raw = provider.decide(observation)
    except Exception as error:
        # Only a short reason code is kept, never exception text.
        reason = getattr(error, "reason", None)
        reason = reason if isinstance(reason, str) else "exception"
    latency = round((time.monotonic() - started) * 1000)
    details = getattr(provider, "last_call", None)
    return Proposal(
        world.decisions,
        actor,
        bounded(raw),
        reason,
        latency,
        {
            "prompt_tokens": getattr(details, "prompt_tokens", None),
            "output_tokens": getattr(details, "output_tokens", None),
            "raw": getattr(details, "raw", None) if reason else None,
            "creative_calls": getattr(details, "creative_calls", 0),
            "creative_prompt_tokens": getattr(details, "creative_prompt_tokens", None),
            "creative_output_tokens": getattr(details, "creative_output_tokens", None),
        }
        if details is not None
        else {},
    )


def breaker_after(before: BreakerState, proposal: Proposal, tick: int) -> BreakerState:
    """Rules decisions and skipped calls say nothing about the provider; only real calls count."""
    if proposal.source == "rules" or proposal.reason == "breaker_open":
        return before
    return record(before, tick, proposal.reason is None)


def telemetry(proposal: Proposal, tick: int) -> dict | None:
    """Administrator record for this decision, or None when there is nothing to keep."""
    if proposal.source == "rules":
        return {"source": "rules", "reason": None, "latency_ms": 0, "tick": tick}
    if proposal.reason is None and not proposal.details:
        return None  # e.g. the mock: nothing worth storing
    return {
        "reason": proposal.reason,
        "latency_ms": proposal.latency_ms,
        "tick": tick,
        **proposal.details,
    }
