"""One SQLite write transaction owns each complete decision transition."""

import json
import sqlite3
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from pydantic import TypeAdapter

from jerba.configuration import WorldConfig
from jerba.domain import COGNITION_VERSION, CONVERSATION_VERSION, RULES_VERSION, World
from jerba.mock_provider import Provider
from jerba.observations import observe
from jerba.simulation import Outcome, apply, prepare

FaultHook = Callable[[str], None]
WORLD_ADAPTER = TypeAdapter(World)


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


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

    def step(self, provider: Provider, *, fault: FaultHook | None = None) -> Outcome:
        return self._transition(provider=provider, fault=fault)

    def submit(
        self, action_id: str, actor: str, proposal: str, *, fault: FaultHook | None = None
    ) -> Outcome:
        """Trusted scheduler/replay entry, not an inhabitant-selectable identity."""
        if not action_id or len(action_id) > 128:
            raise ValueError("Invalid action ID")
        return self._transition(request=(action_id, actor, proposal), fault=fault)

    def _transition(
        self,
        *,
        provider: Provider | None = None,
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
                action_id = f"decision:{world.decisions}"
                assert provider is not None
                try:
                    raw = provider.decide(observe(world, actor))
                except Exception:
                    # M1a's local mock has no retries; external deadlines belong to M1c.
                    raw = ""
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

    @staticmethod
    def _bounded(raw: object) -> str:
        return raw if isinstance(raw, str) and len(raw) <= 4096 else ""
