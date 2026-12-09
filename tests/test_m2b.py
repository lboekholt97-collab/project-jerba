import json
import wave
from dataclasses import asdict, replace
from pathlib import Path
from xml.etree import ElementTree

import httpx
import pytest
from pydantic import ValidationError

from jerba.adapters.providers.examples import example_content
from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.providers.ollama import (
    OllamaProvider,
    OllamaSettings,
    action_schema,
    build_messages,
    summary,
)
from jerba.adapters.sqlite.store import Store
from jerba.adapters.works import export_gallery, export_work
from jerba.cli.soak import build_report
from jerba.domain import conversations, living
from jerba.domain.world import Activity, Claim, Conversation, Work
from jerba.engine.actions import Action
from jerba.engine.configuration import WorldConfig
from jerba.engine.observations import observe
from jerba.engine.simulation import apply, prepare


@pytest.fixture
def config():
    return WorldConfig.model_validate_json(
        Path("tests/fixtures/m2b_demo.json").read_text(encoding="utf-8")
    )


def act(world, actor, kind, **fields):
    return apply(world, actor, f"decision:{world.decisions}", json.dumps({"kind": kind, **fields}))


def finish(world):
    due = max(a.activity.end_tick for a in world.inhabitants.values() if a.activity)
    for pid, a in world.inhabitants.items():
        if a.activity is None:
            a.activity = Activity(f"wait:{pid}", "wait", due)
    while world.tick < due:
        prepare(world)
        for pid, a in world.inhabitants.items():
            if a.activity is None and world.tick < due:
                a.activity = Activity(f"wait:{pid}", "wait", due)


def test_language_summary_and_legacy_prompts(config):
    o = observe(config.world(), "mira")
    assert summary(o).startswith("Je bent Mira")
    messages, _ = build_messages(o, OllamaSettings())
    assert "uitsluitend Nederlands" in messages[0]["content"]
    assert "Dag 1, 08:00" in messages[1]["content"]
    for file in ("m1b2", "m2a"):
        old = WorldConfig.model_validate_json(
            Path(f"tests/fixtures/{file}.json").read_text()
        ).world()
        view = observe(old, "mira")
        baseline = build_messages(view, OllamaSettings())
        assert baseline == build_messages(
            replace(view, leisure=0, hobbies=("craft",)), OllamaSettings()
        )
        assert "previous_claims" not in baseline[0][1]["content"]
        assert old.language == "en"


@pytest.mark.parametrize("mutation", ["unknown", "food", "oversized"])
def test_craft_config_is_validated(config, mutation):
    data = config.model_dump()
    data["craft_materials"] = (
        {"missing": 1}
        if mutation == "unknown"
        else ({"appel": 1} if mutation == "food" else {"papier": 5, "lijm": 5})
    )
    with pytest.raises(ValidationError):
        WorldConfig.model_validate(data)


def test_give_conserves_items_and_does_not_expose_receiver_space(config):
    w = config.world()
    o = observe(w, "mira")
    schema = action_schema(o)
    assert act(w, "mira", "give", target="sam", item="appel", quantity=1)[0].accepted
    assert w.inhabitants["mira"].inventory == {}
    assert w.inhabitants["sam"].inventory == {"appel": 1}
    w = config.world()
    w.inhabitants["sam"].inventory = {"schrift": 5}
    assert action_schema(observe(w, "mira")) == schema
    outcome, events = act(w, "mira", "give", target="sam", item="appel", quantity=1)
    assert not outcome.accepted and w.inhabitants["mira"].inventory == {"appel": 1}
    assert "schrift" not in json.dumps([asdict(outcome), *map(asdict, events)])
    w = config.world()
    w.inhabitants["sam"].activity = Activity("moving", "move", 4, "noord_woonkamer")
    assert not act(w, "mira", "give", target="sam", item="appel", quantity=1)[0].accepted


def test_clock_and_leisure_are_simulated_and_bounded(config):
    w = config.world()
    w.inhabitants["mira"].hobbies.append("read")
    assert living.clock(w) == (1, 480, "morning")
    before = w.inhabitants["mira"].leisure
    assert act(w, "mira", "leisure", hobby="read")[0].accepted
    finish(w)
    assert (
        w.inhabitants["mira"].leisure
        == max(0, before - w.rules.leisure_ticks) + w.rules.leisure_recovery
    )
    w.tick = w.rules.day_ticks
    assert living.clock(w) == (2, 480, "morning")


@pytest.mark.parametrize("medium,actor", [("draw", "mira"), ("beat", "sam"), ("craft", "lot")])
def test_creating_is_scheduled_and_materials_consumed_once(config, medium, actor):
    w = config.world()
    initial = dict(w.inhabitants[actor].inventory)
    assert act(w, actor, "create", hobby=medium, content=example_content(medium).model_dump())[
        0
    ].accepted
    assert not w.works
    if medium == "craft":
        assert w.inhabitants[actor].inventory == {"appel": 1}
    else:
        assert w.inhabitants[actor].inventory == initial
    finish(w)
    assert len(w.works) == 1
    work = next(iter(w.works.values()))
    assert work.maker == work.owner == actor and work.room == w.inhabitants[actor].home
    assert work.tick == w.rules.create_ticks
    assert not observe(w, "lot" if actor != "lot" else "mira").visible_works
    for a in w.inhabitants.values():
        a.activity = None
    w.rules.works_per_actor = 1
    assert not act(w, actor, "create", hobby=medium, content=example_content(medium).model_dump())[
        0
    ].accepted


@pytest.mark.parametrize(
    "change", ["bad_pixel", "bad_palette", "short", "code", "wrong_medium", "no_material"]
)
def test_invalid_creations_have_no_effect(config, change):
    w = config.world()
    content = example_content("craft").model_dump()
    if change == "bad_pixel":
        content["pixels"][0] = "7" * 16
    elif change == "bad_palette":
        content["palette"][0] = "url(javascript:alert(1))"
    elif change == "short":
        content["pixels"].pop()
    elif change == "code":
        content["script"] = "PRIVATE_SENTINEL"
    elif change == "wrong_medium":
        content = example_content("beat").model_dump()
    else:
        w.inhabitants["lot"].inventory = {}
    before = dict(w.inhabitants["lot"].inventory)
    assert not act(w, "lot", "create", hobby="craft", content=content)[0].accepted
    assert w.inhabitants["lot"].inventory == before and not w.works


def test_meal_invitation_acceptance_portions_and_completion(config):
    w = config.world()
    for pid in ("mira", "sam"):
        a = w.inhabitants[pid]
        a.hunger, a.inventory = 50, {"appel": 2}
    assert act(w, "mira", "meal_invite", target="sam")[0].accepted
    mid = next(iter(w.meals))
    assert act(w, "sam", "meal_accept", meal_id=mid)[0].accepted
    assert not w.meals
    assert all(w.inhabitants[p].inventory == {"appel": 1} for p in ("mira", "sam"))
    assert all(w.inhabitants[p].activity.kind == "meal" for p in ("mira", "sam"))
    finish(w)
    assert all(w.inhabitants[p].hunger == 33 for p in ("mira", "sam"))


@pytest.mark.parametrize("case", ["no_food", "full", "away", "expired"])
def test_meal_rechecks_both_participants_without_consuming(config, case):
    w = config.world()
    for pid in ("mira", "sam"):
        w.inhabitants[pid].hunger = 50
        w.inhabitants[pid].inventory = {"appel": 1}
    act(w, "mira", "meal_invite", target="sam")
    mid = next(iter(w.meals))
    if case == "no_food":
        w.inhabitants["mira"].inventory.clear()
    elif case == "full":
        w.inhabitants["sam"].hunger = 0
    elif case == "away":
        w.inhabitants["mira"].room = "plein"
    else:
        w.tick = 5
    before = [dict(a.inventory) for a in w.inhabitants.values()]
    assert not act(w, "sam", "meal_accept", meal_id=mid)[0].accepted
    assert before == [a.inventory for a in w.inhabitants.values()]


def test_conversation_archive_is_bounded_private_and_prompt_trimmed(config):
    w = config.world()
    for i in range(4):
        cid = f"conversation:{i}"
        claims = [
            Claim(f"claim:{i}:{j}", cid, j, "mira", ("sam",), i, f"Eigen claim {i} {j}")
            for j in range(4)
        ]
        c = Conversation(
            cid, f"decision:{i}", ("mira", "sam"), "noord_slaapkamer", 100, claims=claims
        )
        w.conversations[cid] = c
        conversations.close(w, c, "mira", f"decision:{i}", "ended")
    assert len(w.inhabitants["sam"].history["mira"]) == 2
    assert not w.inhabitants["lot"].history
    view = observe(w, "sam")
    assert len(view.previous_claims) == 8
    assert {c.tick for c in view.previous_claims} == {2, 3}
    assert not observe(w, "lot").previous_claims
    long = tuple(replace(c, text="X" * 240) for c in view.previous_claims) * 3
    messages, dropped = build_messages(replace(view, previous_claims=long), OllamaSettings())
    assert dropped > 0 and len(messages) == 2


@pytest.mark.parametrize("phase", ["before_commit", "after_commit"])
def test_restart_during_crafting_keeps_materials_and_work_exactly_once(config, tmp_path, phase):
    path = tmp_path / "craft.db"
    with Store(path, config) as store:
        raw = Action(
            kind="create", hobby="craft", content=example_content("craft")
        ).model_dump_json()

        def crash(at):
            if at == phase:
                raise RuntimeError("crash")

        with pytest.raises(RuntimeError):
            store.submit("decision:0", "lot", raw, fault=crash)
    with Store(path, config) as store:
        assert store.submit("decision:0", "lot", raw).accepted
        for _ in range(50):
            actor, _ = prepare(store.state())
            store.submit(f"decision:{store.state().decisions}", actor, '{"kind":"wait"}')
        assert len(store.state().works) == 1
        assert store.state().inhabitants["lot"].inventory == {"appel": 1}
        assert build_report(store)["behaviour"]["replay_matches"]


def fake_provider(responses, requests):
    iterator = iter(responses)

    def handle(request):
        requests.append(json.loads(request.content))
        answer = next(iterator)
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(
            200, json={"message": {"content": answer}, "prompt_eval_count": 800, "eval_count": 120}
        )

    return OllamaProvider(client=httpx.Client(transport=httpx.MockTransport(handle)))


def model_design():
    return json.dumps(
        {
            "medium": "craft",
            "title": "Huisje",
            "description": "Een huis van papier.",
            "palette": ["#112233", "#eeccee"],
            "shapes": [{"x": 4, "y": 4, "width": 8, "height": 8, "color": 1}],
        }
    )


def test_two_bounded_calls_record_design_and_replay_without_model(config, tmp_path):
    requests = []
    provider = fake_provider(['{"kind":"create","hobby":"craft"}', model_design()], requests)
    with Store(tmp_path / "model.db", config) as store:
        assert store.step(provider).accepted
        assert len(requests) == 2
        assert requests[1]["options"]["num_predict"] <= 1024
        assert requests[1]["think"] is False
        assert "pixels" in store.recorded_decisions()[0][2]
        call = store.provider_calls()[0][1]
        assert call["creative_calls"] == 1 and call["creative_prompt_tokens"] == 800
        assert build_report(store)["behaviour"]["replay_matches"]


@pytest.mark.parametrize(
    "failure", ['{"medium":"craft","title":"broken"}', httpx.ReadTimeout("PRIVATE")]
)
def test_creative_failure_waits_without_material_loss_or_retry(config, tmp_path, failure):
    requests = []
    provider = fake_provider(['{"kind":"create","hobby":"craft"}', failure], requests)
    with Store(tmp_path / "bad.db", config) as store:
        before = store.state().inhabitants["lot"].inventory
        outcome = store.step(provider)
        assert not outcome.accepted and outcome.action == "wait"
        assert len(requests) == 2 and not store.state().works
        assert store.state().inhabitants["lot"].inventory == before
        assert "PRIVATE" not in json.dumps(asdict(observe(store.state(), "lot")))


def test_exports_are_valid_bounded_escaped_and_repeatable(config, tmp_path):
    works = []
    for medium in ("craft", "draw", "beat"):
        content = example_content(medium).model_dump()
        content["title"] = '<script>alert("x")</script>'
        work = Work(f"work:../../{medium}", "lot", "lot", "zuid_slaapkamer", 8, content)
        works.append(work)
        path = export_work(work, tmp_path)
        assert path.parent == tmp_path
        first = path.read_bytes()
        assert export_work(work, tmp_path).read_bytes() == first
        if medium == "beat":
            with wave.open(str(path)) as stream:
                assert stream.getnchannels() == 1 and stream.getsampwidth() == 2
                assert 0 < stream.getnframes() / stream.getframerate() <= 32
        else:
            root = ElementTree.fromstring(first)
            assert len(root.findall("{http://www.w3.org/2000/svg}rect")) == 256
            assert b"<script>" not in first
    gallery = export_gallery(works, tmp_path, source="Fictieve mockvoorbeelden")
    assert "<script>" not in gallery.read_text() and "<audio controls" in gallery.read_text()


def test_m2b_1000_decisions_replay_and_resource_bounds(config, tmp_path):
    with Store(tmp_path / "long.db", config) as store:
        for _ in range(1000):
            store.step(MockProvider())
        w = store.state()
        assert len(w.works) >= 3
        assert all(0 <= a.leisure <= 100 for a in w.inhabitants.values())
        assert all(
            sum(a.inventory.values()) <= w.rules.inventory_limit for a in w.inhabitants.values()
        )
        assert all(n > 0 for a in w.inhabitants.values() for n in a.inventory.values())
        assert build_report(store)["behaviour"]["replay_matches"]


@pytest.mark.parametrize("phase", ["before_commit", "after_commit"])
def test_interrupted_work_completion_replays_once(config, tmp_path, phase):
    path = tmp_path / "complete.db"
    with Store(path, config) as store:
        raw = Action(
            kind="create", hobby="craft", content=example_content("craft")
        ).model_dump_json()
        store.submit("decision:0", "lot", raw)
        while True:
            preview = store.state()
            actor, _ = prepare(preview)
            action_id = f"decision:{store.state().decisions}"
            if preview.works:
                break
            store.submit(action_id, actor, '{"kind":"wait"}')

        def crash(at):
            if at == phase:
                raise RuntimeError("crash")

        with pytest.raises(RuntimeError):
            store.submit(action_id, actor, '{"kind":"wait"}', fault=crash)
    with Store(path, config) as store:
        store.submit(action_id, actor, '{"kind":"wait"}')
        assert len(store.state().works) == 1
        assert store.state().inhabitants["lot"].inventory == {"appel": 1}
        assert build_report(store)["behaviour"]["replay_matches"]


@pytest.mark.parametrize("phase", ["before_commit", "after_commit"])
def test_interrupted_meal_acceptance_is_atomic(config, tmp_path, phase):
    data = config.model_dump()
    for a in data["inhabitants"]:
        a.update(room="plein", hunger=50, inventory={"appel": 2})
    config = WorldConfig.model_validate(data)
    path = tmp_path / "meal.db"
    with Store(path, config) as store:
        store.submit("decision:0", "lot", '{"kind":"meal_invite","target":"mira"}')
        raw = '{"kind":"meal_accept","meal_id":"meal:decision:0"}'

        def crash(at):
            if at == phase:
                raise RuntimeError("crash")

        with pytest.raises(RuntimeError):
            store.submit("decision:1", "mira", raw, fault=crash)
    with Store(path, config) as store:
        assert store.submit("decision:1", "mira", raw).accepted
        for _ in range(12):
            actor, _ = prepare(store.state())
            store.submit(f"decision:{store.state().decisions}", actor, '{"kind":"wait"}')
        assert all(store.state().inhabitants[p].inventory == {"appel": 1} for p in ("lot", "mira"))
        assert build_report(store)["behaviour"]["replay_matches"]


@pytest.mark.parametrize("medium", ["draw", "beat"])
def test_empty_creative_work_rejected(medium):
    content = example_content(medium).model_dump()
    if medium == "draw":
        content["pixels"] = ["0" * 16] * 16
    else:
        content.update(kick="0" * 16, snare="0" * 16, hihat="0" * 16, bass="-" * 16)
    from jerba.engine.creative import CreativeContent

    with pytest.raises(ValidationError):
        CreativeContent.model_validate(content)


@pytest.mark.parametrize("field,value", [("width", 16), ("height", 16), ("color", 7)])
def test_model_rectangles_cannot_escape_canvas_or_palette(field, value):
    from jerba.engine.creative import PixelDesign

    design = json.loads(model_design())
    design["shapes"][0][field] = value
    with pytest.raises(ValueError):
        PixelDesign.model_validate(design).raster()


def test_high_leisure_has_no_relaxation_actions(config):
    w = config.world()
    w.inhabitants["mira"].hobbies.append("read")
    w.inhabitants["mira"].leisure = 100
    kinds = {b["properties"]["kind"]["enum"][0] for b in action_schema(observe(w, "mira"))["anyOf"]}
    assert not {"create", "leisure"} & kinds
    assert not act(w, "mira", "leisure", hobby="read")[0].accepted
