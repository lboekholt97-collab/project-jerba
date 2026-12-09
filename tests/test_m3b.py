"""M3b spots (ADR 0012): walking to a place in a room and using it there."""

import json
from dataclasses import asdict, replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.providers.ollama import OllamaSettings, action_schema, build_messages
from jerba.adapters.sqlite.store import Store
from jerba.domain import tiles
from jerba.domain.world import M3B_VERSION, Activity, Position
from jerba.engine.configuration import WorldConfig
from jerba.engine.needs import urgent_action
from jerba.engine.observations import observe
from jerba.engine.simulation import apply, prepare


@pytest.fixture
def raw_config():
    return json.loads(Path("config/worlds/m3b_demo.json").read_text(encoding="utf-8"))


@pytest.fixture
def world(raw_config):
    world = WorldConfig.model_validate(raw_config).world()
    # Keep the others busy so only Mira decides and ticks advance on her activities.
    for other in ("sam", "lot"):
        world.inhabitants[other].activity = Activity("rest", "wait", 10_000)
    return world


def room(raw, room_id):
    return next(r for r in raw["rooms"] if r["id"] == room_id)


def offered(o):
    return {b["properties"]["kind"]["enum"][0] for b in action_schema(o)["anyOf"]}


def test_demo_loads_with_spot_rules(raw_config):
    world = WorldConfig.model_validate(raw_config).world()
    assert world.rules_version == M3B_VERSION and tiles.enabled(world)
    assert not tiles.blocking(world)
    assert world.containers["noord_koelkast"].spot == "koelkast"
    assert world.rooms["noord_slaapkamer"].grid.spots["bed_mira"].uses == ("sleep",)


@pytest.mark.parametrize("problem", ["old_rules", "doorway", "blocked", "container"])
def test_reject_invalid_spots(raw_config, problem):
    if problem == "old_rules":
        raw_config["rules_version"] = "m2c-2"
    elif problem == "doorway":
        room(raw_config, "cafe")["grid"]["spots"]["tafel"]["position"] = {"x": 4, "y": 0}
    elif problem == "blocked":
        room(raw_config, "cafe")["grid"]["spots"]["tafel"]["position"] = {"x": 2, "y": 2}
    else:
        raw_config["containers"][0]["spot"] = "bureau"  # a spot of another room
    with pytest.raises(ValidationError):
        WorldConfig.model_validate(raw_config)


def test_go_walks_one_tile_per_tick_without_decisions(world):
    mira = world.inhabitants["mira"]
    assert mira.position == Position(0, 1)
    raw = '{"kind":"go","target":"kast"}'  # (2,2): around the blocked centre tile
    assert apply(world, "mira", "go", raw)[0].accepted
    positions, events = [], []
    while mira.activity is not None:
        # Sam wakes every tick, so each prepare stops after exactly one tick.
        world.inhabitants["sam"].activity = Activity(f"tick-{world.tick}", "wait", world.tick + 1)
        _, new = prepare(world)
        events += new
        positions.append(mira.position)
    assert positions == [Position(0, 2), Position(1, 2), Position(2, 2)]
    assert world.tick == 3 and world.decisions == 1
    assert [e.kind for e in events if e.actor == "mira"] == [
        "movement_step",
        "movement_step",
        "completed",
    ]
    assert tiles.spot_here(world, "mira") == "kast"
    assert mira.energy < 95
    # Already there, unknown, or in another room: never accepted.
    for target in ("kast", "nergens", "tafel"):
        assert not apply(world, "mira", f"again-{target}", f'{{"kind":"go","target":"{target}"}}')[
            0
        ].accepted
        world.inhabitants["mira"].activity = None


def test_sleep_needs_a_bed_in_a_room_that_has_one(world):
    assert not apply(world, "mira", "off-bed", '{"kind":"sleep"}')[0].accepted
    world.inhabitants["mira"].activity = None
    world.inhabitants["mira"].position = Position(0, 0)
    assert apply(world, "mira", "on-bed", '{"kind":"sleep"}')[0].accepted


def test_container_is_used_from_its_spot_and_food_eaten_at_table(world):
    mira = world.inhabitants["mira"]
    mira.room, mira.position, mira.hunger = "noord_keuken", Position(4, 0), 40
    take = '{"kind":"take","target":"noord_koelkast","item":"brood","quantity":1}'
    assert not apply(world, "mira", "far", take)[0].accepted
    mira.activity, mira.position = None, Position(0, 0)
    assert apply(world, "mira", "near", take)[0].accepted
    mira.activity = None
    assert not apply(world, "mira", "eat-far", '{"kind":"eat","item":"brood"}')[0].accepted
    mira.activity, mira.position = None, Position(1, 3)
    assert apply(world, "mira", "eat-table", '{"kind":"eat","item":"brood"}')[0].accepted
    # The plein has no eating spot, so carried food may be eaten anywhere there.
    mira.activity, mira.room, mira.position = None, "plein", Position(3, 3)
    assert apply(world, "mira", "eat-out", '{"kind":"eat","item":"appel"}')[0].accepted


def test_observation_and_schema_show_only_own_room_spots(world):
    o = observe(world, "mira")
    assert [s.id for s in o.spots] == ["bed_mira", "bed_sam", "kast"]
    assert not any(s.here for s in o.spots)
    lade = next(c for c in o.containers if c.id == "mira_lade")
    assert lade.spot == "kast" and not lade.here
    kinds = offered(o)
    assert "go" in kinds and "sleep" not in kinds and "put" not in kinds
    messages, _ = build_messages(o, OllamaSettings())
    assert "bed_mira" in messages[-1]["content"] and "Keukentafel" not in messages[-1]["content"]
    assert "Use go with a spot id" in messages[0]["content"]
    world.inhabitants["mira"].position = Position(0, 0)
    assert "sleep" in offered(observe(world, "mira"))


def test_m2c_prompt_has_no_spot_fields(world):
    o = replace(observe(world, "mira"), spots=())
    messages, _ = build_messages(o, OllamaSettings())
    assert '"spots"' not in messages[-1]["content"] and '"here"' not in messages[-1]["content"]


def test_urgent_needs_walk_to_the_spot_first(world):
    mira = world.inhabitants["mira"]
    mira.energy = 10
    proposal = json.loads(urgent_action(observe(world, "mira")))
    assert (proposal["kind"], proposal["target"]) == ("go", "bed_mira")
    mira.position = Position(0, 0)
    assert json.loads(urgent_action(observe(world, "mira")))["kind"] == "sleep"


def test_mock_run_uses_spots_and_replays_exactly(raw_config, tmp_path):
    config = WorldConfig.model_validate(raw_config)
    with Store(tmp_path / "mock.db", config) as store:
        for _ in range(300):
            store.step(MockProvider())
        expected, events = asdict(store.state()), store.events()
        decisions = store.recorded_decisions()
    assert not any(e["kind"] == "rejected" for e in events)
    arrivals = [e for e in events if e["action"] == "go" and e["kind"] == "completed"]
    assert len({e["room"] for e in arrivals}) >= 4
    assert any(e["action"] == "sleep" and e["kind"] == "completed" for e in events)
    with Store(tmp_path / "replay.db", config) as replay:
        for request in decisions:
            replay.submit(*request)
        assert asdict(replay.state()) == expected
        assert replay.events() == events


def test_reopen_mid_run_matches_uninterrupted(raw_config, tmp_path):
    config = WorldConfig.model_validate(raw_config)
    with Store(tmp_path / "control.db", config) as control:
        for _ in range(120):
            control.step(MockProvider())
        expected, events = asdict(control.state()), control.events()
    for part in (61, 59):  # 61 stops inside a walk to a spot in this fixture
        with Store(tmp_path / "split.db", config) as store:
            for _ in range(part):
                store.step(MockProvider())
            if part == 61:
                assert any(
                    a.activity and a.activity.kind == "go"
                    for a in store.state().inhabitants.values()
                )
    with Store(tmp_path / "split.db") as reopened:
        assert asdict(reopened.state()) == expected
        assert reopened.events() == events


@pytest.fixture
def buurt():
    return WorldConfig.model_validate_json(Path("config/worlds/buurt.json").read_text("utf-8"))


def test_buurt_map_is_consistent(buurt):
    """Presentation data: rooms cover blocked outdoor tiles and paired doors touch."""
    world = buurt.world()
    outside = world.rooms["buiten"]
    assert world.rules_version == "m3b-2" and outside.map == Position(0, 0)

    def on_map(room_id, tile):
        origin = world.rooms[room_id].map
        return (origin.x + tile.x, origin.y + tile.y)

    footprints = set()
    for room in world.rooms.values():
        if room.id == "buiten":
            continue
        tiles_here = {
            (room.map.x + x, room.map.y + y)
            for x in range(room.grid.width)
            for y in range(room.grid.height)
        }
        assert not tiles_here & footprints, room.id  # buildings never overlap
        footprints |= tiles_here
        for neighbor, door in room.grid.doorways.items():
            (x1, y1) = on_map(room.id, door)
            (x2, y2) = on_map(neighbor, world.rooms[neighbor].grid.doorways[room.id])
            assert abs(x1 - x2) + abs(y1 - y2) == 1, (room.id, neighbor)
    assert footprints <= {(p.x, p.y) for p in outside.grid.blocked}


def test_buurt_shed_stays_private(buurt):
    world = buurt.world()
    lot = world.inhabitants["lot"]
    lot.room, lot.position = "buiten", Position(23, 14)
    assert "d_schuur" not in observe(world, "lot").destinations
    assert not apply(world, "lot", "peek", '{"kind":"move","target":"d_schuur"}')[0].accepted
    noor = world.inhabitants["noor"]
    noor.room, noor.position = "buiten", Position(23, 14)
    assert "d_schuur" in observe(world, "noor").destinations


def test_buurt_mock_run_walks_outdoors_and_replays(buurt, tmp_path):
    with Store(tmp_path / "buurt.db", buurt) as store:
        for _ in range(300):
            store.step(MockProvider())
        expected, events = asdict(store.state()), store.events()
        decisions = store.recorded_decisions()
    assert not any(e["kind"] == "rejected" for e in events)
    assert any(e["action"] == "move" and e["room"] == "buiten" for e in events)
    with Store(tmp_path / "replay.db", buurt) as replay:
        for request in decisions:
            replay.submit(*request)
        assert asdict(replay.state()) == expected


def test_projection_reports_spot_walks_and_map(raw_config, tmp_path):
    from jerba.adapters.observer.projection import snapshot

    path = tmp_path / "walk.sqlite3"
    with Store(path, WorldConfig.model_validate(raw_config)) as writer:
        before = snapshot(path)
        mira = next(a for a in before["actors"] if a["id"] == "mira")
        assert [(p["x"], p["y"]) for p in mira["approaches"]["spot:kast"]] == [
            (0, 2),
            (1, 2),
            (2, 2),
        ]
        writer.submit("rest-l", "lot", '{"kind":"sleep"}')
        writer.submit("walk", "mira", '{"kind":"go","target":"kast"}')
        writer.submit("rest-s", "sam", '{"kind":"wait"}')
        walking = next(a for a in snapshot(path)["actors"] if a["id"] == "mira")
        assert walking["spot"] == "kast" and walking["walk"] == "walk"
        after = snapshot(path)
        steps = [e for e in after["events"] if e.get("walk") == "walk" and e["kind"] != "started"]
        assert all(e["action"] == "go" for e in steps)
        room = next(r for r in after["rooms"] if r["id"] == "noord_slaapkamer")
        assert room["spots"]["kast"]["position"] == {"x": 2, "y": 2} and room["map"] is None


def talk(world, rules):
    """Mira and Sam share the bedroom; Lot is kept busy elsewhere."""
    from jerba.domain.world import M3B_DIALOGUE_VERSION

    world.rules_version = M3B_DIALOGUE_VERSION if rules == "m3b-2" else M3B_VERSION
    world.inhabitants["sam"].activity = None
    assert apply(world, "mira", "inv", '{"kind":"invite","target":"sam"}')[0].accepted
    world.inhabitants["mira"].activity = None
    raw = '{"kind":"accept","conversation_id":"conversation:inv"}'
    assert apply(world, "sam", "acc", raw)[0].accepted
    world.inhabitants["sam"].activity = None


def say(world, actor, action_id, text):
    raw = json.dumps({"kind": "say", "conversation_id": "conversation:inv", "text": text})
    outcome, events = apply(world, actor, action_id, raw)
    world.inhabitants[actor].activity = None
    return outcome.accepted, events


def test_m3b2_rejects_literal_repeats_and_stops_after_four_turns(world):
    talk(world, "m3b-2")
    assert say(world, "mira", "s1", "Ik teken graag vogels.")[0]
    assert not say(world, "sam", "s2", "ik teken graag vogels")[0]  # case and punctuation
    assert say(world, "sam", "s2b", "Welke vogels teken je?")[0]
    assert say(world, "mira", "s3", "Vooral meeuwen.")[0]
    accepted, events = say(world, "sam", "s4", "Mooi, tot later!")
    assert accepted and any(e.kind == "conversation_limit" for e in events)
    assert not world.conversations


def test_m3b2_pair_rests_before_talking_again(world):
    from jerba.domain.conversations import PAIR_COOLDOWN_TICKS

    talk(world, "m3b-2")
    assert apply(world, "mira", "bye", '{"kind":"end","conversation_id":"conversation:inv"}')[
        0
    ].accepted
    world.inhabitants["mira"].activity = None
    ended = world.tick
    world.tick = ended + 10  # past the personal cooldown, inside the pair rest
    assert not observe(world, "mira").invitees
    world.tick = ended + PAIR_COOLDOWN_TICKS
    assert "sam" in observe(world, "mira").invitees


def test_m3b1_keeps_the_original_conversation_rules(world):
    talk(world, "m3b-1")
    assert say(world, "mira", "s1", "Hallo.")[0]
    assert say(world, "sam", "s2", "Hallo.")[0]  # repeats were allowed before m3b-2
    for i, actor in enumerate(["mira", "sam", "mira"]):
        assert say(world, actor, f"x{i}", f"Zin {i}.")[0]
    accepted, events = say(world, "sam", "s6", "Dag!")
    assert accepted and any(e.kind == "conversation_limit" for e in events)  # after six turns
    assert not world.pair_cooldowns
