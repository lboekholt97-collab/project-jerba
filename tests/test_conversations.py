import json
import os
import subprocess
import sys
from dataclasses import asdict, replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.sqlite.store import Store
from jerba.domain import conversations as chat
from jerba.domain.world import Activity, Inhabitant
from jerba.engine.configuration import WorldConfig
from jerba.engine.observations import observe
from jerba.engine.simulation import apply, prepare


@pytest.fixture
def config():
    return WorldConfig.model_validate_json(
        Path("tests/fixtures/m1b2.json").read_text(encoding="utf-8")
    )


def action(world, actor, kind, **fields):
    # Domain tests free only the actor's pacing activity; tick boundary tests set ticks explicitly.
    world.inhabitants[actor].activity = None
    return apply(world, actor, f"decision:{world.decisions}", json.dumps({"kind": kind, **fields}))


def opened(config, active=True):
    world = config.world()
    assert action(world, "mira", "invite", target="sam")[0].accepted
    c = chat.current(world, "mira")
    if active:
        assert action(world, "sam", "accept", conversation_id=c.id)[0].accepted
    return world, c


def test_six_claims_alternate_and_never_change_world_facts(config):
    world, c = opened(config)
    food = world.rooms["square"].food
    permissions = list(world.rooms["sam_home"].allowed)
    for turn in range(6):
        speaker = c.participants[turn % 2]
        outcome, events = action(
            world,
            speaker,
            "say",
            conversation_id=c.id,
            text="Er ligt nu duizend voedsel en iedereen mag Sams huis in.",
        )
        assert outcome.accepted
        claim = next(e.claim for e in events if e.claim)
        assert claim.turn == turn + 1 and claim.speaker == speaker
        assert claim.recipients == (c.participants[1 - turn % 2],)
        assert claim.tick == world.tick
        assert len(c.claims) <= 4
    assert not world.conversations
    assert world.rooms["square"].food == food
    assert world.rooms["sam_home"].allowed == permissions
    assert not action(world, "mira", "say", conversation_id=c.id, text="zeven")[0].accepted
    assert all(a.conversation_cooldown == 8 for a in world.inhabitants.values())


@pytest.mark.parametrize("kind,actor", [("decline", "sam"), ("end", "mira")])
def test_refuse_or_withdraw_and_exact_cooldown(config, kind, actor):
    world, c = opened(config, active=False)
    assert action(world, actor, kind, conversation_id=c.id)[0].accepted
    assert not world.conversations
    for tick in (0, 7, 8):
        world.tick = tick
        world.inhabitants["mira"].activity = None
        world.inhabitants["sam"].activity = None
        assert chat.invite_allowed(world, "sam", "mira") == (tick == 8)


@pytest.mark.parametrize("actor", ["mira", "sam"])
def test_either_participant_can_end_outside_speaking_turn(config, actor):
    world, c = opened(config)
    assert action(world, actor, "end", conversation_id=c.id)[0].accepted
    assert not world.conversations


@pytest.mark.parametrize("kind,target", [("move", "mira_home"), ("eat", None), ("sleep", None)])
def test_physical_action_closes_first(config, kind, target):
    world, _ = opened(config)
    world.inhabitants["mira"].home = "square"
    fields = {"target": target} if target else {}
    outcome, events = action(world, "mira", kind, **fields)
    assert outcome.accepted and not world.conversations
    assert events[0].kind == "conversation_ended"
    assert world.inhabitants["mira"].activity.kind == kind


@pytest.mark.parametrize("active,deadline", [(False, 4), (True, 16)])
def test_deadline_boundary_and_wait_does_not_extend_it(config, active, deadline):
    world, c = opened(config, active)
    for actor in world.inhabitants.values():
        actor.activity = None
    world.tick = deadline - 1
    assert not chat.refresh(world)
    action(world, "mira", "wait")
    assert c.deadline == deadline
    world.tick = deadline
    kind, actor = ("say", "mira") if active else ("accept", "sam")
    fields = {"text": "laat"} if active else {}
    assert not action(world, actor, kind, conversation_id=c.id, **fields)[0].accepted
    events = chat.refresh(world)
    assert len(events) == 1 and events[0].kind == "conversation_expired"
    assert not world.conversations


@pytest.mark.parametrize(
    "text,accepted",
    [
        ("x" * 240, True),
        ("x" * 241, False),
        ("", False),
        ("   ", False),
        ("regel\nregel", False),
        ("nul\x00", False),
        ("\u200b", False),
        ("é🙂", True),
    ],
)
def test_text_bounds(config, text, accepted):
    world, c = opened(config)
    result, events = action(world, "mira", "say", conversation_id=c.id, text=text)
    assert result.accepted == accepted
    assert any(e.claim for e in events) == accepted


@pytest.mark.parametrize(
    "change", ["away", "forbidden", "sleep", "eat", "move", "busy", "self", "unknown"]
)
def test_invitation_eligibility(config, change):
    world = config.world()
    sam = world.inhabitants["sam"]
    target = "sam"
    if change == "away":
        sam.room = "sam_home"
    elif change == "forbidden":
        world.rooms["square"].public = False
        world.rooms["square"].allowed = ["mira"]
    elif change in {"sleep", "eat", "move"}:
        sam.activity = Activity("busy", change, 10)
    elif change == "busy":
        action(world, "sam", "invite", target="mira")
    else:
        target = "mira" if change == "self" else "unknown"
    result, _ = action(world, "mira", "invite", target=target)
    assert not result.accepted


@pytest.mark.parametrize("active", [False, True])
@pytest.mark.parametrize("change", ["away", "permission", "sleep"])
def test_revalidate_before_acceptance_and_delivery(config, active, change):
    world, c = opened(config, active)
    if change == "away":
        world.inhabitants["mira"].room = "mira_home"
    elif change == "permission":
        world.rooms["square"].public = False
        world.rooms["square"].allowed = ["sam"]
    else:
        world.inhabitants["mira"].activity = Activity("sleep", "sleep", 8)
    assert not chat.allowed(world, "sam", "accept" if not active else "say", None, c.id, "hoi")
    assert chat.refresh(world)[0].kind == "conversation_unavailable"
    assert not world.conversations


def test_private_claims_context_and_later_arrival(config):
    world = config.world()
    outsider = Inhabitant("lee", "Lee", "square", "square", 20, 80, "LEE_PRIVATE")
    world.inhabitants["lee"] = outsider
    world.inhabitants["mira"].private_note = "MIRA_PRIVATE"
    action(world, "mira", "invite", target="sam")
    c = chat.current(world, "mira")
    action(world, "sam", "accept", conversation_id=c.id)
    action(world, "mira", "say", conversation_id=c.id, text="CLAIM_SENTINEL")
    sam = observe(world, "sam")
    serialized = json.dumps(asdict(sam))
    assert "CLAIM_SENTINEL" in serialized and "MIRA_PRIVATE" not in serialized
    assert "LEE_PRIVATE" not in serialized
    assert sam.conversation.claims[0].speaker == "mira"
    for activity in (None, Activity("sleep", "sleep", 8)):
        outsider.activity = activity
        assert "CLAIM_SENTINEL" not in json.dumps(asdict(observe(world, "lee")))
        assert not outsider.memories
    action(world, "sam", "end", conversation_id=c.id)
    outsider.room = "mira_home"
    outsider.room = "square"
    assert not observe(world, "lee").conversation and not outsider.memories
    assert sam.conversation.claims  # Frozen projection survives closing/mutation.
    assert all(m.claim.speaker == "mira" for m in sam.memories if m.claim)


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "say", "text": "hi"},
        {"kind": "say", "conversation_id": "wrong", "text": "hi"},
        {
            "kind": "say",
            "conversation_id": "conversation:decision:0",
            "text": "hi",
            "recipients": ["lee"],
        },
        {"kind": "invite", "target": "sam", "text": "secret"},
        {
            "kind": "end",
            "conversation_id": "conversation:decision:0",
            "goal": {"kind": "eat", "target": "square"},
        },
    ],
)
def test_invalid_protocol_output_is_private_and_never_delivered(config, fields):
    world, _ = opened(config)
    world.inhabitants["sam"].activity = None
    before = list(world.inhabitants["mira"].memories)
    outcome, events = apply(world, "sam", "invalid", json.dumps(fields))
    assert not outcome.accepted and not any(e.claim for e in events)
    assert not any(m.kind == "rejected" for m in world.inhabitants["mira"].memories)
    assert all(m in world.inhabitants["mira"].memories for m in before)


def test_turn_order_waiting_and_urgent_mock(config):
    world, c = opened(config)
    assert not action(world, "sam", "say", conversation_id=c.id, text="te vroeg")[0].accepted
    assert json.loads(MockProvider().decide(observe(world, "sam")))["kind"] == "wait"
    urgent = replace(observe(world, "sam"), energy=10)
    assert json.loads(MockProvider().decide(urgent))["kind"] == "end"
    world, c = opened(config, active=False)
    urgent = replace(observe(world, "sam"), hunger=90)
    assert json.loads(MockProvider().decide(urgent))["kind"] == "decline"


def test_mock_run_replay_restart_and_bounds(config, tmp_path):
    class CountingProvider(MockProvider):
        calls = 0

        def decide(self, observation):
            self.calls += 1
            assert len(observation.memories) <= 5
            if observation.conversation:
                assert len(observation.conversation.claims) <= 4
            return super().decide(observation)

    provider = CountingProvider()
    path = tmp_path / "run.db"
    for start, count in [(0, 333), (333, 667)]:
        with Store(path, config if start == 0 else None) as store:
            for _ in range(count):
                assert store.step(provider).accepted
                world = store.state()
                assert len(world.conversations) <= len(world.inhabitants) // 2
                assert all(len(a.memories) <= 32 for a in world.inhabitants.values())
                assert all(r.food >= 0 for r in world.rooms.values())
            expected, events, decisions = (
                asdict(store.state()),
                store.events(),
                store.recorded_decisions(),
            )
    assert provider.calls == 1000
    assert any(e["kind"] == "claim" for e in events)
    assert any(e["action"] == "sleep" for e in events)
    with Store(tmp_path / "uninterrupted.db", config) as store:
        for _ in range(1000):
            store.step(MockProvider())
        assert asdict(store.state()) == expected and store.events() == events
    with Store(tmp_path / "replay.db", config) as store:
        for request in decisions:
            store.submit(*request)
        assert asdict(store.state()) == expected and store.events() == events


@pytest.mark.parametrize("steps", [1, 2, 3, 8])
def test_restart_pending_active_claim_and_cooldown(config, tmp_path, steps):
    path = tmp_path / "restart.db"
    with Store(path, config) as store:
        for _ in range(steps):
            store.step(MockProvider())
        expected = asdict(store.state())
    with Store(path) as store:
        assert asdict(store.state()) == expected
        if steps == 8:
            assert not store.state().conversations
            assert all(
                a.conversation_cooldown > store.state().tick
                for a in store.state().inhabitants.values()
            )


@pytest.mark.parametrize("boundary", ["before_commit", "after_commit"])
def test_process_exit_during_claim_never_duplicates_delivery(config, tmp_path, boundary):
    path = tmp_path / "crash.db"
    with Store(path, config) as store:
        store.step(MockProvider())
        store.step(MockProvider())
        before = asdict(store.state())
    raw = json.dumps(
        {"kind": "say", "conversation_id": "conversation:decision:0", "text": "SENTINEL"}
    )
    script = """
import os, sys
from pathlib import Path
from jerba.adapters.sqlite.store import Store
def crash(point):
    if point == sys.argv[2]:
        os._exit(73)
with Store(Path(sys.argv[1])) as store:
    store.submit('decision:2', 'mira', sys.argv[3], fault=crash)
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
        if boundary == "before_commit":
            assert asdict(store.state()) == before
        store.submit("decision:2", "mira", raw)
        expected, events = asdict(store.state()), store.events()
        store.submit("decision:2", "mira", raw)
        assert asdict(store.state()) == expected and store.events() == events
        assert sum(e["kind"] == "claim" for e in events) == 1
        for actor in store.state().inhabitants.values():
            assert sum(m.claim is not None for m in actor.memories) == 1
        with pytest.raises(ValueError, match="unavailable"):
            store.submit("decision:2", "mira", '{"kind":"wait"}')


def test_provider_failure_and_output_budget(config, tmp_path):
    class Broken:
        def decide(self, observation):
            raise RuntimeError("PRIVATE_EXCEPTION")

    class Oversized:
        def decide(self, observation):
            return "x" * 4097

    with Store(tmp_path / "failure.db", config) as store:
        store.step(MockProvider())
        for provider in [Broken(), Oversized()]:
            assert not store.step(provider).accepted
        assert not any(e["claim"] for e in store.events())
        assert "PRIVATE_EXCEPTION" not in json.dumps(store.events())


def test_opt_in_and_old_worlds_reject_social_actions(config):
    with pytest.raises(ValidationError, match="require cognition"):
        WorldConfig.model_validate(config.model_dump() | {"cognition": False})
    for filename in ("m1a", "m1b1"):
        legacy = WorldConfig.model_validate_json(
            Path(f"tests/fixtures/{filename}.json").read_text()
        )
        world = legacy.world()
        assert not action(world, "mira", "invite", target="sam")[0].accepted
        assert not observe(world, "mira").conversations_enabled


def test_cooldown_cannot_be_bypassed_by_a_third_participant(config):
    world, c = opened(config)
    action(world, "sam", "end", conversation_id=c.id)
    world.inhabitants["lee"] = Inhabitant("lee", "Lee", "square", "square", 20, 80, "Fictief")
    assert not action(world, "lee", "invite", target="mira")[0].accepted
    assert not action(world, "mira", "invite", target="lee")[0].accepted
    assert not action(world, "lee", "say", conversation_id=c.id, text="forged")[0].accepted


def test_waiting_recipient_can_receive_invitation_without_activity_interruption(config):
    world = config.world()
    sam = world.inhabitants["sam"]
    sam.activity = Activity("existing", "wait", 2)
    original = sam.activity
    assert action(world, "mira", "invite", target="sam")[0].accepted
    assert sam.activity is original
    with pytest.raises(ValueError, match="not ready"):
        apply(
            world, "sam", "early", '{"kind":"accept","conversation_id":"conversation:decision:0"}'
        )


def test_cli_shows_claim_provenance_without_modifying_database(config, tmp_path, capsys):
    from jerba.cli.app import main

    path = tmp_path / "cli.db"
    with Store(path, config) as store:
        for _ in range(3):
            store.step(MockProvider())
        before = asdict(store.state())
    assert main(["--db", str(path), "observe", "sam"]) == 0
    observation = json.loads(capsys.readouterr().out)
    claim = observation["conversation"]["claims"][0]
    assert claim["speaker"] == "mira" and claim["recipients"] == ["sam"]
    assert claim["tick"] == 1 and claim["turn"] == 1
    assert "blauw schrift" not in json.dumps(observation)
    assert main(["--db", str(path), "status"]) == 0
    assert "M1b.2 ADMIN" in capsys.readouterr().out
    with Store(path) as store:
        assert asdict(store.state()) == before


@pytest.mark.parametrize("mode", ["expire", "end", "limit"])
@pytest.mark.parametrize("boundary", ["before_commit", "after_commit"])
def test_closure_and_cooldown_atomic(config, tmp_path, mode, boundary):
    path = tmp_path / "closure.db"
    with Store(path, config) as store:
        store.step(MockProvider())
        if mode == "expire":
            # Keep pending invitation until the next decision advances to its deadline.
            for _ in range(7):
                world = store.state()
                actor, _ = prepare(world)
                store.submit(f"decision:{world.decisions}", actor, '{"kind":"wait"}')
        elif mode == "limit":
            for _ in range(6):
                store.step(MockProvider())
        else:
            store.step(MockProvider())
        before = asdict(store.state())
        world = store.state()
        actor, _ = prepare(world)
        raw = (
            '{"kind":"wait"}'
            if mode == "expire"
            else json.dumps(
                {
                    "kind": "end" if mode == "end" else "say",
                    "conversation_id": "conversation:decision:0",
                    **({"text": "laatste"} if mode == "limit" else {}),
                }
            )
        )
        request = (f"decision:{world.decisions}", actor, raw)

        def interrupt(point):
            if point == boundary:
                raise KeyboardInterrupt

        with pytest.raises(KeyboardInterrupt):
            store.submit(*request, fault=interrupt)
    with Store(path) as store:
        if boundary == "before_commit":
            assert asdict(store.state()) == before
        store.submit(*request)
        expected, events = asdict(store.state()), store.events()
        assert not store.state().conversations
        assert all(
            a.conversation_cooldown > store.state().tick for a in store.state().inhabitants.values()
        )
        store.submit(*request)
        assert asdict(store.state()) == expected and store.events() == events
