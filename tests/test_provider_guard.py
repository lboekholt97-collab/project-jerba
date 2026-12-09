import json
from dataclasses import asdict
from pathlib import Path

import httpx
import pytest

from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.providers.ollama import OllamaProvider, OllamaSettings
from jerba.adapters.sqlite.store import Store, canonical
from jerba.engine.configuration import WorldConfig
from jerba.engine.provider_guard import (
    FAILURE_THRESHOLD,
    PAUSE_TICKS,
    BreakerState,
    is_open,
    record,
)


@pytest.fixture
def config():
    return WorldConfig.model_validate_json(
        Path("tests/fixtures/m1b2.json").read_text(encoding="utf-8")
    )


class Failing:
    def __init__(self):
        self.calls = 0

    def decide(self, observation):
        self.calls += 1
        raise TimeoutError("PRIVATE_PROVIDER_SENTINEL")


def test_breaker_rules_open_probe_reopen_and_reset():
    state = BreakerState()
    for _ in range(FAILURE_THRESHOLD - 1):
        state = record(state, 5, ok=False)
        assert not is_open(state, 5)
    state = record(state, 5, ok=False)
    assert is_open(state, 5) and is_open(state, 5 + PAUSE_TICKS - 1)
    assert not is_open(state, 5 + PAUSE_TICKS)  # first call after the pause is the probe
    reopened = record(state, 13, ok=False)  # failed probe reopens immediately
    assert is_open(reopened, 13) and reopened.open_until == 13 + PAUSE_TICKS
    assert record(reopened, 21, ok=True) == BreakerState()


def test_breaker_skips_calls_closes_again_and_survives_restart(config, tmp_path):
    path = tmp_path / "w.sqlite3"
    failing = Failing()
    with Store(path, config) as store:
        for _ in range(FAILURE_THRESHOLD):
            store.step(failing)
        assert failing.calls == FAILURE_THRESHOLD and store.breaker().open_until > 0
    # A restart must not bypass the pause.
    with Store(path, config) as store:
        skipped = Failing()
        result = store.step(skipped)
        assert skipped.calls == 0 and not result.accepted and result.action == "wait"
        reasons = [call["reason"] for _, call in store.provider_calls()]
        assert reasons.count("breaker_open") >= 1
        for _ in range(40):
            store.step(failing)
        # Skipped steps never extended the pause: probes happened again after each pause.
        assert FAILURE_THRESHOLD < failing.calls < FAILURE_THRESHOLD + 40
        recovered = []

        class Good:
            def decide(self, observation):
                recovered.append(1)
                return '{"kind":"wait"}'

        while store.breaker().open_until > store.state().tick:
            store.step(MockProvider())
        store.step(Good())
        assert recovered and store.breaker() == BreakerState()


def test_failure_reasons_are_recorded_without_leaking_text(config, tmp_path):
    class Reasoned:
        def decide(self, observation):
            error = RuntimeError("PRIVATE_PROVIDER_SENTINEL")
            error.reason = "timeout"
            raise error

    with Store(tmp_path / "w.sqlite3", config) as store:
        result = store.step(Reasoned())
        ((_, call),) = store.provider_calls()
        assert call["reason"] == "timeout"
        blob = json.dumps([asdict(result), store.events(), store.provider_calls()])
        assert "PRIVATE_PROVIDER_SENTINEL" not in blob


def fake_ollama(contents):
    """Cycle through canned model answers; one token count per call."""
    answers = iter(contents)

    def handler(request):
        content = next(answers, '{"kind":"wait"}')
        return httpx.Response(
            200,
            json={"message": {"content": content}, "prompt_eval_count": 321, "eval_count": 9},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler), trust_env=False)
    return OllamaProvider(OllamaSettings(), client)


def test_telemetry_keeps_tokens_and_rejected_text_for_admin_only(config, tmp_path):
    provider = fake_ollama(['{"kind":"wait"}', "Ik kan dat niet doen. REFUSAL_SENTINEL"])
    with Store(tmp_path / "w.sqlite3", config) as store:
        ok, refused = store.step(provider), store.step(provider)
        calls = dict(store.provider_calls())
        assert ok.accepted and not refused.accepted
        assert calls["decision:0"]["prompt_tokens"] == 321 and calls["decision:0"]["raw"] is None
        assert calls["decision:1"]["reason"] == "invalid_json"
        assert "REFUSAL_SENTINEL" in calls["decision:1"]["raw"]
        assert "REFUSAL_SENTINEL" not in json.dumps([asdict(refused), store.events()])
        assert store.recorded_decisions()[1][2] == ""  # fallback is what replay would see


def test_mock_runs_write_no_telemetry(config, tmp_path):
    with Store(tmp_path / "w.sqlite3", config) as store:
        for _ in range(10):
            store.step(MockProvider())
        assert store.provider_calls() == [] and store.breaker() == BreakerState()


def test_recorded_model_decisions_replay_identically(config, tmp_path):
    answers = [
        '{"kind":"invite","target":"sam"}',
        '{"kind":"accept","conversation_id":"conversation:decision:0"}',
        '{"kind":"say","conversation_id":"conversation:decision:0","text":"Hallo Sam."}',
        "kapot",
        '{"kind":"eat"}',
    ] * 4
    with Store(tmp_path / "live.sqlite3", config) as live:
        provider = fake_ollama(answers)
        for _ in range(len(answers)):
            live.step(provider)
        recorded = live.recorded_decisions()
        live_state, live_events = canonical(asdict(live.state())), live.events()
    with Store(tmp_path / "replay.sqlite3", config) as replay:
        for action_id, actor, proposal in recorded:
            replay.submit(action_id, actor, proposal)
        assert canonical(asdict(replay.state())) == live_state
        assert replay.events() == live_events


def test_write_lock_is_not_held_during_provider_call(config, tmp_path):
    path = tmp_path / "w.sqlite3"
    seen = []

    class Watcher:
        def decide(self, observation):
            # Another process (status, pause) must be able to write while a model is thinking.
            with Store(path) as other:
                other.set_paused(True)
                seen.append(other.state().tick)
            return '{"kind":"wait"}'

    with Store(path, config) as store:
        store.step(Watcher())
        assert seen == [0] and store.paused()


def test_state_change_during_provider_call_discards_the_answer(config, tmp_path):
    path = tmp_path / "w.sqlite3"

    class Racing:
        def decide(self, observation):
            with Store(path) as other:
                other.step(MockProvider())
            return '{"kind":"wait"}'

    with Store(path, config) as store:
        with pytest.raises(ValueError, match="State changed"):
            store.step(Racing())
        assert store.state().decisions == 1  # only the competing decision committed


def test_pause_flag_and_probe_history_persist(config, tmp_path):
    path = tmp_path / "w.sqlite3"
    with Store(path, config) as store:
        assert not store.paused()
        store.set_paused(True)
        assert not store.record_probe({"ollama": "1", "model": "qwen3:8b", "digest": "aaa"})
        assert not store.record_probe({"ollama": "1", "model": "qwen3:8b", "digest": "aaa"})
        assert store.record_probe({"ollama": "1", "model": "qwen3:8b", "digest": "bbb"})
    with Store(path) as store:
        assert store.paused() and len(store.probes()) == 3
        store.set_paused(False)
        assert not store.paused()
