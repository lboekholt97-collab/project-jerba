import json
import os
import sqlite3
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.sqlite.store import Store
from jerba.engine.configuration import WorldConfig


@pytest.fixture
def config():
    return WorldConfig.model_validate_json(
        Path("tests/fixtures/m1a.json").read_text(encoding="utf-8")
    )


@pytest.mark.parametrize("boundary", ["before_commit", "after_commit"])
def test_hard_process_exit_then_retry_does_not_duplicate_consumption(config, tmp_path, boundary):
    path = tmp_path / "crash.db"
    with Store(path, config):
        pass
    script = """
import os, sys
from pathlib import Path
from jerba.adapters.sqlite.store import Store
def crash(point):
    if point == sys.argv[2]:
        os._exit(73)
with Store(Path(sys.argv[1])) as store:
    store.submit('decision:0', 'mira', '{"kind":"eat"}', fault=crash)
"""
    env = dict(os.environ, PYTHONPATH=str(Path("src").resolve()))
    result = subprocess.run(
        [sys.executable, "-c", script, str(path), boundary],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 73, result.stderr
    with Store(path) as recovered:
        assert recovered.state().rooms["square"].food == (12 if boundary == "before_commit" else 11)
        assert len(recovered.events()) == (0 if boundary == "before_commit" else 1)
        outcome = recovered.submit("decision:0", "mira", '{"kind":"eat"}')
        snapshot = asdict(recovered.state())
        assert recovered.submit("decision:0", "mira", '{"kind":"eat"}') == outcome
        assert asdict(recovered.state()) == snapshot
        assert len(recovered.events()) == 1
        assert recovered.state().rooms["square"].food == 11
        assert recovered.state().inhabitants["mira"].activity.kind == "eat"
        for _ in range(20):
            recovered.step(MockProvider())
        recovered_state, recovered_events = asdict(recovered.state()), recovered.events()
    with Store(tmp_path / "uninterrupted.db", config) as baseline:
        baseline.submit("decision:0", "mira", '{"kind":"eat"}')
        for _ in range(20):
            baseline.step(MockProvider())
        assert asdict(baseline.state()) == recovered_state
        assert baseline.events() == recovered_events


def test_interrupt_rolls_back_completion_clock_and_new_start_together(config, tmp_path):
    with Store(tmp_path / "atomic.db", config) as store:
        store.submit("decision:0", "mira", '{"kind":"eat"}')
        store.submit("decision:1", "sam", '{"kind":"sleep"}')
        before, events = asdict(store.state()), store.events()

        def interrupt(point):
            if point == "before_commit":
                raise KeyboardInterrupt

        with pytest.raises(KeyboardInterrupt):
            store.step(MockProvider(), fault=interrupt)
        assert asdict(store.state()) == before
        assert store.events() == events
        store.step(MockProvider())
        assert store.state().tick == 2
        assert store.state().inhabitants["sam"].activity.end_tick == 8
        assert sum(e["kind"] == "completed" for e in store.events()) == 1


def test_reused_id_and_wrong_actor_do_not_expose_or_modify_state(config, tmp_path):
    with Store(tmp_path / "ids.db", config) as store:
        store.submit("decision:0", "mira", '{"kind":"eat"}')
        before = asdict(store.state())
        for request in [
            ("decision:0", "sam", '{"kind":"eat"}'),
            ("decision:0", "mira", '{"kind":"wait"}'),
            ("new", "mira", '{"kind":"wait"}'),
            ("new", "unknown", '{"kind":"wait"}'),
        ]:
            with pytest.raises(ValueError, match="^Request unavailable$"):
                store.submit(*request)
            assert asdict(store.state()) == before


def test_migration_versions_config_match_and_foreign_keys(config, tmp_path):
    path = tmp_path / "schema.db"
    with Store(path, config) as store:
        assert store.connection.execute("PRAGMA user_version").fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError):
            store.connection.execute(
                "INSERT INTO events(action_id, actor, body) VALUES ('missing', 'mira', '{}')"
            )
    with Store(path, config) as store:
        assert store.state().tick == 0
    changed = config.model_copy(deep=True)
    changed.rooms[0].food += 1
    with pytest.raises(ValueError, match="Configuration differs"):
        Store(path, changed)
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA user_version = 999")
    with pytest.raises(ValueError, match="schema version"):
        Store(path)


def test_newer_rules_are_not_silently_run(config, tmp_path):
    path = tmp_path / "rules.db"
    with Store(path, config) as store:
        raw = asdict(store.state())
        raw["rules_version"] = "future"
        store.connection.execute("UPDATE checkpoint SET state=?", (json.dumps(raw),))
    with pytest.raises(ValueError, match="rules version"):
        Store(path)


def test_cli_status_stop_and_resume(config, tmp_path, capsys, monkeypatch):
    from jerba.cli.app import main

    path = tmp_path / "cli.db"
    args = ["--db", str(path)]
    with Store(path, config):
        pass
    assert main(args + ["run", "--steps", "3", "--delay", "0"]) == 0
    with Store(path) as store:
        before = asdict(store.state())
    assert main(args + ["status"]) == 0
    with Store(path) as store:
        assert asdict(store.state()) == before

    def stop(_):
        raise KeyboardInterrupt

    monkeypatch.setattr("jerba.cli.app.time.sleep", stop)
    assert main(args + ["run", "--steps", "100", "--delay", "0"]) == 0
    assert "Gestopt" in capsys.readouterr().out
    with Store(path) as store:
        assert store.state().decisions == 4
    monkeypatch.setattr("jerba.cli.app.time.sleep", lambda _: None)
    main(args + ["run", "--steps", "2", "--delay", "0"])
    with Store(path) as store:
        assert store.state().decisions == 6
