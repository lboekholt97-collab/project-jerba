"""Soak support for M1c: timed run loop, resource sampling and a report from stored telemetry.

Everything here is administrator tooling. Resource sampling uses only the standard library
(ctypes, tasklist, nvidia-smi) and degrades to blank cells when a source is unavailable.
"""

import csv
import ctypes
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from jerba.adapters.providers.mock import Provider
from jerba.adapters.sqlite.store import Store
from jerba.engine.observations import Observation

SAMPLE_FIELDS = (
    "utc",
    "elapsed_s",
    "system_total_mb",
    "system_available_mb",
    "ollama_mb",
    "jerba_mb",
    "gpu_used_mb",
    "gpu_total_mb",
    "gpu_temp_c",
)


class _MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("length", ctypes.c_ulong),
        ("load", ctypes.c_ulong),
        ("total_phys", ctypes.c_ulonglong),
        ("avail_phys", ctypes.c_ulonglong),
        ("total_page", ctypes.c_ulonglong),
        ("avail_page", ctypes.c_ulonglong),
        ("total_virtual", ctypes.c_ulonglong),
        ("avail_virtual", ctypes.c_ulonglong),
        ("avail_extended", ctypes.c_ulonglong),
    ]


def system_memory_mb() -> tuple[int, int] | None:
    if sys.platform != "win32":
        return None
    status = _MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return status.total_phys >> 20, status.avail_phys >> 20


def process_memory_mb(task_filter: str) -> int | None:
    """Summed working set of matching processes via tasklist (Windows); None if none found."""
    try:
        result = subprocess.run(
            ["tasklist", "/FI", task_filter, "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=10,
        )
    except OSError, subprocess.SubprocessError:
        return None
    total, found = 0, False
    for row in csv.reader(result.stdout.splitlines()):
        digits = re.sub(r"\D", "", row[4]) if len(row) >= 5 else ""
        if digits:  # "Mem Usage" is in KB, with locale-specific separators
            total += int(digits)
            found = True
    return total >> 10 if found else None


def gpu_now() -> tuple[int, int, float | None] | None:
    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        used, total, temperature = [v.strip() for v in result.stdout.splitlines()[0].split(",")]
        return int(used), int(total), float(temperature)
    except OSError, ValueError, IndexError, subprocess.SubprocessError:
        return None


class Sampler:
    """Writes one CSV row per interval; a failing source leaves its cells blank."""

    def __init__(self, path: Path, interval: float = 30.0) -> None:
        self.path, self.interval = path, interval
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.started = time.monotonic()
        with self.path.open("w", newline="", encoding="utf-8") as file:
            csv.writer(file).writerow(SAMPLE_FIELDS)
        self.thread.start()

    def row(self) -> list:
        memory = system_memory_mb()
        gpu = gpu_now()
        return [
            datetime.now(UTC).isoformat(timespec="seconds"),
            round(time.monotonic() - self.started),
            memory[0] if memory else "",
            memory[1] if memory else "",
            process_memory_mb("IMAGENAME eq ollama*") or "",
            process_memory_mb(f"PID eq {os.getpid()}") or "",
            gpu[0] if gpu else "",
            gpu[1] if gpu else "",
            gpu[2] if gpu and gpu[2] is not None else "",
        ]

    def _run(self) -> None:
        while True:
            with self.path.open("a", newline="", encoding="utf-8") as file:
                csv.writer(file).writerow(self.row())
            if self.stop_event.wait(self.interval):
                return

    def stop(self) -> None:
        self.stop_event.set()
        self.thread.join(timeout=15)


def run_loop(
    store: Store,
    provider: Provider,
    *,
    steps: int | None,
    deadline: float | None,
    delay: float,
    needs: Callable[[Observation], str | None] | None = None,
    out: Callable[[str], None] = print,
    sleep: Callable[[float], None] | None = None,
) -> int:
    """Step until the step count or monotonic deadline; pause flag holds without stepping."""
    sleep = sleep or time.sleep  # resolved per call so tests and signal handling can replace it
    done, announced = 0, False
    while (steps is None or done < steps) and (deadline is None or time.monotonic() < deadline):
        if store.paused():
            if not announced:
                out("Gepauzeerd; gebruik 'resume' in een andere terminal.")
                announced = True
            sleep(1)
            continue
        announced = False
        result = store.step(provider, needs=needs)
        done += 1
        out(f"tick {result.tick}: {result.actor} {result.action} [{result.action_id}]")
        sleep(delay)
    return done


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(fraction * len(ordered)) - 1)]


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def build_report(store: Store, samples: Path | None = None) -> dict:
    rows = store.connection.execute(
        "SELECT action_id, actor, proposal, outcome FROM decisions ORDER BY rowid"
    ).fetchall()
    calls = dict(store.provider_calls())
    accepted, kinds, reasons = 0, Counter(), Counter()
    engine_rejected = 0
    per_actor: dict[str, list[str]] = {}
    says: list[str] = []
    for action_id, actor, proposal, outcome_json in rows:
        outcome = json.loads(outcome_json)
        reason = calls.get(action_id, {}).get("reason")
        if reason:
            reasons[reason] += 1
        elif not outcome["accepted"]:
            engine_rejected += 1
        if outcome["accepted"]:
            accepted += 1
            kinds[outcome["action"]] += 1
            proposed = json.loads(proposal)
            per_actor.setdefault(actor, []).append(
                f"{proposed['kind']}:{proposed.get('target') or ''}"
            )
            if proposed["kind"] == "say":
                says.append(proposed["text"])
    repeats = {}
    for actor, sequence in per_actor.items():
        longest = current = 1 if sequence else 0
        for previous, item in zip(sequence, sequence[1:]):
            current = current + 1 if item == previous else 1
            longest = max(longest, current)
        same = sum(a == b for a, b in zip(sequence, sequence[1:]))
        kinds_only = [item.split(":")[0] for item in sequence]
        same_kind = sum(a == b for a, b in zip(kinds_only, kinds_only[1:]))
        repeats[actor] = {
            "accepted": len(sequence),
            "same_as_previous_share": round(same / max(1, len(sequence) - 1), 3),
            "same_kind_share": round(same_kind / max(1, len(sequence) - 1), 3),
            "longest_identical_run": longest,
            "kinds": dict(Counter(kinds_only)),
        }
    latency = [
        c["latency_ms"]
        for c in calls.values()
        if c.get("reason") != "breaker_open" and c.get("source") != "rules"
    ]
    tokens = [c["prompt_tokens"] for c in calls.values() if c.get("prompt_tokens") is not None]
    quarter = max(1, len(tokens) // 4)
    world = store.state()
    skipped = reasons.pop("breaker_open", 0)  # skipped calls are not model failures
    by_rules = sum(c.get("source") == "rules" for c in calls.values())
    attempts = len(rows) - skipped - by_rules
    report = {
        "decisions": len(rows),
        "ticks": world.tick,
        "accepted": accepted,
        "engine_rejected": engine_rejected,
        "provider_failures": dict(reasons),
        "model_calls": attempts,
        "rules_decisions": by_rules,
        "provider_failure_share": round(sum(reasons.values()) / max(1, attempts), 3),
        "breaker_skipped_share": round(skipped / max(1, len(rows)), 3),
        "accepted_actions": dict(kinds),
        "repetition": repeats,
        "say_texts": {"total": len(says), "distinct": len(set(says))},
        "latency_ms": {
            "p50": percentile(latency, 0.5),
            "p95": percentile(latency, 0.95),
            "max": max(latency, default=None),
        },
        "prompt_tokens": {
            "mean_first_quarter": _mean(tokens[:quarter]),
            "mean_last_quarter": _mean(tokens[-quarter:]),
            "max": max(tokens, default=None),
        },
        "breaker": {**store.breaker().__dict__, "skipped_calls": skipped},
        "probes": store.probes(),
    }
    if samples is not None and samples.is_file():
        report["resources"] = summarize_samples(samples)
    return report


def summarize_samples(path: Path) -> dict:
    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    def column(name: str) -> list[float]:
        return [float(r[name]) for r in rows if r.get(name)]

    ollama, available = column("ollama_mb"), column("system_available_mb")
    temperature, gpu = column("gpu_temp_c"), column("gpu_used_mb")
    return {
        "samples": len(rows),
        "ollama_mb": {"first": ollama[0] if ollama else None, "peak": max(ollama, default=None)},
        "system_available_mb_min": min(available, default=None),
        "gpu_used_mb_peak": max(gpu, default=None),
        "gpu_temp_c_peak": max(temperature, default=None),
        "jerba_mb_peak": max(column("jerba_mb"), default=None),
    }


def render(report: dict) -> str:
    lines = [
        f"Beslissingen {report['decisions']} | ticks {report['ticks']} | "
        f"geaccepteerd {report['accepted']} | door engine afgewezen {report['engine_rejected']}",
        f"Door regels beslist (urgente behoefte): {report['rules_decisions']}",
        f"Modelaanroepen {report['model_calls']}; fouten (wachtfallback): "
        f"{report['provider_failures'] or 'geen'} = "
        f"{report['provider_failure_share']:.1%} van de aanroepen",
        f"Overgeslagen door breaker: {report['breaker']['skipped_calls']} beslissingen = "
        f"{report['breaker_skipped_share']:.1%} van alle beslissingen",
        f"Geaccepteerde acties: {report['accepted_actions']}",
        f"Uitspraken: {report['say_texts']['total']} totaal, "
        f"{report['say_texts']['distinct']} verschillend",
    ]
    for actor, r in sorted(report["repetition"].items()):
        lines.append(
            f"Herhaling {actor}: {r['same_as_previous_share']:.0%} zelfde actie+doel, "
            f"{r['same_kind_share']:.0%} zelfde soort, langste reeks {r['longest_identical_run']} "
            f"| soorten {r['kinds']}"
        )
    lat, tok = report["latency_ms"], report["prompt_tokens"]
    lines.append(f"Latentie ms: p50 {lat['p50']} | p95 {lat['p95']} | max {lat['max']}")
    lines.append(
        f"Prompttokens: eerste kwart {tok['mean_first_quarter']} -> laatste kwart "
        f"{tok['mean_last_quarter']} | max {tok['max']}"
    )
    lines.append(f"Breaker: {report['breaker']}")
    if "resources" in report:
        lines.append(f"Resources: {report['resources']}")
    for probe in report["probes"][-3:]:
        lines.append(f"Model: {probe}")
    return "\n".join(lines)
