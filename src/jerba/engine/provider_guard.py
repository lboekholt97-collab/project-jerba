"""Pure circuit-breaker rules and call records; no I/O, SDK or persistence dependencies.

Thresholds are fictional development rules, versioned as m1c-1 in ADR 0004.
"""

from dataclasses import dataclass

GUARD_VERSION = "m1c-1"
FAILURE_THRESHOLD = 3
PAUSE_TICKS = 8


@dataclass(frozen=True)
class BreakerState:
    failures: int = 0
    open_until: int = 0


@dataclass
class CallDetails:
    """Optional facts a provider may expose after each call; admin telemetry only."""

    prompt_tokens: int | None = None
    output_tokens: int | None = None
    raw: str | None = None  # rejected model text, bounded; never shown to inhabitants
    creative_calls: int = 0
    creative_prompt_tokens: int | None = None
    creative_output_tokens: int | None = None


def is_open(state: BreakerState, tick: int) -> bool:
    return tick < state.open_until


def record(state: BreakerState, tick: int, ok: bool) -> BreakerState:
    """Consecutive failures open the breaker; the first call after the pause is a probe.

    The failure count is kept while open, so one failed probe reopens immediately and one
    success resets everything.
    """
    if ok:
        return BreakerState()
    failures = state.failures + 1
    open_until = tick + PAUSE_TICKS if failures >= FAILURE_THRESHOLD else state.open_until
    return BreakerState(failures, open_until)
