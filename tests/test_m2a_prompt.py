import json
from pathlib import Path

import pytest

from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.providers.ollama import (
    SYSTEM,
    SYSTEM_M2A,
    OllamaSettings,
    action_schema,
    build_messages,
    summary,
)
from jerba.engine.actions import Action
from jerba.engine.configuration import WorldConfig
from jerba.engine.needs import urgent_action
from jerba.engine.observations import observe
from jerba.engine.simulation import apply, legal, prepare


@pytest.fixture
def config():
    return WorldConfig.model_validate_json(
        Path("tests/fixtures/m2a.json").read_text(encoding="utf-8")
    )


def minimal(branch):
    out = {}
    for name in branch["required"]:
        spec = branch["properties"][name]
        if "enum" in spec:
            out[name] = spec["enum"][-1]
        elif spec.get("type") == "integer":
            out[name] = spec["maximum"]
        else:
            out[name] = "hallo"
    return out


def test_every_offered_branch_is_legal_throughout_a_mock_run(config):
    world, provider = config.world(), MockProvider()
    offered = set()
    for i in range(800):
        actor, _ = prepare(world)
        observation = observe(world, actor)
        for branch in action_schema(observation)["anyOf"]:
            proposal = Action.model_validate(minimal(branch))
            assert legal(world, actor, proposal), (actor, proposal)
            offered.add(proposal.kind)
        apply(world, actor, f"decision:{i}", provider.decide(observation))
    assert {"take", "put", "eat", "invite", "move", "sleep", "say"} <= offered


def test_m2a_prompt_leads_with_a_plain_summary_and_drops_duplicates(config):
    messages, _ = build_messages(observe(config.world(), "mira"), OllamaSettings())
    assert messages[0]["content"] == SYSTEM_M2A
    user = messages[1]["content"]
    first, rest = user.split("\n", 1)
    assert first.startswith("Summary: You are Mira in plein.")
    assert "Lot (lot) is here and free to talk." in first
    assert "You carry 1 appel (room for 4 more)." in first
    data = json.loads(rest.removeprefix("Observation: "))
    assert "present" not in data and "food" not in data and "items_enabled" not in data
    assert data["people"] == [["lot", "Lot"]] and data["invitees"] == ["lot"]


def test_summary_marks_busy_people_and_closed_containers(config):
    world = config.world()
    world.inhabitants["lot"].activity = None
    apply(world, "lot", "decision:0", '{"kind":"wait"}')
    world.inhabitants["lot"].activity.kind = "sleep"  # asleep on the square: present, busy
    text = summary(observe(world, "mira"))
    assert "Lot (lot) is here but busy." in text
    world.inhabitants["sam"].room = "noord_slaapkamer"
    text = summary(observe(world, "sam"))
    assert "Lade van Mira (mira_lade) is not yours to open." in text
    assert "schrift" not in text


def test_m1_prompt_is_unchanged_by_m2a():
    m1 = WorldConfig.model_validate_json(
        Path("tests/fixtures/m1b2.json").read_text(encoding="utf-8")
    )
    messages, _ = build_messages(observe(m1.world(), "mira"), OllamaSettings())
    assert messages[0]["content"] == SYSTEM
    data = json.loads(messages[1]["content"])
    for key in ("inventory", "containers", "routes", "people", "eat_min_hunger", "items_enabled"):
        assert key not in data
    assert data["present"] == ["Mira", "Sam"]


def test_urgent_energy_walks_the_route_home(config):
    world = config.world()
    world.inhabitants["mira"].energy = 30
    proposal = json.loads(urgent_action(observe(world, "mira")))
    assert proposal["kind"] == "move" and proposal["target"] == "noord_woonkamer"
    world.inhabitants["mira"].room = "noord_slaapkamer"
    assert json.loads(urgent_action(observe(world, "mira")))["kind"] == "sleep"


def test_urgent_hunger_eats_carried_food_else_takes_accessible_food(config):
    world = config.world()
    world.inhabitants["mira"].hunger = 70
    assert json.loads(urgent_action(observe(world, "mira"))) == {
        **json.loads(Action(kind="eat", item="appel").model_dump_json())
    }
    world.inhabitants["sam"].hunger = 80
    proposal = json.loads(urgent_action(observe(world, "sam")))  # sam starts in the kitchen
    assert proposal["kind"] == "take" and proposal["target"] == "noord_koelkast"
    world.inhabitants["lot"].hunger = 90
    world.inhabitants["lot"].room = "noord_keuken"  # no access: the model chooses
    assert urgent_action(observe(world, "lot")) is None


def test_every_urgent_m2a_proposal_is_legal(config):
    world, provider = config.world(), MockProvider()
    for i in range(800):
        actor, _ = prepare(world)
        observation = observe(world, actor)
        forced = urgent_action(observation)
        if forced is not None:
            assert legal(world, actor, Action.model_validate_json(forced))
        apply(world, actor, f"decision:{i}", forced or provider.decide(observation))


def test_report_replays_choices_food_and_conversations(config, tmp_path):
    from jerba.adapters.sqlite.store import Store
    from jerba.cli.app import status
    from jerba.cli.soak import build_report, render

    with Store(tmp_path / "report.db", config) as store:
        for _ in range(400):
            store.step(MockProvider(), needs=urgent_action)
        report = build_report(store)
        text = render(report)
        board = status(store)
    b = report["behaviour"]
    assert b["replay_matches"]
    assert all(offered >= chosen for offered, chosen in b["offered_chosen"].values())
    assert b["offered_chosen"]["take"][1] > 0 and b["conversations_accepted"] > 0
    assert b["hunger_at_eat"]["below_threshold"] == 0
    assert b["food_units"]["min"] > 0
    assert "Mogelijk/gekozen per actie" in text and "LET OP" not in text
    assert board.startswith("M2a ADMIN") and "Koelkast Noord (noord_keuken, noord)" in board


def test_cli_does_not_load_http_client_for_mock_commands():
    import os
    import subprocess
    import sys

    code = "import sys, jerba.cli.app; assert 'httpx' not in sys.modules"
    env = {**os.environ, "PYTHONPATH": str(Path("src").resolve())}
    assert subprocess.run([sys.executable, "-c", code], env=env).returncode == 0


def test_summary_tells_the_invitee_to_answer(config):
    world = config.world()
    world.inhabitants["lot"].activity = None
    apply(world, "lot", "decision:0", '{"kind":"invite","target":"mira"}')
    assert "Lot (lot) invited you to talk: accept or decline." in summary(observe(world, "mira"))
    assert "You invited Mira (mira); waiting for an answer." in summary(observe(world, "lot"))
    cid = next(iter(world.conversations))
    apply(world, "mira", "decision:1", json.dumps({"kind": "accept", "conversation_id": cid}))
    assert "it is your turn" in summary(observe(world, "lot"))
    assert "wait for their reply" in summary(observe(world, "mira"))
