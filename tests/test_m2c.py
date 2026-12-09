"""M2c grid boundaries, deterministic walking and recovery evidence."""

import json
import os
import subprocess
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import pytest
from pydantic import ValidationError

from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.sqlite.store import Store
from jerba.domain import items, living, tiles
from jerba.domain.world import M2C_PASS_THROUGH_VERSION, M2C_VERSION, Activity, Grid, Position, Room
from jerba.engine.configuration import WorldConfig
from jerba.engine.observations import observe
from jerba.engine.simulation import apply, prepare


@pytest.fixture
def walk_config():
    return WorldConfig.model_validate(
        {
            "fictional": True,
            "version": "m2c",
            "rules_version": "m2c-2",
            "cognition": True,
            "conversations": True,
            "rules": {"move_energy_extra": 1},
            "rooms": [
                {
                    "id": "atelier",
                    "name": "Fictional atelier",
                    "public": True,
                    "neighbors": ["plein"],
                    "grid": {
                        "width": 3,
                        "height": 3,
                        "blocked": [{"x": 1, "y": 1}],
                        "doorways": {"plein": {"x": 2, "y": 1}},
                    },
                },
                {
                    "id": "plein",
                    "name": "Fictional plein",
                    "public": True,
                    "neighbors": ["atelier"],
                    "grid": {"width": 3, "height": 3, "doorways": {"atelier": {"x": 0, "y": 1}}},
                },
            ],
            "inhabitants": [
                {
                    "id": "mira",
                    "name": "Mira",
                    "home": "atelier",
                    "room": "atelier",
                    "position": {"x": 0, "y": 1},
                },
                {
                    "id": "sam",
                    "name": "Sam",
                    "home": "plein",
                    "room": "plein",
                    "position": {"x": 2, "y": 2},
                },
            ],
        }
    )


def assert_tiles(world):
    occupied = set()
    for actor in world.inhabitants.values():
        assert world.rooms[actor.room].grid.walkable(actor.position)
        key = (actor.room, actor.position)
        if tiles.blocking(world):
            assert key not in occupied
        occupied.add(key)


def start_walk(world, goal=False):
    raw = {"kind": "move", "target": "plein"}
    if goal:
        raw["goal"] = {"kind": "visit", "target": "plein"}
    result, _ = apply(world, "mira", "walk", json.dumps(raw))
    assert result.accepted
    return world.inhabitants["mira"]


@pytest.fixture
def tiled_config():
    return WorldConfig.model_validate_json(
        Path("config/worlds/m2c_demo.json").read_text(encoding="utf-8")
    )


@pytest.fixture
def legacy_walk_config(walk_config):
    raw = walk_config.model_dump()
    raw.pop("rules_version")
    return WorldConfig.model_validate(raw)


def test_tiled_fixture_round_trip_and_inherits_m2b(tiled_config, tmp_path):
    path = tmp_path / "tiles.db"
    with Store(path, tiled_config) as store:
        expected = asdict(store.state())
        assert store.state().rules_version == M2C_PASS_THROUGH_VERSION
        assert items.enabled(store.state()) and living.enabled(store.state())
        assert store.state().inhabitants["mira"].position == Position(0, 1)
    with Store(path, tiled_config) as store:
        assert asdict(store.state()) == expected


@pytest.mark.parametrize(
    "problem", ["blocked", "duplicate", "doorway", "reverse", "grid", "position"]
)
def test_reject_invalid_tiles(tiled_config, problem):
    raw = tiled_config.model_dump()
    room = next(r for r in raw["rooms"] if r["id"] == "noord_slaapkamer")
    if problem == "blocked":
        raw["inhabitants"][0]["position"] = dict(room["grid"]["blocked"][0])
    elif problem == "duplicate":
        raw["rules_version"] = M2C_VERSION  # original worlds reject duplicate starts
        raw["rules"]["floor_steps"] = False
        raw["inhabitants"][1]["position"] = raw["inhabitants"][0]["position"]
    elif problem == "doorway":
        room["grid"]["doorways"]["noord_woonkamer"] = {"x": 5, "y": 0}
    elif problem == "reverse":
        room["neighbors"] = []
    elif problem == "grid":
        room["grid"] = None
    else:
        raw["inhabitants"][0]["position"] = None
    with pytest.raises(ValidationError):
        WorldConfig.model_validate(raw)


@pytest.mark.parametrize("room", ["noord_slaapkamer", "plein"])
def test_floor_step_enters_an_ordinary_tile_after_one_tick(tiled_config, room):
    world = tiled_config.world()
    mira = world.inhabitants["mira"]
    mira.room, mira.position = room, Position(0, 0)
    for other in ("sam", "lot"):
        world.inhabitants[other].activity = Activity("rest", "wait", 4)
    assert "south" in observe(world, "mira").floor_steps
    assert "west" not in observe(world, "mira").floor_steps
    raw = '{"kind":"step","target":"south"}'
    assert apply(world, "mira", "walk", raw)[0].accepted
    assert mira.position == Position(0, 0)
    prepare(world)
    assert world.tick == 1 and mira.room == room and mira.position == Position(0, 1)
    assert mira.position not in world.rooms[room].grid.doorways.values()
    world.rules.floor_steps = False
    assert not apply(world, "mira", "old-rules", raw)[0].accepted


@pytest.mark.parametrize("fixture", ["m1a.json", "m2a.json", "m2b_demo.json"])
def test_historical_config_and_checkpoint_without_tile_fields(fixture, tmp_path):
    config = WorldConfig.model_validate_json(
        Path("tests/fixtures", fixture).read_text(encoding="utf-8")
    )
    path = tmp_path / "old.db"
    with Store(path, config) as store:
        old = asdict(store.state())
        for room in old["rooms"].values():
            room.pop("grid")
        for actor in old["inhabitants"].values():
            actor.pop("position")
        store.connection.execute("UPDATE checkpoint SET state=?", (json.dumps(old),))
    with Store(path) as store:
        assert asdict(store.state()) == asdict(config.world())


def test_exact_detour_and_unreachable_exit():
    grid = Grid(3, 3, [Position(1, 1)], {"plein": Position(2, 1)})
    assert tiles.path(grid, Position(0, 1), Position(2, 1)) == [
        Position(0, 0),
        Position(1, 0),
        Position(2, 0),
        Position(2, 1),
    ]
    grid.blocked.extend([Position(0, 0), Position(0, 2)])
    assert tiles.path(grid, Position(0, 1), Position(2, 1)) is None
    assert tiles.path(grid, Position(1, 1), Position(2, 1)) is None


def test_exit_path_excludes_crossing_and_ignores_live_occupancy(tiled_config):
    world = tiled_config.world()
    actor = world.inhabitants["mira"]
    grid = world.rooms[actor.room].grid
    route = tiles.exit_path(world, actor.id, "noord_woonkamer")
    world.inhabitants["sam"].position = route[0]
    assert tiles.exit_path(world, actor.id, "noord_woonkamer") == route
    assert route[-1] == grid.doorways["noord_woonkamer"]
    actor.position = route[-1]
    assert tiles.exit_path(world, actor.id, "noord_woonkamer") == []


def test_tick_by_tick_detour_crossing_needs_and_goal(walk_config):
    world = walk_config.world()
    actor = start_walk(world, goal=True)
    events = []
    expected = [Position(0, 0), Position(1, 0), Position(2, 0), Position(2, 1), Position(0, 1)]
    for tick, position in enumerate(expected, 1):
        apply(world, "sam", f"wait:{tick}", '{"kind":"wait"}')
        _, emitted = prepare(world)
        events.extend(emitted)
        assert world.tick == tick
        assert actor.position == position
        assert actor.room == ("atelier" if tick < 5 else "plein")
        assert actor.energy == 80 - tick * 2
        assert actor.hunger == 20 + tick
        assert actor.leisure == 70 - tick
        assert actor.goal.status == ("active" if tick < 5 else "completed")
        assert_tiles(world)
    assert actor.activity is None
    assert sum(e.kind == "completed" and e.action == "move" for e in events) == 1
    assert sum(e.kind == "movement_step" for e in events) == 4


def test_unobstructed_walk_replaces_legacy_travel_duration(walk_config):
    world = walk_config.world()
    world.rooms["atelier"].grid.blocked = []
    world.rooms["atelier"].travel["plein"] = 100
    world.rules.move_ticks = 99
    actor = start_walk(world)
    world.inhabitants["sam"].activity = Activity("sleep", "sleep", 20)
    _, events = prepare(world)
    assert world.tick == 3 and actor.room == "plein" and actor.position == Position(0, 1)
    assert [(e.tick, e.kind) for e in events if e.action == "move"] == [
        (1, "movement_step"),
        (2, "movement_step"),
        (3, "completed"),
    ]


def test_unreachable_exit_rejects_without_starting_walk(walk_config):
    world = walk_config.world()
    world.rooms["atelier"].grid.blocked.extend([Position(0, 0), Position(0, 2)])
    assert "plein" not in observe(world, "mira").destinations
    outcome, _ = apply(world, "mira", "bad", '{"kind":"move","target":"plein"}')
    assert not outcome.accepted
    assert world.inhabitants["mira"].activity.kind == "wait"


def test_legacy_contested_entry_sorted_order_and_three_block_limit(legacy_walk_config):
    world = legacy_walk_config.world()
    world.rooms["autre"] = Room(
        "autre",
        "Other",
        True,
        [],
        ["plein"],
        0,
        grid=Grid(1, 1, doorways={"plein": Position(0, 0)}),
    )
    world.rooms["plein"].neighbors.append("autre")
    world.rooms["plein"].grid.doorways["autre"] = Position(0, 1)
    mira, sam = world.inhabitants["mira"], world.inhabitants["sam"]
    mira.position = Position(2, 1)
    sam.room, sam.position = "autre", Position(0, 0)
    start_walk(world)
    assert apply(world, "sam", "sam-walk", '{"kind":"move","target":"plein"}')[0].accepted
    _, events = prepare(world)
    assert world.tick == 1
    assert (mira.room, mira.position) == ("plein", Position(0, 1))
    assert sam.room == "autre" and sam.activity.blocked_attempts == 1
    assert mira.energy == 78 and sam.energy == 79
    # Keep the winner in the doorway while the other retries without model calls.
    mira.activity = Activity("rest", "sleep", 9)
    _, later = prepare(world)
    events.extend(later)
    assert world.tick == 3 and sam.activity is None
    assert sam.room == "autre" and sam.energy == 77 and sam.hunger == 23
    assert [(e.tick, e.kind) for e in events if e.actor == "sam"] == [
        (1, "movement_wait"),
        (2, "movement_wait"),
        (3, "movement_failed"),
    ]
    assert_tiles(world)


def test_legacy_progress_resets_consecutive_blocks(legacy_walk_config):
    world = legacy_walk_config.world()
    actor = start_walk(world)
    blocker = world.inhabitants["sam"]
    blocker.room, blocker.position = "atelier", Position(0, 0)
    for i in range(2):
        blocker.activity = Activity(f"wait:{i}", "wait", world.tick + 1)
        prepare(world)
    assert actor.activity.blocked_attempts == 2 and actor.energy == 78
    blocker.position = Position(2, 2)
    blocker.activity = Activity("wait:2", "wait", 3)
    prepare(world)
    assert actor.position == Position(0, 0) and actor.activity.blocked_attempts == 0
    assert actor.energy == 76  # two blocked ticks, then one successful step


def test_permission_rechecked_only_at_crossing_and_visit_not_completed(walk_config):
    world = walk_config.world()
    actor = start_walk(world, goal=True)
    destination = world.rooms["plein"]
    destination.public, destination.allowed = False, ["sam"]
    world.inhabitants["sam"].activity = Activity("sleep", "sleep", 20)
    _, events = prepare(world)
    assert world.tick == 5
    assert actor.room == "atelier" and actor.position == Position(2, 1)
    assert actor.energy == 71  # five elapsed ticks, four successful steps
    assert actor.goal.status == "blocked"
    failed = [e for e in events if e.kind == "movement_failed"]
    assert len(failed) == 1 and failed[0].recipients == ("mira",)
    assert not any(e.action == "move" and e.kind == "completed" for e in events)


def test_provider_called_once_until_walk_arrives(walk_config, tmp_path):
    class Scripted:
        calls = []

        def decide(self, observation):
            self.calls.append((observation.actor, observation.tick))
            return (
                '{"kind":"move","target":"plein"}'
                if observation.actor == "mira" and observation.tick == 0
                else '{"kind":"wait"}'
            )

    provider = Scripted()
    with Store(tmp_path / "walk.db", walk_config) as store:
        for _ in range(7):
            store.step(provider)
            assert_tiles(store.state())
        assert [tick for actor, tick in provider.calls if actor == "mira"] == [0, 5]
        assert Counter(actor for actor, _ in provider.calls) == {"mira": 2, "sam": 5}
        assert store.state().inhabitants["mira"].room == "plein"


def test_invitation_expires_at_its_due_tick_during_walk(walk_config, tmp_path):
    raw = walk_config.model_dump()
    raw["rules"]["wait_ticks"] = 8
    raw["inhabitants"].append(
        {"id": "lot", "name": "Lot", "home": "plein", "room": "plein", "position": {"x": 2, "y": 0}}
    )
    config = WorldConfig.model_validate(raw)

    class Scripted:
        def decide(self, o):
            if o.actor == "mira" and o.tick == 0:
                return '{"kind":"move","target":"plein"}'
            if o.actor == "sam" and o.tick == 0:
                return '{"kind":"invite","target":"lot"}'
            return '{"kind":"wait"}'

    with Store(tmp_path / "invitation.db", config) as store:
        for _ in range(5):
            store.step(Scripted())
        expired = [e for e in store.events() if e["kind"] == "conversation_expired"]
        assert len(expired) == 1 and expired[0]["tick"] == 4
        assert store.state().tick == 5


def test_private_interior_absent_from_choices_input_and_failure(walk_config):
    from jerba.adapters.providers.ollama import OllamaSettings, action_schema, build_messages

    world = walk_config.world()
    private = world.rooms["plein"]
    private.public, private.allowed, private.name = False, ["sam"], "SECRET_INTERIOR"
    world.inhabitants["sam"].name = "SECRET_OCCUPANT"
    world.inhabitants["sam"].private_note = "SECRET_NOTE"
    private.grid.blocked = [Position(1, 1)]
    o = observe(world, "mira")
    assert "plein" not in o.destinations and "plein" not in dict(o.routes)
    payload = (
        json.dumps(asdict(o))
        + json.dumps(build_messages(o, OllamaSettings()))
        + json.dumps(action_schema(o))
    )
    assert "SECRET" not in payload and "blocked" not in payload and "doorways" not in payload
    outcome, events = apply(world, "mira", "guess", '{"kind":"move","target":"plein"}')
    feedback = json.dumps(asdict(outcome)) + json.dumps([asdict(e) for e in events])
    assert not outcome.accepted and "SECRET" not in feedback and "plein" not in feedback


@pytest.fixture
def recovery_config(walk_config):
    raw = walk_config.model_dump()
    raw["rules"].update(wait_ticks=2, sleep_ticks=3, leisure_ticks=4)
    raw["inhabitants"].append(
        {
            "id": "rae",
            "name": "Rae (fictional)",
            "home": "plein",
            "room": "plein",
            "position": {"x": 2, "y": 0},
            "hobbies": ["read"],
        }
    )
    return WorldConfig.model_validate(raw)


RECOVERY_REQUESTS = [
    ("decision:0", "mira", '{"kind":"move","target":"plein"}'),
    ("decision:1", "rae", '{"kind":"leisure","hobby":"read"}'),
    ("decision:2", "sam", '{"kind":"wait"}'),
    ("decision:3", "sam", '{"kind":"sleep"}'),  # tick 2, halfway through
    ("decision:4", "rae", '{"kind":"wait"}'),  # tick 4, waiting at exit
    ("decision:5", "sam", '{"kind":"wait"}'),  # tick 5, crossing
]


@pytest.mark.parametrize("boundary", ["before_commit", "after_commit"])
@pytest.mark.parametrize("request_index", [3, 4, 5], ids=["midwalk", "at-exit", "crossing"])
def test_hard_exit_walk_recovery_duplicate_and_replay(
    recovery_config, tmp_path, boundary, request_index
):
    snapshots = []
    with Store(tmp_path / "control.db", recovery_config) as control:
        for request in RECOVERY_REQUESTS:
            assert control.submit(*request).accepted
            snapshots.append((asdict(control.state()), control.events()))
        expected, events = snapshots[-1]
        assert expected["inhabitants"]["rae"]["leisure"] == 99
        assert expected["inhabitants"]["sam"]["energy"] == 100
        assert expected["inhabitants"]["mira"]["energy"] == 70
        decisions = control.recorded_decisions()
        assert [s[0]["tick"] for s in snapshots] == [0, 0, 0, 2, 4, 5]
        halfway = snapshots[3][0]["inhabitants"]["mira"]
        assert halfway["position"] == {"x": 1, "y": 0}
        assert halfway["activity"]["target"] == "plein"
        assert halfway["activity"]["end_tick"] == 3
    path = tmp_path / "crash.db"
    with Store(path, recovery_config) as store:
        for request in RECOVERY_REQUESTS[:request_index]:
            store.submit(*request)
    script = """
import os, sys
from pathlib import Path
from jerba.adapters.sqlite.store import Store
def crash(point):
    if point == sys.argv[2]:
        os._exit(73)
with Store(Path(sys.argv[1])) as store:
    store.submit(sys.argv[3], sys.argv[4], sys.argv[5], fault=crash)
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(path), boundary, *RECOVERY_REQUESTS[request_index]],
        env=dict(os.environ, PYTHONPATH=str(Path("src").resolve())),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 73, result.stderr
    with Store(path) as recovered:
        committed = request_index if boundary == "after_commit" else request_index - 1
        assert (asdict(recovered.state()), recovered.events()) == snapshots[committed]
        request = RECOVERY_REQUESTS[request_index]
        outcome = recovered.submit(*request)
        snapshot = asdict(recovered.state()), recovered.events()
        assert recovered.submit(*request) == outcome
        assert (asdict(recovered.state()), recovered.events()) == snapshot
        for request in RECOVERY_REQUESTS[request_index + 1 :]:
            recovered.submit(*request)
        assert asdict(recovered.state()) == expected
        assert recovered.events() == events
        assert (
            sum(e["action"] == "move" and e["kind"] == "completed" for e in recovered.events()) == 1
        )
        assert_tiles(recovered.state())
        assert recovered.submit(*RECOVERY_REQUESTS[-1]).accepted
        assert recovered.events() == events
    with Store(tmp_path / "replay.db", recovery_config) as replay:
        for request in decisions:
            replay.submit(*request)
        assert asdict(replay.state()) == expected
        assert replay.events() == events


def test_legacy_block_retry_counter_survives_restart(legacy_walk_config, tmp_path):
    raw = legacy_walk_config.model_dump()
    raw["inhabitants"][0]["position"] = {"x": 2, "y": 1}
    raw["inhabitants"][1]["position"] = {"x": 0, "y": 1}
    raw["rules"]["wait_ticks"] = 2
    config = WorldConfig.model_validate(raw)
    path = tmp_path / "blocked.db"
    with Store(path, config) as store:
        store.submit("decision:0", "mira", '{"kind":"move","target":"plein"}')
        store.submit("decision:1", "sam", '{"kind":"wait"}')
        store.submit("decision:2", "sam", '{"kind":"wait"}')
        assert store.state().tick == 2
        assert store.state().inhabitants["mira"].activity.blocked_attempts == 2
    with Store(path) as store:
        assert store.state().inhabitants["mira"].activity.blocked_attempts == 2
        store.submit("decision:3", "mira", '{"kind":"wait"}')
        assert store.state().tick == 3
        assert store.state().inhabitants["mira"].room == "atelier"
        failures = [e for e in store.events() if e["kind"] == "movement_failed"]
        assert len(failures) == 1


def test_cli_shows_coordinates_and_terminal_movement(recovery_config, tmp_path, capsys):
    from jerba.cli.app import main, status

    path = tmp_path / "terminal.db"
    with Store(path, recovery_config) as store:
        for request in RECOVERY_REQUESTS:
            store.submit(*request)
        text = status(store)
        assert "M2c ADMIN" in text and "Mira: plein (0,1)" in text
        assert "Beweging: completed op tick 5" in text
    assert main(["--db", str(path), "run", "--steps", "2", "--delay", "0"]) == 0
    output = capsys.readouterr().out
    assert "mira: plein (0,1)" in output


def test_m2c_1000_mock_decisions_and_recorded_replay(tiled_config, tmp_path):
    with Store(tmp_path / "mock.db", tiled_config) as store:
        for _ in range(1000):
            store.step(MockProvider())
            assert_tiles(store.state())
        expected, events = asdict(store.state()), store.events()
        decisions = store.recorded_decisions()
        assert any(e["action"] == "move" and e["kind"] == "completed" for e in events)
        assert store.state().works
    with Store(tmp_path / "replay.db", tiled_config) as replay:
        for request in decisions:
            replay.submit(*request)
        assert asdict(replay.state()) == expected
        assert replay.events() == events


def test_walk_passes_through_actor_and_occupied_doorway(walk_config):
    world = walk_config.world()
    actor = start_walk(world)
    other = world.inhabitants["sam"]
    other.room, other.position = "atelier", Position(0, 0)
    other.activity = Activity("stay", "sleep", 20)
    # Make the next decision boundary observable without waking the occupant.
    from copy import deepcopy

    first = deepcopy(world)
    first.inhabitants["sam"].activity.end_tick = 1
    _, first_events = prepare(first)
    assert first.inhabitants["mira"].position == first.inhabitants["sam"].position
    assert first.inhabitants["mira"].activity.blocked_attempts == 0
    assert any(e.kind == "movement_step" for e in first_events)
    # An occupant waiting at the paired entry also cannot prevent arrival.
    other.room, other.position = "plein", Position(0, 1)
    _, events = prepare(world)
    assert world.tick == 5
    assert actor.room == other.room and actor.position == other.position
    assert actor.energy == 70 and actor.activity is None
    assert not any(e.kind in {"movement_wait", "movement_failed"} for e in events)
    assert_tiles(world)


def test_simultaneous_doorway_arrivals_share_tile(walk_config):
    world = walk_config.world()
    world.rooms["autre"] = Room(
        "autre",
        "Other",
        True,
        [],
        ["plein"],
        0,
        grid=Grid(1, 1, doorways={"plein": Position(0, 0)}),
    )
    world.rooms["plein"].neighbors.append("autre")
    world.rooms["plein"].grid.doorways["autre"] = Position(0, 1)
    mira, sam = world.inhabitants["mira"], world.inhabitants["sam"]
    mira.position = Position(2, 1)
    sam.room, sam.position = "autre", Position(0, 0)
    start_walk(world)
    assert apply(world, "sam", "sam-walk", '{"kind":"move","target":"plein"}')[0].accepted
    _, events = prepare(world)
    assert world.tick == 1
    assert mira.position == sam.position == Position(0, 1)
    assert mira.room == sam.room == "plein"
    assert [e.kind for e in events if e.action == "move"] == ["completed", "completed"]
    assert mira.energy == sam.energy == 78


def test_pass_through_config_allows_shared_start(walk_config):
    raw = walk_config.model_dump()
    raw["inhabitants"][1].update(room="atelier", position={"x": 0, "y": 1})
    assert_tiles(WorldConfig.model_validate(raw).world())
    raw["rules_version"] = M2C_VERSION
    with pytest.raises(ValidationError, match="Duplicate starting occupancy"):
        WorldConfig.model_validate(raw)


def test_legacy_rules_replay_without_explicit_version(legacy_walk_config, tmp_path):
    raw = legacy_walk_config.model_dump()
    raw.pop("rules_version")
    raw["inhabitants"][0]["position"] = {"x": 2, "y": 1}
    raw["inhabitants"][1]["position"] = {"x": 0, "y": 1}
    config = WorldConfig.model_validate(raw)
    assert config.world().rules_version == M2C_VERSION
    assert tiles.blocking(config.world())
    with Store(tmp_path / "legacy.db", config) as store:
        store.submit("decision:0", "mira", '{"kind":"move","target":"plein"}')
        store.submit("decision:1", "sam", '{"kind":"sleep"}')
        store.submit("decision:2", "mira", '{"kind":"wait"}')
        expected, events = asdict(store.state()), store.events()
        requests = store.recorded_decisions()
        # Older metadata has no rules_version field at all.
        store.connection.execute(
            "UPDATE metadata SET value=? WHERE key='initial_config'", (json.dumps(raw),)
        )
    with Store(tmp_path / "legacy.db", config) as reopened:
        assert asdict(reopened.state()) == expected
        assert any(e["kind"] == "movement_failed" for e in events)
    with Store(tmp_path / "legacy-replay.db", WorldConfig.model_validate(raw)) as replay:
        for request in requests:
            replay.submit(*request)
        assert asdict(replay.state()) == expected
        assert replay.events() == events
