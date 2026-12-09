import json
import os
import subprocess
import sys
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.sqlite.store import Store
from jerba.domain.cognition import GOAL_TICKS, MEMORY_LIMIT, RETRIEVAL_LIMIT, retrieve
from jerba.domain.world import can_enter
from jerba.engine.configuration import WorldConfig
from jerba.engine.observations import observe
from jerba.engine.simulation import apply, prepare


@pytest.fixture
def config():
    return WorldConfig.model_validate_json(
        Path("tests/fixtures/m1b1.json").read_text(encoding="utf-8")
    )


def test_rest_goal_survives_move_and_restart_until_actual_sleep_completes(config, tmp_path):
    path = tmp_path / "goals.db"
    with Store(path, config) as store:
        store.step(MockProvider())
        store.step(MockProvider())
        sam = store.state().inhabitants["sam"]
        assert sam.goal.kind == "rest" and sam.goal.status == "active"
        assert sam.activity.kind == "move"
        original_goal = sam.goal
        snapshot = asdict(store.state())
    with Store(path) as store:
        assert asdict(store.state()) == snapshot
        while store.state().inhabitants["sam"].goal.status == "active":
            # Use explicit wait proposals for Sam once he has slept to inspect completion
            # before a subsequent goal replaces it in the same decision transaction.
            world = store.state()
            actor, _ = prepare(world)
            sam = world.inhabitants["sam"]
            if actor == "sam" and sam.goal.status == "completed":
                store.submit(f"decision:{world.decisions}", "sam", '{"kind":"wait"}')
            else:
                store.step(MockProvider())
            assert store.state().decisions < 30
        sam = store.state().inhabitants["sam"]
        assert sam.goal == replace(original_goal, status="completed")
        assert sam.room == "sam_home" and sam.energy > 20
        completed = [
            e for e in store.events() if e["kind"] == "goal_completed" and e["actor"] == "sam"
        ]
        assert len(completed) == 1 and completed[0]["action_id"] == original_goal.action_id


def test_witnesses_are_fixed_at_event_time_and_private_goals_never_shared(config):
    world = config.world()
    apply(world, "mira", "meal", '{"kind":"eat","goal":{"kind":"eat","target":"square"}}')
    sam = world.inhabitants["sam"]
    assert any(m.event_id == "meal:started" for m in sam.memories)
    assert not any(m.kind.startswith("goal_") for m in sam.memories)
    apply(world, "sam", "home", '{"kind":"move","target":"sam_home"}')
    prepare(world)
    # Mira completes first at tick 2 while Sam is still in the source room.
    assert any(m.event_id == "meal:completed" for m in sam.memories)
    private = '{"kind":"eat","goal":{"kind":"eat","target":"sam_home"}}'
    apply(world, "sam", "private", private)
    mira = observe(world, "mira")
    assert "sam_home" not in json.dumps(asdict(mira))
    sam.room = "square"  # Test that later presence never copies private history.
    assert not any(m.event_id.startswith("private:") for m in observe(world, "mira").memories)


def test_sleeping_observer_does_not_acquire_other_events(config):
    world = config.world()
    world.inhabitants["sam"].home = "square"
    apply(world, "sam", "sleep", '{"kind":"sleep"}')
    apply(world, "mira", "meal", '{"kind":"eat"}')
    prepare(world)
    assert not any(m.actor == "mira" for m in world.inhabitants["sam"].memories)


@pytest.mark.parametrize("target", ["sam_home", "not_a_room"])
def test_forbidden_and_unknown_goal_errors_are_indistinguishable(config, target):
    world = config.world()
    raw = json.dumps({"kind": "wait", "goal": {"kind": "visit", "target": target}})
    result, _ = apply(world, "mira", "rejected", raw)
    assert not result.accepted
    assert result.message == "Actie niet beschikbaar; wachten."
    assert world.inhabitants["mira"].goal is None
    rendered = json.dumps(asdict(observe(world, "mira")))
    assert target not in rendered
    assert not any(m.kind == "rejected" for m in world.inhabitants["sam"].memories)


@pytest.mark.parametrize(
    "goal",
    [
        {"kind": "grant_access", "target": "square"},
        {"kind": "visit", "target": "mira_home", "status": "completed"},
        {"kind": "rest", "target": "square"},
        {"kind": "eat", "target": "square", "memories": ["invented fact"]},
    ],
)
def test_model_cannot_write_memory_goal_status_or_permissions(config, goal):
    world = config.world()
    result, _ = apply(world, "mira", "invalid", json.dumps({"kind": "eat", "goal": goal}))
    assert not result.accepted
    assert world.rooms["square"].food == 12
    assert world.inhabitants["mira"].goal is None
    assert all(m.action == "wait" for m in world.inhabitants["mira"].memories)


def test_goal_does_not_bypass_action_checks_or_get_replaced_midway(config):
    world = config.world()
    raw = '{"kind":"wait","goal":{"kind":"rest","target":"mira_home"}}'
    apply(world, "mira", "goal", raw)
    apply(world, "sam", "wait", '{"kind":"wait"}')
    prepare(world)
    original = world.inhabitants["mira"].goal
    result, _ = apply(world, "mira", "illegal", '{"kind":"sleep"}')
    assert not result.accepted and world.inhabitants["mira"].goal == original
    apply(world, "sam", "wait2", '{"kind":"wait"}')
    prepare(world)
    result, _ = apply(
        world, "mira", "replace", '{"kind":"wait","goal":{"kind":"eat","target":"square"}}'
    )
    assert not result.accepted and world.inhabitants["mira"].goal == original


def test_goal_deadline_and_depleted_food_release_stuck_goals(config):
    world = config.world()
    world.inhabitants = {"mira": world.inhabitants["mira"]}
    apply(world, "mira", "goal", '{"kind":"wait","goal":{"kind":"visit","target":"mira_home"}}')
    for i in range(GOAL_TICKS):
        prepare(world)
        if i < GOAL_TICKS - 1:
            apply(world, "mira", f"wait{i}", '{"kind":"wait"}')
    assert world.inhabitants["mira"].goal.status == "expired"
    world.rooms["square"].food = 0
    apply(world, "mira", "foodgoal", '{"kind":"wait","goal":{"kind":"eat","target":"square"}}')
    prepare(world)
    assert world.inhabitants["mira"].goal.status == "blocked"


def test_last_meal_goal_is_completed_not_blocked_by_its_own_reservation(config):
    world = config.world()
    world.rooms["square"].food = 1
    apply(world, "mira", "last", '{"kind":"eat","goal":{"kind":"eat","target":"square"}}')
    prepare(world)
    assert world.inhabitants["mira"].goal.status == "active"
    apply(world, "sam", "wait", '{"kind":"wait"}')
    prepare(world)
    assert world.inhabitants["mira"].goal.status == "active"
    apply(world, "sam", "wait2", '{"kind":"wait"}')
    prepare(world)
    assert world.inhabitants["mira"].goal.status == "completed"


def test_retrieved_actual_visit_changes_mock_choice_and_is_immutable(config):
    world = config.world()
    actor = world.inhabitants["mira"]
    actor.hunger = 0
    world.rooms["sam_home"].allowed.append("mira")
    world.inhabitants = {"mira": actor}
    apply(world, "mira", "visit", '{"kind":"move","target":"mira_home"}')
    prepare(world)
    apply(world, "mira", "return", '{"kind":"move","target":"square"}')
    prepare(world)
    observation = observe(world, "mira")
    assert any(m.event_id == "visit:completed" for m in observation.memories)
    choice = json.loads(MockProvider().decide(observation))
    assert choice["goal"]["target"] == "sam_home"
    without_history = json.loads(MockProvider().decide(replace(observation, memories=())))
    assert without_history["goal"]["target"] == "mira_home"
    actor.memories.clear()
    assert observation.memories
    assert all(m.event_id for m in observation.memories)


def test_1000_cognitive_decisions_bounded_replay_and_resume(config, tmp_path):
    def run(store, steps):
        for _ in range(steps):
            assert store.step(MockProvider()).accepted
            world = store.state()
            assert all(room.food >= 0 for room in world.rooms.values())
            for actor in world.inhabitants.values():
                assert can_enter(world, actor.id, actor.room)
                assert len(actor.memories) <= MEMORY_LIMIT
                assert len(retrieve(world, actor.id)) <= RETRIEVAL_LIMIT
                assert len({m.event_id for m in actor.memories}) == len(actor.memories)

    with Store(tmp_path / "baseline.db", config) as store:
        run(store, 1000)
        expected, events, decisions = (
            asdict(store.state()),
            store.events(),
            store.recorded_decisions(),
        )
        sources = {f"{e['action_id']}:{e['kind']}" for e in events}
        for actor in store.state().inhabitants.values():
            assert all(m.event_id in sources for m in actor.memories)
            assert len(actor.memories) == MEMORY_LIMIT
        assert any(e["kind"] == "goal_completed" for e in events)
    with Store(tmp_path / "replay.db", config) as store:
        for request in decisions:
            store.submit(*request)
        assert asdict(store.state()) == expected
        assert store.events() == events
    path = tmp_path / "resume.db"
    with Store(path, config) as store:
        run(store, 333)
        paused = asdict(store.state())
    with Store(path) as store:
        assert asdict(store.state()) == paused
        run(store, 667)
        assert asdict(store.state()) == expected
        assert store.events() == events


@pytest.mark.parametrize("boundary", ["before_commit", "after_commit"])
def test_process_exit_keeps_goal_memory_event_and_food_atomic(config, tmp_path, boundary):
    path = tmp_path / "crash.db"
    raw = '{"kind":"eat","goal":{"kind":"eat","target":"square"}}'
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
    store.submit('decision:0', 'mira', sys.argv[3], fault=crash)
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(path), boundary, raw],
        env=dict(os.environ, PYTHONPATH=str(Path("src").resolve())),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 73, result.stderr
    with Store(path) as store:
        committed = boundary == "after_commit"
        assert (store.state().inhabitants["mira"].goal is not None) == committed
        assert bool(store.state().inhabitants["sam"].memories) == committed
        store.submit("decision:0", "mira", raw)
        snapshot, events = asdict(store.state()), store.events()
        store.submit("decision:0", "mira", raw)
        assert asdict(store.state()) == snapshot and store.events() == events
        assert store.state().rooms["square"].food == 11
    with Store(tmp_path / "baseline.db", config) as store:
        store.submit("decision:0", "mira", raw)
        assert asdict(store.state()) == snapshot and store.events() == events


def test_legacy_m1a_checkpoint_stays_legacy_without_fabricated_memory(tmp_path):
    config = WorldConfig.model_validate_json(Path("tests/fixtures/m1a.json").read_text())
    path = tmp_path / "legacy.db"
    with Store(path, config) as store:
        store.step(MockProvider())
        legacy = asdict(store.state())
        del legacy["cognition_version"]
        for actor in legacy["inhabitants"].values():
            del actor["goal"], actor["memories"]
        initial = config.model_dump()
        del initial["cognition"]
        store.connection.execute("UPDATE checkpoint SET state=?", (json.dumps(legacy),))
        store.connection.execute("UPDATE metadata SET value=?", (json.dumps(initial),))
    with Store(path, config) as store:
        assert store.state().cognition_version is None
        assert store.state().decisions == 1
        for _ in range(20):
            store.step(MockProvider())
        assert all(not a.memories and a.goal is None for a in store.state().inhabitants.values())
    with pytest.raises(ValueError, match="Configuration differs"):
        Store(path, config.model_copy(update={"cognition": True}))


def test_unknown_cognition_version_and_inconsistent_rules_are_rejected(config, tmp_path):
    path = tmp_path / "future.db"
    with Store(path, config) as store:
        raw = asdict(store.state())
        assert raw["rules_version"] != "m1a-1"
        raw["cognition_version"] = "future"
        store.connection.execute("UPDATE checkpoint SET state=?", (json.dumps(raw),))
    with pytest.raises(ValueError, match="cognition version"):
        Store(path)


def test_cli_exposes_only_requested_actor_projection(config, tmp_path, capsys):
    from jerba.cli.app import main

    path = tmp_path / "cli.db"
    with Store(path, config) as store:
        store.step(MockProvider())
        before = asdict(store.state())
    assert main(["--db", str(path), "observe", "sam"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["actor"] == "sam"
    assert output["memories"] and not any(m["kind"].startswith("goal_") for m in output["memories"])
    assert "blauw schrift" not in json.dumps(output)
    with Store(path) as store:
        assert asdict(store.state()) == before


@pytest.mark.parametrize("boundary", ["before_commit", "after_commit"])
def test_goal_completion_and_witness_memory_recover_atomically(config, tmp_path, boundary):
    config.inhabitants[1].room = "sam_home"
    path = tmp_path / "complete.db"
    with Store(path, config) as store:
        store.submit("decision:0", "mira", '{"kind":"eat","goal":{"kind":"eat","target":"square"}}')
        store.submit("decision:1", "sam", '{"kind":"sleep"}')
        before = asdict(store.state())

        def interrupt(point):
            if point == boundary:
                raise KeyboardInterrupt

        with pytest.raises(KeyboardInterrupt):
            store.submit("decision:2", "mira", '{"kind":"wait"}', fault=interrupt)
    with Store(path) as store:
        if boundary == "before_commit":
            assert asdict(store.state()) == before
        store.submit("decision:2", "mira", '{"kind":"wait"}')
        snapshot, events = asdict(store.state()), store.events()
        assert store.state().inhabitants["mira"].goal.status == "completed"
        assert sum(e["kind"] == "goal_completed" for e in events) == 1
        assert store.state().rooms["square"].food == 11
        store.submit("decision:2", "mira", '{"kind":"wait"}')
        assert asdict(store.state()) == snapshot and store.events() == events
    with Store(tmp_path / "baseline.db", config) as store:
        store.submit("decision:0", "mira", '{"kind":"eat","goal":{"kind":"eat","target":"square"}}')
        store.submit("decision:1", "sam", '{"kind":"sleep"}')
        store.submit("decision:2", "mira", '{"kind":"wait"}')
        assert asdict(store.state()) == snapshot and store.events() == events
