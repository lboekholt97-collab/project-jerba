import json
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path

import pytest
from pydantic import ValidationError

from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.sqlite.store import Store
from jerba.domain.world import can_enter
from jerba.engine.actions import Action
from jerba.engine.configuration import WorldConfig
from jerba.engine.observations import observe
from jerba.engine.simulation import apply, legal, prepare


@pytest.fixture
def config():
    return WorldConfig.model_validate_json(
        Path("tests/fixtures/m1a.json").read_text(encoding="utf-8")
    )


def assert_invariants(world):
    assert world.tick >= 0
    assert all(r.food >= 0 for r in world.rooms.values())
    for actor in world.inhabitants.values():
        assert can_enter(world, actor.id, actor.room)
        assert 0 <= actor.hunger <= 100
        assert 0 <= actor.energy <= 100
        if actor.activity:
            assert actor.activity.end_tick > world.tick
            if actor.activity.kind == "move":
                assert can_enter(world, actor.id, actor.activity.target)


def test_1000_decisions_replay_and_restart_are_identical(config, tmp_path):
    provider = MockProvider()
    with Store(tmp_path / "original.db", config) as original:
        for _ in range(1000):
            result = original.step(provider)
            assert result.accepted
            assert_invariants(original.state())
        expected = asdict(original.state())
        events = original.events()
        decisions = original.recorded_decisions()
        assert len(decisions) == 1000
        assert {e["action"] for e in events} == {"wait", "move", "eat", "sleep"}
        assert all(a.decisions > 100 for a in original.state().inhabitants.values())
        eaten = sum(e["kind"] == "started" and e["action"] == "eat" for e in events)
        assert sum(r.food for r in original.state().rooms.values()) == 28 - eaten
    with Store(tmp_path / "replay.db", config) as replay:
        for action_id, actor, proposal in decisions:
            replay.submit(action_id, actor, proposal)
        assert asdict(replay.state()) == expected
        assert replay.events() == events
    path = tmp_path / "restart.db"
    with Store(path, config) as resumed:
        for _ in range(317):
            resumed.step(provider)
        paused = asdict(resumed.state())
    with Store(path) as resumed:
        assert asdict(resumed.state()) == paused
        for _ in range(683):
            resumed.step(provider)
        assert asdict(resumed.state()) == expected
        assert resumed.events() == events


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        "{}",
        "[]",
        '{"kind":"shell","target":"secrets"}',
        '{"kind":"wait","actor":"sam"}',
        '{"kind":"wait","target":"sam_home"}',
        '{"kind":"move"}',
        '{"kind":"move","target":"sam_home"}',
        '{"kind":"move","target":"does_not_exist"}',
        '{"kind":"sleep"}',
        '{"kind":"eat","quantity":-1}',
        '{"kind":"move","target":42}',
        "x" * 4097,
    ],
)
def test_invalid_proposals_fallback_without_private_details(config, raw):
    world = config.world()
    initial = deepcopy(world)
    result, events = apply(world, "mira", "attempt", raw)
    assert not result.accepted
    assert result.message == "Actie niet beschikbaar; wachten."
    assert world.inhabitants["mira"].activity.kind == "wait"
    assert world.rooms == initial.rooms
    assert world.inhabitants["sam"] == initial.inhabitants["sam"]
    assert events[0].kind == "rejected"
    rendered = json.dumps(asdict(result)) + json.dumps([asdict(e) for e in events])
    assert "sam_home" not in rendered
    assert "does_not_exist" not in rendered


def test_last_food_unit_cannot_be_consumed_twice(config):
    world = config.world()
    world.inhabitants["sam"].room = "square"
    world.rooms["square"].food = 1
    first, _ = apply(world, "mira", "first", '{"kind":"eat"}')
    second, _ = apply(world, "sam", "second", '{"kind":"eat"}')
    assert first.accepted and not second.accepted
    assert world.rooms["square"].food == 0
    assert world.inhabitants["mira"].hunger == 40
    actor, events = prepare(world)
    assert world.tick == 1 and actor == "sam"
    apply(world, "sam", "third", '{"kind":"wait"}')
    prepare(world)
    assert world.tick == 2
    assert world.inhabitants["mira"].hunger == 7
    assert world.rooms["square"].food == 0


def test_private_state_is_absent_and_observations_are_detached(config):
    world = config.world()
    sam = world.inhabitants["sam"]
    sam.name = "PRIVATE_NAME_SENTINEL"
    sam.private_note = "PRIVATE_NOTE_SENTINEL"
    world.rooms["sam_home"].name = "PRIVATE_ROOM_SENTINEL"
    world.rooms["sam_home"].food = 98123
    observed = observe(world, "mira")
    rendered = json.dumps(asdict(observed))
    for hidden in ("sam_home", "PRIVATE_", "98123"):
        assert hidden not in rendered
    assert observe(world, "sam").private_note == "PRIVATE_NOTE_SENTINEL"
    sam.room = "square"
    assert "PRIVATE_NAME_SENTINEL" in observe(world, "mira").present
    assert "PRIVATE_NOTE_SENTINEL" not in json.dumps(asdict(observe(world, "mira")))
    assert "PRIVATE_NAME_SENTINEL" not in observed.present


def test_busy_actor_and_nonadjacent_room_cannot_be_used(config):
    world = config.world()
    world.inhabitants["mira"].room = "mira_home"
    world.rooms["sam_home"].allowed.append("mira")
    assert not legal(world, "mira", Action(kind="move", target="sam_home"))
    apply(world, "mira", "sleep", '{"kind":"sleep"}')
    assert not legal(world, "mira", Action(kind="wait"))
    with pytest.raises(ValueError, match="not ready"):
        apply(world, "mira", "another", '{"kind":"eat"}')


def test_sleep_and_movement_effects_happen_at_completion(config):
    world = config.world()
    actor = world.inhabitants["mira"]
    world.inhabitants = {"mira": actor}
    actor.room = actor.home
    actor.energy = 20
    apply(world, "mira", "sleep", '{"kind":"sleep"}')
    assert actor.energy == 20
    prepare(world)
    assert world.tick == 8
    assert actor.energy == 75
    assert actor.hunger == 48
    apply(world, "mira", "move", '{"kind":"move","target":"square"}')
    assert actor.room == actor.home
    prepare(world)
    assert world.tick == 10
    assert actor.room == "square"
    assert actor.energy == 73


def test_population_and_rules_are_configurable(config, tmp_path):
    raw = config.model_dump()
    raw["inhabitants"].append(
        {
            "id": "jo",
            "name": "Jo (fictief)",
            "home": "square",
            "room": "square",
        }
    )
    raw["rules"]["wait_ticks"] = 3
    expanded = WorldConfig.model_validate(raw)
    with Store(tmp_path / "three.db", expanded) as store:
        for _ in range(100):
            store.step(MockProvider())
        assert len(store.state().inhabitants) == 3
        assert all(a.decisions > 0 for a in store.state().inhabitants.values())
        assert_invariants(store.state())
    raw["inhabitants"] = [raw["inhabitants"][2]]
    raw["rooms"] = [{"id": "square", "name": "Plein", "public": True, "neighbors": []}]
    single = WorldConfig.model_validate(raw).world()
    for i in range(10):
        actor, _ = prepare(single)
        apply(single, actor, str(i), '{"kind":"wait"}')
    assert single.tick == 27


@pytest.mark.parametrize(
    "mutation",
    [
        lambda c: c.update(fictional=False),
        lambda c: c["rooms"][0].update(food=-1),
        lambda c: c["rooms"][0].update(food=True),
        lambda c: c["rules"].update(sleep_ticks=0),
        lambda c: c["inhabitants"][0].update(room="sam_home"),
        lambda c: c["inhabitants"].append(c["inhabitants"][0]),
        lambda c: c["rooms"][0].update(neighbors=["missing"]),
        lambda c: c["rooms"][0].update(allowed=["unknown"]),
        lambda c: c["inhabitants"].clear(),
    ],
)
def test_invalid_configuration_rejected(config, mutation):
    raw = config.model_dump()
    mutation(raw)
    with pytest.raises(ValidationError):
        WorldConfig.model_validate(raw)


def test_provider_failure_has_one_call_and_no_error_leak(config, tmp_path):
    class BrokenProvider:
        calls = 0

        def decide(self, observation):
            self.calls += 1
            raise TimeoutError("PRIVATE_PROVIDER_SENTINEL")

    provider = BrokenProvider()
    with Store(tmp_path / "failure.db", config) as store:
        result = store.step(provider)
        assert provider.calls == 1
        assert not result.accepted and result.action == "wait"
        assert "PRIVATE_PROVIDER_SENTINEL" not in json.dumps(asdict(result))
        assert "PRIVATE_PROVIDER_SENTINEL" not in json.dumps(store.events())
