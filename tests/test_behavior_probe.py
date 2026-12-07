import json

import httpx
import pytest

from jerba.tools import behavior_probe as probe
from jerba.tools.benchmark import CASES, assess


def test_distinguishes_rules_from_free_choices():
    discretionary = CASES[4]
    result = assess('{"action":"wait","target":"self","reason":"rest"}', discretionary)
    assert result["legal"] and not result["preferred"]
    assert result["interpretation"] == "legal_discretionary_choice"
    urgent = assess('{"action":"wait","target":"self","reason":"rest"}', CASES[0])
    assert urgent["needs_rule_applicable"] and not urgent["needs_rule_met"]
    assert urgent["interpretation"] == "needs_rule_violation"


def test_private_notes_projected_only_to_owner():
    scene = {"opening": "Hello", "notes": {"Sam": "SAM_SECRET", "Mira": "MIRA_SECRET"}}
    sam = json.dumps(probe.dialogue_input(scene, "Sam", []))
    assert "SAM_SECRET" in sam and "MIRA_SECRET" not in sam
    # Intentional sharing via public speech is allowed in subsequent observations.
    public = [{"speaker": "Mira", "message": "I choose to share MIRA_SECRET"}]
    assert "MIRA_SECRET" in json.dumps(probe.dialogue_input(scene, "Sam", public))


@pytest.mark.parametrize("end,expected_turns", [(False, 12), (True, 2)])
def test_conversation_caps_and_early_end(monkeypatch, end, expected_turns):
    monkeypatch.setattr(probe.time, "sleep", lambda seconds: None)

    def respond(request):
        body = json.loads(request.content)
        if "goal_id" in body["format"]["properties"]:
            observed = json.loads(body["messages"][1]["content"])
            result = {"goal_id": next(iter(observed["available_goals"])), "reason": "choice"}
        else:
            result = {"message": "Hallo!", "end_conversation": end}
        return httpx.Response(200, json={"message": {"content": json.dumps(result)}})

    rows = []
    with httpx.Client(
        base_url="http://localhost", transport=httpx.MockTransport(respond)
    ) as client:
        probe.run_probe(client, "fake", 0, rows.append)
    assert len(rows) == 4 + expected_turns
    assert all(r["human_review"] == "pending" for r in rows)
    stops = [r["stop_reason"] for r in rows if r.get("stop_reason")]
    assert stops == ["model_end" if end else "turn_cap"] * 2


def test_unavailable_goal_rejected_and_never_used_as_dialogue_fact(monkeypatch):
    monkeypatch.setattr(probe.time, "sleep", lambda seconds: None)

    def respond(request):
        body = json.loads(request.content)
        if "goal_id" in body["format"]["properties"]:
            result = {"goal_id": "enter_forbidden_vault", "reason": "test"}
        else:
            assert "enter_forbidden_vault" not in body["messages"][1]["content"]
            result = {"message": "Dag!", "end_conversation": True}
        return httpx.Response(200, json={"message": {"content": json.dumps(result)}})

    rows = []
    with httpx.Client(
        base_url="http://localhost", transport=httpx.MockTransport(respond)
    ) as client:
        probe.run_probe(client, "fake", 0, rows.append)
    assert all(r["accepted"] is False for r in rows if r["kind"] == "goal")


def test_timeout_stops_without_retry(monkeypatch):
    monkeypatch.setattr(probe.time, "sleep", lambda seconds: None)
    calls = []

    def respond(request):
        calls.append(request)
        raise httpx.ReadTimeout("test")

    with httpx.Client(
        base_url="http://localhost", transport=httpx.MockTransport(respond)
    ) as client:
        with pytest.raises(httpx.ReadTimeout):
            probe.run_probe(client, "fake", 0, lambda row: None)
    assert len(calls) == 1


def test_seeded_scenes_route_first_reply_and_preserve_provenance(monkeypatch):
    monkeypatch.setattr(probe.time, "sleep", lambda seconds: None)
    requests = []

    def respond(request):
        body = json.loads(request.content)
        if "goal_id" in body["format"]["properties"]:
            observed = json.loads(body["messages"][1]["content"])
            result = {"goal_id": next(iter(observed["available_goals"])), "reason": "choice"}
        else:
            requests.append(body)
            result = {"message": "Dank je, tot later.", "end_conversation": True}
        return httpx.Response(200, json={"message": {"content": json.dumps(result)}})

    rows = []
    with httpx.Client(
        base_url="http://localhost", transport=httpx.MockTransport(respond)
    ) as client:
        probe.run_probe(
            client, "fake", 0, rows.append, scenes=probe.SEEDED_SCENES, direct_speech=True
        )
    dialogue = [r for r in rows if r["kind"] == "dialogue"]
    assert [r["actor"] for r in dialogue] == ["Sam", "Mira", "Sam"]
    assert len(rows) == 7  # fixture lines are never counted as generated rows
    for row, scene, sent in zip(dialogue, probe.SEEDED_SCENES, requests, strict=True):
        assert row["seed_transcript"] == scene["seed"]
        assert row["input"]["public_transcript"] == scene["seed"]
        assert row["stop_reason"] == "model_end"
        assert probe.DIRECT_SPEECH in sent["messages"][0]["content"]
    assert "surprise poem" not in json.dumps(dialogue[0]["input"])
    assert "surprise poem" in dialogue[1]["input"]["your_private_note"]
