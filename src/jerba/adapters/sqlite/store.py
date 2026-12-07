"""One SQLite write transaction owns each complete decision transition."""

import json
import sqlite3
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from pydantic import TypeAdapter

from jerba.adapters.providers.mock import Provider
from jerba.domain.world import COGNITION_VERSION, CONVERSATION_VERSION, RULES_VERSION, World
from jerba.engine.configuration import WorldConfig
from jerba.engine.observations import Observation, observe
from jerba.engine.provider_guard import BreakerState, is_open, record
from jerba.engine.simulation import Outcome, apply, prepare

FaultHook = Callable[[str], None]
WORLD_ADAPTER = TypeAdapter(World)


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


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


class Store:
    def __init__(self, path: Path, config: WorldConfig | None = None):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path, isolation_level=None, timeout=5)
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.execute("PRAGMA synchronous = FULL")
        try:
            self.connection.execute("BEGIN IMMEDIATE")
            version = self.connection.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                sql = Path(__file__).with_name("migrations").joinpath("001_initial.sql")
                # executescript would implicitly commit an existing transaction.
                for statement in sql.read_text(encoding="utf-8").split(";"):
                    if statement.strip():
                        self.connection.execute(statement)
            elif version != 1:
                raise ValueError("Unsupported database schema version")
            existing = self.connection.execute("SELECT state FROM checkpoint WHERE id=1").fetchone()
            if existing is None:
                if config is None:
                    raise ValueError("A new simulation requires a configuration")
                self.connection.execute(
                    "INSERT INTO checkpoint VALUES (1, ?)", (canonical(asdict(config.world())),)
                )
                self.connection.execute(
                    "INSERT INTO metadata VALUES ('initial_config', ?)",
                    (canonical(config.model_dump()),),
                )
            elif config is not None:
                initial = self.connection.execute(
                    "SELECT value FROM metadata WHERE key='initial_config'"
                ).fetchone()[0]
                if canonical(WorldConfig.model_validate_json(initial).model_dump()) != canonical(
                    config.model_dump()
                ):
                    raise ValueError("Configuration differs; use a new database for a new world")
            self.state()  # Reject incompatible rules before writing anything.
            self.connection.commit()
        except BaseException:
            self.connection.rollback()
            self.connection.close()
            raise

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def state(self) -> World:
        row = self.connection.execute("SELECT state FROM checkpoint WHERE id=1").fetchone()
        world = WORLD_ADAPTER.validate_json(row[0])
        if world.cognition_version not in (None, COGNITION_VERSION, CONVERSATION_VERSION):
            raise ValueError("Unsupported cognition version")
        expected_rules = world.cognition_version or RULES_VERSION
        if world.rules_version != expected_rules:
            raise ValueError("Unsupported simulation rules version")
        if world.conversations and world.cognition_version != CONVERSATION_VERSION:
            raise ValueError("Conversations require supported rules")
        return world

    def events(self) -> list[dict]:
        """Administrator audit only; never supplied to inhabitants or providers."""
        return [
            json.loads(row[0])
            for row in self.connection.execute("SELECT body FROM events ORDER BY sequence")
        ]

    def recorded_decisions(self) -> list[tuple[str, str, str]]:
        return list(
            self.connection.execute(
                "SELECT action_id, actor, proposal FROM decisions ORDER BY rowid"
            )
        )

    def step(
        self,
        provider: Provider,
        *,
        needs: Callable[[Observation], str | None] | None = None,
        fault: FaultHook | None = None,
    ) -> Outcome:
        """One decision. `needs` is an opt-in rule hook that may answer before the provider."""
        return self._transition(proposal=self._consult(provider, needs), fault=fault)

    def submit(
        self, action_id: str, actor: str, proposal: str, *, fault: FaultHook | None = None
    ) -> Outcome:
        """Trusted scheduler/replay entry, not an inhabitant-selectable identity."""
        if not action_id or len(action_id) > 128:
            raise ValueError("Invalid action ID")
        return self._transition(request=(action_id, actor, proposal), fault=fault)

    def _consult(
        self, provider: Provider, needs: Callable[[Observation], str | None] | None = None
    ) -> Proposal:
        """Ask the provider without holding the write lock: inference may take many seconds.

        The result only counts if the committed state is unchanged when the write transaction
        starts. An open circuit breaker skips the call and yields the wait fallback.
        """
        world = self.state()
        actor, _ = prepare(world)  # in memory only; recomputed identically when committing
        observation = observe(world, actor)
        forced = needs(observation) if needs is not None else None
        if forced is not None:
            # Urgent needs are served by rules even while the breaker is open; the provider
            # is neither called nor judged, so the breaker state is left alone.
            return Proposal(world.decisions, actor, self._bounded(forced), None, 0, {}, "rules")
        if is_open(self.breaker(), world.tick):
            return Proposal(world.decisions, actor, "", "breaker_open", 0, {})
        started = time.monotonic()
        raw, reason = "", None
        try:
            raw = provider.decide(observation)
        except Exception as error:
            # No retries. Only a short reason code is kept, never exception text.
            reason = getattr(error, "reason", None)
            reason = reason if isinstance(reason, str) else "exception"
        latency = round((time.monotonic() - started) * 1000)
        details = getattr(provider, "last_call", None)
        return Proposal(
            world.decisions,
            actor,
            self._bounded(raw),
            reason,
            latency,
            {
                "prompt_tokens": getattr(details, "prompt_tokens", None),
                "output_tokens": getattr(details, "output_tokens", None),
                "raw": getattr(details, "raw", None) if reason else None,
            }
            if details is not None
            else {},
        )

    def _transition(
        self,
        *,
        proposal: Proposal | None = None,
        request: tuple[str, str, str] | None = None,
        fault: FaultHook | None = None,
    ) -> Outcome:
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            if request is not None:
                old = self.connection.execute(
                    "SELECT actor, proposal, outcome FROM decisions WHERE action_id=?",
                    (request[0],),
                ).fetchone()
                if old is not None:
                    if (old[0], old[1]) != (request[1], self._bounded(request[2])):
                        raise ValueError("Request unavailable")
                    self.connection.rollback()
                    return Outcome(**json.loads(old[2]))
            world = self.state()
            actor, events = prepare(world)
            if request is not None:
                action_id, requested_actor, raw = request
                if requested_actor != actor:
                    raise ValueError("Request unavailable")
            else:
                assert proposal is not None
                if (proposal.decisions, proposal.actor) != (world.decisions, actor):
                    raise ValueError("State changed during provider call")
                action_id, raw = f"decision:{world.decisions}", proposal.raw
            raw = self._bounded(raw)
            outcome, started = apply(world, actor, action_id, raw)
            self.connection.execute(
                "INSERT INTO decisions VALUES (?, ?, ?, ?)",
                (action_id, actor, raw, canonical(asdict(outcome))),
            )
            for event in events + started:
                self.connection.execute(
                    "INSERT INTO events(action_id, actor, body) VALUES (?, ?, ?)",
                    (event.action_id, event.actor, canonical(asdict(event))),
                )
            if proposal is not None:
                self._record_call(action_id, proposal, world.tick)
            self.connection.execute(
                "UPDATE checkpoint SET state=? WHERE id=1", (canonical(asdict(world)),)
            )
            if fault:
                fault("before_commit")
            self.connection.commit()
            if fault:
                fault("after_commit")
            return outcome
        except BaseException:
            if self.connection.in_transaction:
                self.connection.rollback()
            raise

    # Provider telemetry lives in the existing metadata table, so the relational schema stays 1.
    # It is administrator data (decision-linked) and never enters observations or memories.

    def _put(self, key: str, value: object) -> None:
        self.connection.execute(
            "INSERT OR REPLACE INTO metadata VALUES (?, ?)", (key, canonical(value))
        )

    def _get(self, key: str) -> object | None:
        row = self.connection.execute("SELECT value FROM metadata WHERE key=?", (key,)).fetchone()
        return None if row is None else json.loads(row[0])

    def breaker(self) -> BreakerState:
        value = self._get("provider_breaker")
        return BreakerState(**value) if isinstance(value, dict) else BreakerState()

    def _record_call(self, action_id: str, proposal: Proposal, tick: int) -> None:
        if proposal.source == "rules":
            self._put(
                f"provider_call:{action_id}",
                {"source": "rules", "reason": None, "latency_ms": 0, "tick": tick},
            )
            return
        before = self.breaker()
        # A skipped call says nothing about the provider; counting it would extend the pause.
        after = (
            before
            if proposal.reason == "breaker_open"
            else record(before, tick, proposal.reason is None)
        )
        if after != before:
            self._put("provider_breaker", asdict(after))
        if proposal.reason is not None or proposal.details:
            body = {
                "reason": proposal.reason,
                "latency_ms": proposal.latency_ms,
                "tick": tick,
                **proposal.details,
            }
            self._put(f"provider_call:{action_id}", body)

    def provider_calls(self) -> list[tuple[str, dict]]:
        """Administrator telemetry, in decision order."""
        rows = self.connection.execute(
            "SELECT key, value FROM metadata WHERE key LIKE 'provider_call:%' ORDER BY rowid"
        )
        return [(key.split(":", 1)[1], json.loads(value)) for key, value in rows]

    def record_probe(self, info: dict[str, str]) -> bool:
        """Append a model/version record; True when the model digest changed since last run."""
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            probes = self._get("provider_probes")
            probes = probes if isinstance(probes, list) else []
            previous = [p for p in probes if p.get("model") == info.get("model")]
            changed = bool(previous) and previous[-1].get("digest") != info.get("digest")
            probes.append({**info, "at_utc": datetime.now(UTC).isoformat(timespec="seconds")})
            self._put("provider_probes", probes[-20:])
            self.connection.commit()
            return changed
        except BaseException:
            self.connection.rollback()
            raise

    def probes(self) -> list[dict]:
        value = self._get("provider_probes")
        return value if isinstance(value, list) else []

    def paused(self) -> bool:
        return self._get("paused") is True

    def set_paused(self, paused: bool) -> None:
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            self._put("paused", paused)
            self.connection.commit()
        except BaseException:
            self.connection.rollback()
            raise

    @staticmethod
    def _bounded(raw: object) -> str:
        return raw if isinstance(raw, str) and len(raw) <= 4096 else ""
