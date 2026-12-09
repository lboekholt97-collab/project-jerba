import json
from dataclasses import replace
from pathlib import Path

import pytest

from jerba.adapters.sqlite.store import Store
from jerba.cli import soak
from jerba.engine.actions import Action
from jerba.engine.configuration import WorldConfig
from jerba.engine.needs import URGENT_ENERGY, URGENT_HUNGER, urgent_action
from jerba.engine.observations import observe
from jerba.engine.simulation import apply, prepare


def config_with(**mira):
    raw = json.loads(Path("tests/fixtures/m1b2.json").read_text(encoding="utf-8"))
    raw["inhabitants"][0].update(mira)
    assert raw["inhabitants"][0]["id"] == "mira"
    return WorldConfig.model_validate(raw)


@pytest.fixture
def base():
    return observe(config_with().world(), "mira")  # at the square, home reachable, food 12


def kind(raw):
    return None if raw is None else json.loads(raw)


def test_energy_urgent_sleeps_at_home_and_walks_home_otherwise(base):
    at_home = replace(base, room=base.home, energy=URGENT_ENERGY, destinations=("square",))
    assert kind(urgent_action(at_home))["kind"] == "sleep"
    away = replace(base, energy=URGENT_ENERGY)
    assert kind(urgent_action(away))["kind"] == "move"
    assert kind(urgent_action(away))["target"] == away.home
    lost = replace(base, energy=URGENT_ENERGY, destinations=())  # no way home: model decides
    assert urgent_action(lost) is None


def test_hunger_urgent_eats_only_with_food_here(base):
    assert kind(urgent_action(replace(base, hunger=URGENT_HUNGER)))["kind"] == "eat"
    assert urgent_action(replace(base, hunger=URGENT_HUNGER, food=0)) is None


def test_thresholds_are_exact_and_energy_outranks_hunger(base):
    assert urgent_action(replace(base, hunger=URGENT_HUNGER - 1, energy=URGENT_ENERGY + 1)) is None
    both = replace(base, hunger=100, energy=URGENT_ENERGY)
    assert kind(urgent_action(both))["kind"] == "move"  # energy first, as in the Phase 0 policy


def test_every_urgent_proposal_is_accepted_by_the_engine():
    for fields in ({"energy": 10}, {"hunger": 90}):
        world = config_with(**fields).world()
        actor, _ = prepare(world)
        assert actor == "mira"
        raw = urgent_action(observe(world, "mira"))
        assert Action.model_validate_json(raw)
        outcome, _ = apply(world, "mira", "decision:0", raw)
        assert outcome.accepted


class Counting:
    def __init__(self):
        self.calls = 0

    def decide(self, observation):
        self.calls += 1
        return '{"kind":"wait"}'


def test_rules_answer_urgent_needs_even_while_the_breaker_is_open(tmp_path):
    provider = Counting()
    with Store(tmp_path / "w.sqlite3", config_with(hunger=85)) as store:
        store._put("provider_breaker", {"failures": 3, "open_until": 999})
        result = store.step(provider, needs=urgent_action)
        assert provider.calls == 0 and result.accepted and result.action == "eat"
        assert store.breaker().failures == 3  # a rules decision neither resets nor extends it
        ((_, call),) = store.provider_calls()
        assert call["source"] == "rules" and call["reason"] is None
        # Next actor (sam) is not urgent: the open breaker still yields the wait fallback.
        second = store.step(provider, needs=urgent_action)
        assert provider.calls == 0 and second.action == "wait" and not second.accepted
        report = soak.build_report(store)
    assert report["rules_decisions"] == 1 and report["model_calls"] == 0
    assert report["breaker"]["skipped_calls"] == 1 and report["latency_ms"]["p50"] is None


def test_without_the_hook_the_provider_decides_as_before(tmp_path):
    provider = Counting()
    with Store(tmp_path / "w.sqlite3", config_with(hunger=85)) as store:
        result = store.step(provider)
        assert provider.calls == 1 and result.action == "wait"
        assert store.provider_calls() == []
