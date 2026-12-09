import json
import subprocess
import time
from argparse import Namespace
from pathlib import Path

import httpx
import pytest

from jerba.adapters import sampling
from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.providers.ollama import OllamaProvider, OllamaSettings, ProviderError
from jerba.adapters.sqlite.store import Store
from jerba.cli import app as cli
from jerba.cli import soak
from jerba.engine.configuration import WorldConfig


@pytest.fixture
def config():
    return WorldConfig.model_validate_json(
        Path("tests/fixtures/m1b2.json").read_text(encoding="utf-8")
    )


def fake_ollama(contents, latency_tokens=300):
    answers = iter(contents)

    def handler(request):
        content = next(answers, '{"kind":"wait"}')
        return httpx.Response(
            200,
            json={
                "message": {"content": content},
                "prompt_eval_count": latency_tokens,
                "eval_count": 5,
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler), trust_env=False)
    return OllamaProvider(OllamaSettings(), client)


def test_run_loop_counts_steps_and_holds_while_paused(config, tmp_path):
    messages, naps = [], []
    with Store(tmp_path / "w.sqlite3", config) as store:
        store.set_paused(True)

        def sleep(seconds):
            naps.append(seconds)
            if len(naps) == 2:
                store.set_paused(False)  # resume from "another terminal"

        done = soak.run_loop(
            store,
            MockProvider(),
            steps=3,
            deadline=None,
            delay=0,
            out=messages.append,
            sleep=sleep,
        )
        assert done == 3 and store.state().decisions == 3
    assert sum("Gepauzeerd" in m for m in messages) == 1  # announced once, not every second
    assert naps[:2] == [1, 1]


def test_run_loop_stops_at_deadline(config, tmp_path):
    with Store(tmp_path / "w.sqlite3", config) as store:
        past = time.monotonic() - 1
        assert soak.run_loop(store, MockProvider(), steps=None, deadline=past, delay=0) == 0
        assert store.state().decisions == 0


def test_percentile_nearest_rank():
    assert soak.percentile([], 0.5) is None
    assert soak.percentile([5], 0.95) == 5
    assert soak.percentile(list(range(1, 101)), 0.5) == 50
    assert soak.percentile(list(range(1, 101)), 0.95) == 95


def test_report_from_stored_telemetry(config, tmp_path):
    answers = ['{"kind":"wait"}'] * 3 + ["kapot", "Nee, dat doe ik niet."] + ['{"kind":"wait"}'] * 3
    provider = fake_ollama(answers)
    with Store(tmp_path / "w.sqlite3", config) as store:
        store.record_probe({"ollama": "1.0", "model": "qwen3:8b", "digest": "abc"})
        for _ in range(len(answers)):
            store.step(provider)
        report = soak.build_report(store)
        text = soak.render(report)
    assert report["decisions"] == 8
    assert report["provider_failures"] == {"invalid_json": 2}
    assert report["provider_failure_share"] == 0.25
    assert report["accepted"] == 6 and report["engine_rejected"] == 0
    assert report["prompt_tokens"]["max"] == 300 and report["latency_ms"]["p95"] is not None
    assert report["repetition"]["mira"]["longest_identical_run"] >= 1
    assert "invalid_json" in text and "25.0%" in text and "abc" in text
    assert "Nee, dat doe ik niet." not in text  # rejected model text stays in the database


def test_report_for_mock_world_has_no_provider_data(config, tmp_path):
    with Store(tmp_path / "w.sqlite3", config) as store:
        for _ in range(8):
            store.step(MockProvider())
        report = soak.build_report(store)
    assert report["provider_failures"] == {} and report["latency_ms"]["p50"] is None
    assert report["say_texts"]["total"] > 0
    assert report["say_texts"]["distinct"] <= report["say_texts"]["total"]


def test_process_memory_parses_localized_tasklist(monkeypatch):
    stdout = (
        '"ollama.exe","1234","Console","1","1.234.567 K"\n'
        '"ollama app.exe","99","Console","1","10.240 K"\n'
    )
    monkeypatch.setattr(
        sampling.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout, "")
    )
    assert sampling.process_memory_mb("IMAGENAME eq ollama*") == (1234567 + 10240) >> 10
    info = "INFO: Er zijn geen taken actief die voldoen aan de opgegeven criteria."
    monkeypatch.setattr(
        sampling.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, info, "")
    )
    assert sampling.process_memory_mb("IMAGENAME eq ollama*") is None

    def missing(*a, **k):
        raise FileNotFoundError

    monkeypatch.setattr(sampling.subprocess, "run", missing)
    assert sampling.process_memory_mb("x") is None and sampling.gpu_now() is None


def test_sampler_writes_header_and_rows_with_blank_unavailable_sources(monkeypatch, tmp_path):
    monkeypatch.setattr(sampling, "system_memory_mb", lambda: (16000, 9000))
    monkeypatch.setattr(sampling, "process_memory_mb", lambda f: 5000 if "ollama" in f else None)
    monkeypatch.setattr(sampling, "gpu_now", lambda: None)
    path = tmp_path / "out" / "samples.csv"
    sampler = sampling.Sampler(path, interval=0.05)
    sampler.start()
    time.sleep(0.2)
    sampler.stop()
    summary = soak.summarize_samples(path)
    assert summary["samples"] >= 2
    assert summary["ollama_mb"]["peak"] == 5000 and summary["system_available_mb_min"] == 9000
    assert summary["gpu_temp_c_peak"] is None and summary["jerba_mb_peak"] is None


def run_cli(monkeypatch, tmp_path, *args):
    monkeypatch.chdir(Path(__file__).resolve().parents[1])
    return cli.main(["--db", str(tmp_path / "w.sqlite3"), *args])


def test_cli_pause_resume_status_and_report(monkeypatch, tmp_path, capsys):
    assert (
        run_cli(
            monkeypatch,
            tmp_path,
            "--config",
            "tests/fixtures/m1b2.json",
            "run",
            "--steps",
            "4",
            "--delay",
            "0",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli(monkeypatch, tmp_path, "pause") == 0
    run_cli(monkeypatch, tmp_path, "provider-status")
    assert "Gepauzeerd: ja" in capsys.readouterr().out
    assert run_cli(monkeypatch, tmp_path, "resume") == 0
    run_cli(monkeypatch, tmp_path, "provider-status")
    assert "Gepauzeerd: nee" in capsys.readouterr().out
    assert run_cli(monkeypatch, tmp_path, "report") == 0
    assert "Beslissingen 4" in capsys.readouterr().out


def test_cli_commands_that_need_a_world_refuse_without_one(monkeypatch, tmp_path):
    for command in ("pause", "resume", "provider-status", "report"):
        with pytest.raises(SystemExit) as caught:
            run_cli(monkeypatch, tmp_path, command)
        assert caught.value.code == 2


def test_soak_refuses_to_start_without_a_model(monkeypatch, tmp_path):
    def unreachable(self):
        raise ProviderError("unreachable")

    monkeypatch.setattr(OllamaProvider, "probe", unreachable)
    with pytest.raises(SystemExit) as caught:
        run_cli(
            monkeypatch, tmp_path, "--config", "tests/fixtures/m1b2.json", "soak", "--minutes", "1"
        )
    assert caught.value.code == 1
    with Store(tmp_path / "w.sqlite3") as store:
        assert store.state().decisions == 0  # a soak without a model would prove nothing


def test_run_with_unreachable_ollama_warns_and_waits(monkeypatch, tmp_path, capsys):
    def unreachable(self):
        raise ProviderError("unreachable")

    monkeypatch.setattr(OllamaProvider, "probe", unreachable)
    monkeypatch.setattr(
        OllamaProvider,
        "decide",
        lambda self, o: (_ for _ in ()).throw(ProviderError("unreachable")),
    )
    code = run_cli(
        monkeypatch,
        tmp_path,
        "--config", "tests/fixtures/m1b2.json",
        "run", "--provider", "ollama", "--steps", "2", "--delay", "0",
    )  # fmt: skip
    out = capsys.readouterr().out
    assert code == 0 and "wachtfallback" in out and "decisions=2" not in out
    with Store(tmp_path / "w.sqlite3") as store:
        assert store.state().decisions == 2


def test_unload_calls_ollama_once(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(OllamaProvider, "unload", lambda self: calls.append(self.settings.model))
    assert run_cli(monkeypatch, tmp_path, "unload", "--model", "qwen3:4b") == 0
    assert calls == ["qwen3:4b"]


def test_soak_run_writes_samples_and_reports_even_when_interrupted(monkeypatch, tmp_path):
    class QuietSampler(sampling.Sampler):
        def row(self):
            return ["t", 0, 16000, 9000, 5000, 100, 4000, 8000, 55]

    config = WorldConfig.model_validate_json(
        Path("tests/fixtures/m1b2.json").read_text(encoding="utf-8")
    )
    provider = fake_ollama(['{"kind":"wait"}'] * 50)
    monkeypatch.setattr(cli, "make_provider", lambda *a, **k: provider)
    monkeypatch.setattr(cli, "Sampler", QuietSampler)
    out = tmp_path / "soak"
    args = Namespace(
        minutes=0.005, delay=0, sample_seconds=5, out=out, model="qwen3:8b", db=tmp_path / "w.db"
    )
    with Store(tmp_path / "w.db", config) as store:
        assert cli.soak_run(store, args) == 0
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["decisions"] > 0 and report["resources"]["gpu_temp_c_peak"] == 55
    assert "Beslissingen" in (out / "report.txt").read_text(encoding="utf-8")


def test_report_separates_model_failures_from_breaker_skips(config, tmp_path):
    class Down:
        def decide(self, observation):
            raise TimeoutError("x")

    with Store(tmp_path / "w.sqlite3", config) as store:
        for _ in range(12):
            store.step(Down())
        report = soak.build_report(store)
        text = soak.render(report)
    skipped = report["breaker"]["skipped_calls"]
    assert report["decisions"] == 12 and skipped > 0
    assert report["model_calls"] == 12 - skipped
    assert report["provider_failures"] == {"exception": report["model_calls"]}
    assert report["provider_failure_share"] == 1.0  # every real attempt failed
    assert report["breaker_skipped_share"] == round(skipped / 12, 3)
    assert "breaker_open" not in report["provider_failures"] and "Overgeslagen" in text


def test_repetition_counts_kind_even_when_the_target_alternates(config, tmp_path):
    moves = ['{"kind":"move","target":"mira_home"}', '{"kind":"move","target":"square"}'] * 6
    provider = fake_ollama(moves)
    with Store(tmp_path / "w.sqlite3", config) as store:
        for _ in range(len(moves)):
            store.step(provider)
        repeats = soak.build_report(store)["repetition"]
    # The rehearsal showed pure ping-pong that "same action+target" reported as 0%.
    assert any(r["same_kind_share"] > 0.5 for r in repeats.values())
    assert all("move" in r["kinds"] for r in repeats.values() if r["accepted"])


def test_ollama_memory_includes_the_model_runner(monkeypatch):
    sizes = {"IMAGENAME eq ollama*": 125, "IMAGENAME eq llama-server*": 5235}
    monkeypatch.setattr(sampling, "process_memory_mb", lambda f: sizes.get(f))
    assert sampling.ollama_memory_mb() == 5360
    monkeypatch.setattr(sampling, "process_memory_mb", lambda f: None)
    assert sampling.ollama_memory_mb() is None
