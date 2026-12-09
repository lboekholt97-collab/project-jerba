import json
import os
import subprocess
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import pytest

from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.providers.ollama import OllamaSettings, action_schema, build_messages
from jerba.adapters.sqlite.store import Store
from jerba.domain import items, routes
from jerba.domain.world import can_enter
from jerba.engine.configuration import WorldConfig
from jerba.engine.observations import observe
from jerba.engine.simulation import apply, prepare


@pytest.fixture
def config():
    return WorldConfig.model_validate_json(
        Path("tests/fixtures/m2a.json").read_text(encoding="utf-8")
    )


def act(world, actor, kind, **fields):
    world.inhabitants[actor].activity = None
    return apply(world, actor, f"decision:{world.decisions}", json.dumps({"kind": kind, **fields}))


def units(world):
    held = Counter()
    for actor in world.inhabitants.values():
        held.update(actor.inventory)
    for container in world.containers.values():
        held.update(container.items)
    return held


def assert_invariants(world):
    for actor in world.inhabitants.values():
        assert can_enter(world, actor.id, actor.room)
        assert all(n > 0 for n in actor.inventory.values())
        assert items.total(actor.inventory) <= world.rules.inventory_limit
    for container in world.containers.values():
        assert all(n > 0 for n in container.items.values())
        assert items.total(container.items) <= container.capacity


def test_1000_mock_decisions_conserve_items_and_replay_identically(config, tmp_path):
    no_supply = config.model_copy(deep=True)
    for container in no_supply.containers:
        container.restock = None
    initial = units(no_supply.world())
    with Store(tmp_path / "run.db", no_supply) as store:
        for _ in range(1000):
            assert store.step(MockProvider()).accepted
            world = store.state()
            assert_invariants(world)
            eaten = Counter(
                d.get("item")
                for d in map(json.loads, (p for _, _, p in store.recorded_decisions()))
                if d["kind"] == "eat"
            )
            assert units(world) == initial - eaten
        events, decisions, expected = store.events(), store.recorded_decisions(), store.state()
    kinds = {json.loads(p)["kind"] for _, _, p in decisions}
    assert {"take", "put", "eat", "move", "sleep", "say"} <= kinds
    with Store(tmp_path / "replay.db", no_supply) as replay:
        for action_id, actor, proposal in decisions:
            replay.submit(action_id, actor, proposal)
        assert asdict(replay.state()) == asdict(expected)
        assert replay.events() == events


def test_mock_run_with_supply_never_reaches_full_hunger(config):
    world, provider = config.world(), MockProvider()
    for i in range(1500):
        actor, _ = prepare(world)
        observation = observe(world, actor)
        assert observation.hunger < 100
        apply(world, actor, f"decision:{i}", provider.decide(observation))
    assert world.tick > 1000


def test_take_put_and_eat_move_units_and_eat_relief_comes_from_the_item(config):
    world = config.world()
    world.inhabitants["sam"].room = "noord_keuken"
    outcome, _ = act(world, "sam", "take", target="noord_koelkast", item="brood", quantity=2)
    assert outcome.accepted and outcome.action == "take"
    assert world.inhabitants["sam"].inventory == {"brood": 2}
    assert world.containers["noord_koelkast"].items == {"brood": 1, "appel": 3}
    outcome, _ = act(world, "sam", "put", target="noord_koelkast", item="brood", quantity=1)
    assert outcome.accepted and world.containers["noord_koelkast"].items["brood"] == 2
    world.inhabitants["sam"].hunger = 50
    outcome, _ = act(world, "sam", "eat", item="brood")
    assert outcome.accepted and world.inhabitants["sam"].inventory == {}
    assert world.inhabitants["sam"].activity.target == "brood"
    for other in ("lot", "mira"):
        world.inhabitants[other].activity = None
        act(world, other, "wait")
        world.inhabitants[other].activity.end_tick = 99
    prepare(world)
    assert world.inhabitants["sam"].hunger == 50 + 2 - 35


@pytest.mark.parametrize(
    ("actor", "kind", "fields", "setup"),
    [
        ("lot", "take", {"target": "noord_koelkast", "item": "brood", "quantity": 1}, "kitchen"),
        ("sam", "take", {"target": "mira_lade", "item": "schrift", "quantity": 1}, "bedroom"),
        ("sam", "take", {"target": "noord_koelkast", "item": "brood", "quantity": 1}, "full"),
        ("sam", "take", {"target": "winkel_schap", "item": "brood", "quantity": 1}, "kitchen"),
        ("sam", "put", {"target": "noord_koelkast", "item": "soep", "quantity": 1}, "kitchen"),
        ("mira", "eat", {"item": "appel"}, "not_hungry"),
        ("mira", "eat", {}, "hungry"),
        ("mira", "eat", {"item": "schrift"}, "hungry"),
    ],
)
def test_illegal_item_actions_become_a_wait_without_effects(config, actor, kind, fields, setup):
    world = config.world()
    if setup == "kitchen":
        world.inhabitants[actor].room = "noord_keuken"
    elif setup == "bedroom":
        world.inhabitants[actor].room = "noord_slaapkamer"
    elif setup == "full":
        world.inhabitants[actor].room = "noord_keuken"
        world.inhabitants[actor].inventory = {"appel": 5}
    elif setup == "hungry":
        world.inhabitants[actor].hunger = 80
        world.inhabitants[actor].inventory = {"appel": 1, "schrift": 1}
    before = units(world)
    outcome, events = act(world, actor, kind, **fields)
    assert not outcome.accepted and outcome.action == "wait"
    assert units(world) == before
    assert [e.kind for e in events] == ["rejected", "started"]


def test_m1_world_rejects_item_actions(tmp_path):
    world = WorldConfig.model_validate_json(
        Path("tests/fixtures/m1b2.json").read_text(encoding="utf-8")
    ).world()
    assert not act(world, "mira", "take", target="square", item="brood", quantity=1)[0].accepted
    assert not act(world, "mira", "eat", item="brood")[0].accepted
    assert act(world, "mira", "eat")[0].accepted


def test_travel_time_per_edge_and_moving_costs_extra_energy(config):
    world = config.world()
    act(world, "mira", "move", target="winkel")
    assert world.inhabitants["mira"].activity.end_tick == 2  # plein <-> winkel
    act(world, "lot", "move", target="zuid_woonkamer")
    assert world.inhabitants["lot"].activity.end_tick == 3
    world.inhabitants["sam"].activity = None
    act(world, "sam", "wait")
    world.inhabitants["sam"].activity.end_tick = 2
    prepare(world)
    assert world.inhabitants["mira"].energy == 80 - 2 * 2
    assert world.inhabitants["sam"].energy == 70 - 2


def test_routes_stay_inside_permitted_rooms(config):
    world = config.world()
    lot = routes.first_steps(world, "lot")
    assert "noord_keuken" not in lot and lot["zuid_keuken"] == "zuid_woonkamer"
    mira = routes.first_steps(world, "mira")
    assert mira["noord_slaapkamer"] == "noord_woonkamer" and "zuid_keuken" not in mira
    world.inhabitants["sam"].room = "noord_keuken"
    assert routes.first_steps(world, "sam")["winkel"] == "noord_woonkamer"


def test_goals_may_target_any_known_room_but_not_private_ones(config):
    world = config.world()
    assert act(
        world,
        "mira",
        "move",
        target="noord_woonkamer",
        goal={"kind": "rest", "target": "noord_slaapkamer"},
    )[0].accepted
    assert not act(world, "lot", "wait", goal={"kind": "visit", "target": "noord_keuken"})[
        0
    ].accepted


def test_observation_hides_contents_without_access(config):
    world = config.world()
    world.inhabitants["sam"].room = "noord_slaapkamer"
    world.containers["mira_lade"].items["appel"] = 1
    view = observe(world, "sam")
    (lade,) = view.containers
    assert lade.id == "mira_lade" and not lade.accessible
    assert lade.items == () and lade.space == 0
    own = observe(world, "mira")
    assert own.containers == ()  # mira is on the square
    world.inhabitants["mira"].room = "noord_slaapkamer"
    (mine,) = observe(world, "mira").containers
    assert mine.accessible and {v.item for v in mine.items} == {"schrift", "appel"}


def test_prompts_never_contain_inaccessible_contents(config, tmp_path):
    sentinel = "schrift"  # only ever inside Mira's personal drawer
    settings = OllamaSettings()
    with Store(tmp_path / "privacy.db", config) as store:
        for _ in range(600):
            world = store.state()
            actor, _ = prepare(world)
            observation = observe(world, actor)
            if actor != "mira":
                messages, _ = build_messages(observation, settings)
                text = json.dumps(messages, ensure_ascii=False)
                text += json.dumps(action_schema(observation))
                assert sentinel not in text
            for c in observation.containers:
                if not c.accessible:
                    assert c.items == () and c.space == 0
            store.step(MockProvider())


def test_m2a_schema_offers_only_possible_item_actions(config):
    world = config.world()
    world.inhabitants["sam"].room = "noord_keuken"
    world.inhabitants["sam"].hunger = 20
    world.inhabitants["sam"].inventory = {"appel": 1}
    branches = action_schema(observe(world, "sam"))["anyOf"]
    kinds = [b["properties"]["kind"]["enum"][0] for b in branches]
    assert "eat" not in kinds  # below the eating threshold
    take = next(b for b in branches if b["properties"]["kind"]["enum"] == ["take"])
    assert take["properties"]["target"]["enum"] == ["noord_koelkast"]
    assert take["properties"]["quantity"]["maximum"] == 3
    world.inhabitants["sam"].hunger = 40
    branches = action_schema(observe(world, "sam"))["anyOf"]
    eat = next(b for b in branches if b["properties"]["kind"]["enum"] == ["eat"])
    assert eat["properties"]["item"]["enum"] == ["appel"]


@pytest.mark.parametrize("boundary", ["before_commit", "after_commit"])
def test_crash_during_take_never_moves_units_twice(config, tmp_path, boundary):
    path = tmp_path / "crash.db"
    with Store(path, config) as store:
        store.submit("decision:0", "lot", '{"kind":"wait"}')
        store.submit("decision:1", "mira", '{"kind":"wait"}')
    take = '{"kind":"take","target":"noord_koelkast","item":"brood","quantity":2}'
    script = f"""
import os, sys
from pathlib import Path
from jerba.adapters.sqlite.store import Store
def crash(point):
    if point == sys.argv[2]:
        os._exit(73)
with Store(Path(sys.argv[1])) as store:
    store.submit('decision:2', 'sam', {take!r}, fault=crash)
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
    with Store(path) as store:
        moved = boundary == "after_commit"
        assert store.state().containers["noord_koelkast"].items["brood"] == (1 if moved else 3)
        store.submit("decision:2", "sam", take)
        world = store.state()
        assert world.containers["noord_koelkast"].items["brood"] == 1
        assert world.inhabitants["sam"].inventory == {"brood": 2}


def test_someone_leaving_is_not_present_and_witnesses_nothing(config):
    world = config.world()
    act(world, "mira", "move", target="cafe")
    assert "Mira" not in observe(world, "lot").present
    act(world, "lot", "wait")
    assert not any(m.actor == "lot" for m in world.inhabitants["mira"].memories)
    m1 = WorldConfig.model_validate_json(
        Path("tests/fixtures/m1b2.json").read_text(encoding="utf-8")
    )
    old = m1.world()
    act(old, "mira", "move", target="mira_home")
    assert "Mira" in observe(old, "sam").present  # M1 semantics are unchanged


def test_invitation_reaches_someone_briefly_busy_and_stays_open(config):
    world = config.world()
    world.inhabitants["mira"].hunger = 40
    assert act(world, "mira", "eat", item="appel")[0].accepted
    assert observe(world, "lot").invitees == ("mira",)
    outcome, _ = act(world, "lot", "invite", target="mira")
    assert outcome.accepted
    act(world, "sam", "wait")
    world.inhabitants["sam"].activity.end_tick = 99
    world.inhabitants["lot"].activity.end_tick = 3
    prepare(world)  # mira finishes eating; the invitation is still pending
    (conversation,) = world.conversations.values()
    assert conversation.status == "pending"
    assert act(world, "mira", "accept", conversation_id=conversation.id)[0].accepted


@pytest.mark.parametrize("busy", ["move", "sleep"])
def test_no_invitation_to_someone_leaving_or_asleep(config, busy):
    world = config.world()
    if busy == "move":
        act(world, "mira", "move", target="cafe")
    else:
        world.inhabitants["mira"].room = world.inhabitants["lot"].room = "noord_slaapkamer"
        world.households["noord"] = type(world.households["noord"])(
            "noord", "Noord", ("mira", "sam", "lot")
        )
        act(world, "mira", "sleep")
    assert "mira" not in observe(world, "lot").invitees
    assert not act(world, "lot", "invite", target="mira")[0].accepted


def test_m1_still_refuses_invitations_to_someone_eating():
    world = WorldConfig.model_validate_json(
        Path("tests/fixtures/m1b2.json").read_text(encoding="utf-8")
    ).world()
    act(world, "mira", "eat")
    assert not act(world, "sam", "invite", target="mira")[0].accepted
