import json
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path

import pytest
from pydantic import ValidationError

from jerba.adapters.sqlite.store import Store
from jerba.domain import items
from jerba.domain.world import M2A_VERSION, can_enter
from jerba.engine.configuration import WorldConfig

RAW = json.loads(Path("tests/fixtures/m2a.json").read_text(encoding="utf-8"))


@pytest.fixture
def config():
    return WorldConfig.model_validate(deepcopy(RAW))


def variant(change):
    raw = deepcopy(RAW)
    change(raw)
    return raw


def test_m2a_world_has_version_items_and_households(config):
    world = config.world()
    assert world.rules_version == M2A_VERSION
    assert items.enabled(world)
    assert world.households["noord"].members == ("mira", "sam")
    assert world.item_kinds["brood"].edible and not world.item_kinds["schrift"].edible
    assert world.inhabitants["mira"].inventory == {"appel": 1}
    assert world.rules.eat_min_hunger == 30


def test_household_rooms_admit_members_only(config):
    world = config.world()
    assert can_enter(world, "mira", "noord_keuken") and can_enter(world, "sam", "noord_keuken")
    assert not can_enter(world, "lot", "noord_keuken")
    assert can_enter(world, "lot", "zuid_keuken") and not can_enter(world, "sam", "zuid_keuken")
    assert all(can_enter(world, a, "plein") for a in world.inhabitants)


def test_container_access_follows_owner_household_or_public(config):
    world = config.world()
    lade, koelkast = world.containers["mira_lade"], world.containers["noord_koelkast"]
    assert items.can_access(world, "mira", lade)
    assert not items.can_access(world, "sam", lade)  # same household, personal owner
    assert items.can_access(world, "sam", koelkast) and not items.can_access(world, "lot", koelkast)
    shelf = world.containers["winkel_schap"]
    assert all(items.can_access(world, a, shelf) for a in world.inhabitants)


def test_take_put_and_eat_preconditions(config):
    world = config.world()
    world.inhabitants["sam"].room = "noord_keuken"
    assert items.can_take(world, "sam", "noord_koelkast", "brood", 3)
    assert not items.can_take(world, "sam", "noord_koelkast", "brood", 4)  # transfer limit
    assert not items.can_take(world, "sam", "noord_koelkast", "soep", 1)  # not there
    assert not items.can_take(world, "sam", "zuid_koelkast", "brood", 1)  # other room
    assert not items.can_take(world, "lot", "noord_koelkast", "brood", 1)  # no access
    world.inhabitants["sam"].inventory = {"appel": 4}
    assert items.can_take(world, "sam", "noord_koelkast", "brood", 1)
    assert not items.can_take(world, "sam", "noord_koelkast", "brood", 2)  # inventory limit 5
    assert items.can_put(world, "sam", "noord_koelkast", "appel", 3)
    assert not items.can_put(world, "sam", "noord_koelkast", "brood", 1)  # not carried
    world.inhabitants["sam"].hunger = 29
    assert not items.can_eat(world, "sam", "appel")  # below the eating threshold
    world.inhabitants["sam"].hunger = 30
    assert items.can_eat(world, "sam", "appel")
    assert not items.can_eat(world, "sam", "brood") and not items.can_eat(world, "sam", None)
    world.inhabitants["sam"].inventory = {"schrift": 1}
    world.inhabitants["sam"].hunger = 90
    assert not items.can_eat(world, "sam", "schrift")


def test_remove_deletes_empty_entries_and_refuses_negative():
    bag = {"brood": 2}
    items.remove(bag, "brood", 2)
    assert bag == {}
    with pytest.raises(ValueError):
        items.remove({"brood": 1}, "brood", 2)


def test_edible_prefers_largest_meal_then_id(config):
    world = config.world()
    assert items.edible(world, {"appel": 1, "brood": 1, "schrift": 1, "soep": 1}) == [
        "soep",
        "brood",
        "appel",
    ]


def test_restock_is_independent_of_scheduler_stops_and_respects_limits(config):
    whole, split = config.world(), config.world()
    for world in (whole, split):
        world.containers["winkel_schap"].items = {"brood": 1}
    items.restock(whole, 0, 100)
    for before, after in ((0, 7), (7, 24), (24, 25), (25, 71), (71, 100)):
        items.restock(split, before, after)
    assert whole.containers == split.containers
    assert whole.containers["winkel_schap"].items == {"brood": 8, "appel": 8}
    assert whole.containers["cafe_toonbank"].items == {"soep": 4}
    untouched = config.world()
    items.restock(untouched, 1, 23)  # no boundary crossed
    assert untouched.containers == config.world().containers


def test_restock_never_exceeds_capacity(config):
    world = config.world()
    shelf = world.containers["winkel_schap"]
    shelf.capacity, shelf.items = 9, {"brood": 8}
    items.restock(world, 0, 24 * 10)
    assert items.total(shelf.items) == 9


@pytest.mark.parametrize(
    "change",
    [
        lambda r: r["rooms"][0].update(food=3),
        lambda r: r["households"][0]["members"].append("ghost"),
        lambda r: r["households"].append({"id": "extra", "name": "X", "members": ["mira"]}),
        lambda r: r["households"].append({"id": "lot", "name": "X", "members": ["lot"]}),
        lambda r: r["inhabitants"][0].update(inventory={"brood": 6}),
        lambda r: r["inhabitants"][0].update(inventory={"taart": 1}),
        lambda r: r["containers"][0].update(owner="ghost"),
        lambda r: r["containers"][0].update(room="ghost"),
        lambda r: r["containers"][0].update(items={"brood": 13}),
        lambda r: r["containers"][3]["restock"]["limits"].update(taart=1),
        lambda r: r["containers"].append(dict(r["containers"][0])),
        lambda r: r["rooms"][0]["travel"].update(noord_keuken=2),
        lambda r: r["rooms"][1].update(travel={"plein": 5}),
        lambda r: r["items"][0].update(meal_relief=0),
        lambda r: r["items"][3].update(meal_relief=10),
        lambda r: r["rooms"][4].update(allowed=["ghost"]),
        lambda r: r.update(conversations=False),
    ],
)
def test_invalid_m2a_configurations_are_rejected(change):
    with pytest.raises(ValidationError):
        WorldConfig.model_validate(variant(change))


def test_m1_configuration_cannot_use_m2a_features():
    raw = json.loads(Path("tests/fixtures/m1b2.json").read_text(encoding="utf-8"))
    raw["inhabitants"][0]["inventory"] = {"brood": 1}
    with pytest.raises(ValidationError):
        WorldConfig.model_validate(raw)


def test_m2a_world_persists_and_reloads(config, tmp_path):
    with Store(tmp_path / "m2a.db", config) as store:
        assert asdict(store.state()) == asdict(config.world())
    with Store(tmp_path / "m2a.db", config) as store:
        assert store.state().containers["mira_lade"].owner == "mira"
