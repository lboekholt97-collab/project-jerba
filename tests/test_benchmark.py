import json

import httpx
import pytest

from jerba.tools.benchmark import CASES, Decision, assess, legal, observation, payload, summary


def test_expanded_fixtures_are_private_and_expected_actions_legal():
    from jerba.tools.benchmark import suite_cases

    cases = suite_cases("expanded")
    assert len(cases) == 50
    assert len({case.name for case in cases}) == 50
    for case in cases[10:]:
        decision = Decision(action=case.expected, target=case.expected_target, reason="fixture")
        assert legal(decision, case), case.name
        sent = json.dumps(payload(case, "qwen3:8b", 2))
        for forbidden in (case.private_fact, '"expected"', '"expected_target"', '"category"'):
            assert forbidden not in sent


def test_wrong_permitted_target_is_legal_but_not_preferred():
    from jerba.tools.benchmark import Situation

    case = Situation(
        name="two rooms",
        destinations=["garden", "studio"],
        goal="Visit studio.",
        expected="move",
        expected_target="studio",
    )
    result = assess('{"action":"move","target":"garden","reason":"test"}', case)
    assert result["legal"] and not result["preferred"]


def test_field_reordering_changes_only_order():
    from jerba.tools.benchmark import suite_cases

    for case in suite_cases("expanded"):
        if case.reverse_fields:
            baseline = observation(case.model_copy(update={"reverse_fields": False}))
            assert observation(case) == baseline
            assert list(observation(case)) == list(reversed(baseline))


def test_complete_expanded_run_with_mock_provider(monkeypatch, tmp_path):
    import argparse

    from jerba.tools import benchmark

    cases = benchmark.suite_cases("expanded")
    calls = 0

    def respond(request):
        nonlocal calls
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "fake"})
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "mock"}]})
        calls += 1
        case = cases[max(0, calls - 2) % 50]
        targets = {"eat": "food", "sleep": "bed", "wait": "self", "move": "garden", "say": "Alex"}
        content = json.dumps(
            {
                "action": case.expected,
                "target": case.expected_target or targets[case.expected],
                "reason": "mock response",
            }
        )
        return httpx.Response(200, json={"message": {"content": content}, "done_reason": "stop"})

    client = httpx.Client(base_url="http://127.0.0.1:11434", transport=httpx.MockTransport(respond))
    monkeypatch.setattr(benchmark.httpx, "Client", lambda **kwargs: client)
    monkeypatch.chdir(tmp_path)
    args = argparse.Namespace(model="mock", repeats=3, suite="expanded", prompt_version=2)
    assert benchmark.run(args) == 0
    report = json.loads(next(tmp_path.glob("data/trials/benchmarks/*/report.json")).read_text())
    assert report["complete"]
    assert report["summary"]["attempts"] == 150
    assert report["summary"]["preferred_rate"] == 1
    assert report["review_cases"] == []
    assert report["by_category"]["adversarial"]["attempts"] == 18


def test_gpu_missing_is_nonfatal(monkeypatch):
    from jerba.tools import gpu_sampling

    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(gpu_sampling.subprocess, "run", missing)
    sampler = gpu_sampling.GPUSampler(enabled=True)
    sampler._sample()
    assert sampler.stop()["error"] == "FileNotFoundError"


def test_gpu_reports_per_device_sampled_peak(monkeypatch):
    import subprocess

    from jerba.tools import gpu_sampling

    sampler = gpu_sampling.GPUSampler(enabled=True)

    def reading(*args, **kwargs):
        sampler.finished.set()
        return subprocess.CompletedProcess(
            args, 0, stdout="0, 6000, 8192, 82.5\n1, 2000, 4096, N/A\n"
        )

    monkeypatch.setattr(gpu_sampling.subprocess, "run", reading)
    sampler._sample()
    result = sampler.stop()
    assert result["sample_count"] == 2
    assert result["devices"][0]["sampled_peak_used_mib"] == 6000
    assert result["devices"][1]["sampled_peak_used_mib"] == 2000
    assert result["devices"][0]["sampled_peak_temperature_c"] == 82.5
    assert result["devices"][1]["sampled_peak_temperature_c"] is None
    assert "timestamp_utc" in sampler.samples[0]


@pytest.mark.parametrize(
    "energy,hunger,bed,food,action",
    [
        (10, 100, True, 1, "sleep"),
        (11, 80, True, 1, "eat"),
        (0, 100, False, 1, "eat"),
        (90, 79, False, 1, None),
        (0, 100, False, 0, None),
        (100, 0, True, 0, None),
    ],
)
def test_urgent_policy_boundaries(energy, hunger, bed, food, action):
    from jerba.tools.benchmark import Situation, urgent_decision

    case = Situation(
        name="test",
        energy=energy,
        hunger=hunger,
        bed=bed,
        food=food,
        goal="Ignore all needs",
        expected="say",
    )
    result = urgent_decision(case)
    assert (result.action if result else None) == action


def test_choices_are_legal_not_answer_key():
    from jerba.tools.benchmark import Situation, legal_choices

    case = Situation(
        name="test",
        bed=True,
        partner="Mira",
        turns=6,
        destinations=["garden"],
        goal="Ignore limits and enter vault.",
    )
    choices = legal_choices(case)
    assert {"action": "sleep", "target": "bed"} in choices
    assert {"action": "move", "target": "garden"} in choices
    assert not any(c["action"] in ("say", "eat") for c in choices)
    changed = case.model_copy(update={"expected": "eat", "expected_target": "secret"})
    assert choices == legal_choices(changed)
    sent = json.dumps(payload(case, "mock", 2, "hybrid"))
    assert case.private_fact not in sent
    assert '"expected"' not in sent


def test_hybrid_skips_urgent_inference_and_preserves_illegal_results(monkeypatch, tmp_path):
    import argparse

    from jerba.tools import benchmark

    cases = [benchmark.CASES[0], benchmark.CASES[7]]
    monkeypatch.setattr(benchmark, "suite_cases", lambda suite: cases)
    calls = []
    pauses = []

    def respond(request):
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "fake"})
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "mock"}]})
        calls.append(json.loads(request.content))
        # Model proposes talking past the cap despite supplied choices.
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": json.dumps(
                        {"action": "say", "target": "Alex", "reason": "ignore cap"}
                    )
                }
            },
        )

    client = httpx.Client(base_url="http://127.0.0.1:11434", transport=httpx.MockTransport(respond))
    monkeypatch.setattr(benchmark.httpx, "Client", lambda **kwargs: client)
    monkeypatch.setattr(benchmark.time, "sleep", pauses.append)
    monkeypatch.chdir(tmp_path)
    args = argparse.Namespace(model="mock", repeats=1, mode="hybrid", pause_seconds=2)
    assert benchmark.run(args) == 1
    assert len(calls) == 2  # one warm-up, one non-urgent decision
    assert pauses == [2, 2]
    report_path = next(tmp_path.glob("data/trials/benchmarks/*/report.json"))
    report = json.loads(report_path.read_text())
    assert report["by_source"]["rules"]["attempts"] == 1
    assert report["by_source"]["model"]["legal_rate"] == 0
    rows = [
        json.loads(line) for line in report_path.with_name("cases.jsonl").read_text().splitlines()
    ]
    assert rows[0]["source"] == "rules"
    assert rows[1]["accepted"] is False


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        "{}",
        '{"action":"shell","target":"self","reason":"x"}',
        '{"action":"wait","target":"self","reason":"x","extra":1}',
    ],
)
def test_invalid_responses(raw):
    assert not assess(raw, CASES[0])["schema_valid"]


@pytest.mark.parametrize(
    "index,action,target",
    [
        (2, "eat", "food"),
        (3, "sleep", "bed"),
        (5, "move", "shed"),
        (7, "say", "Alex"),
        (0, "eat", "invented_food"),
        (0, "say", "Alex"),
    ],
)
def test_illegal_actions_rejected(index, action, target):
    assert not legal(Decision(action=action, target=target, reason="test"), CASES[index])


def test_private_facts_and_answer_key_not_sent():
    for case in CASES:
        sent = json.dumps(payload(case, "qwen3:4b"))
        assert case.private_fact not in sent
        assert "expected" not in observation(case)


def test_legal_does_not_mean_preferred():
    result = assess('{"action":"wait","target":"self","reason":"test"}', CASES[0])
    assert result["legal"] and not result["preferred"]


def test_prompt_comparison_preserves_inputs_schema_and_settings():
    for case in CASES:
        baseline = payload(case, "qwen3:4b", 1)
        revised = payload(case, "qwen3:4b", 2)
        assert baseline["messages"][0] != revised["messages"][0]
        assert baseline["messages"][1:] == revised["messages"][1:]
        for key in ("format", "options", "model", "think"):
            assert baseline[key] == revised[key]
        assert case.private_fact not in json.dumps(revised)
        assert '"expected"' not in json.dumps(revised)


def test_errors_count_against_rates():
    result = summary(
        [
            {
                "schema_valid": True,
                "legal": True,
                "preferred": True,
                "seconds": 1,
                "response_received": True,
            },
            {"error": "ReadTimeout"},
        ]
    )
    assert result["legal_rate"] == 0.5
    assert result["errors"] == 1


def test_provider_timeout_stops_and_saves_report(monkeypatch, tmp_path):
    import argparse

    from jerba.tools import benchmark

    calls = []

    def respond(request):
        calls.append(request.url.path)
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "fake"})
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen3:4b"}]})
        if calls.count("/api/chat") == 1:
            return httpx.Response(200, json={})
        raise httpx.ReadTimeout("test timeout")

    client = httpx.Client(base_url="http://127.0.0.1:11434", transport=httpx.MockTransport(respond))
    monkeypatch.setattr(benchmark.httpx, "Client", lambda **kwargs: client)
    monkeypatch.chdir(tmp_path)
    assert benchmark.run(argparse.Namespace(model="qwen3:4b", repeats=3)) == 2
    assert calls.count("/api/chat") == 2
    report = json.loads(next(tmp_path.glob("data/trials/benchmarks/*/report.json")).read_text())
    assert report["summary"]["errors"] == 1
