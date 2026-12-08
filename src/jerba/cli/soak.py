"""Soak support for M1c: timed run loop and a report built from stored telemetry.

Administrator tooling. Operating-system resource sampling lives in adapters/sampling.py.
"""

import csv
import json
import math
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from jerba.adapters.sqlite.store import Store
from jerba.domain import tiles
from jerba.domain.world import World
from jerba.engine.configuration import WorldConfig
from jerba.engine.observations import Observation, observe
from jerba.engine.ports import Provider
from jerba.engine.simulation import apply, prepare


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
    event_sequence = store.connection.execute(
        "SELECT COALESCE(MAX(sequence), 0) FROM events"
    ).fetchone()[0]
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
        world = store.state()
        if tiles.enabled(world):
            rows = store.connection.execute(
                "SELECT sequence, body FROM events WHERE sequence>? ORDER BY sequence",
                (event_sequence,),
            )
            for sequence, body in rows:
                event_sequence = sequence
                event = json.loads(body)
                if event["action"] == "move" and event["kind"] in {"completed", "movement_failed"}:
                    out(f"tick {event['tick']}: {event['actor']} {event['room']} {event['kind']}")
            for actor in sorted(world.inhabitants.values(), key=lambda a: a.id):
                p = actor.position
                out(f"  {actor.id}: {actor.room} ({p.x},{p.y})")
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
    creative_calls = sum(c.get("creative_calls", 0) for c in calls.values())
    report = {
        "decisions": len(rows),
        "ticks": world.tick,
        "accepted": accepted,
        "engine_rejected": engine_rejected,
        "provider_failures": dict(reasons),
        "model_calls": attempts,
        "creative_calls": creative_calls,
        "model_requests_total": attempts + creative_calls,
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
    report["behaviour"] = behaviour(store, calls)
    if samples is not None and samples.is_file():
        report["resources"] = summarize_samples(samples)
    return report


def food_units(world: World) -> int:
    """Edible units anywhere: room food (M1) plus containers and inventories (M2a)."""
    units = sum(r.food for r in world.rooms.values())
    for held in [c.items for c in world.containers.values()] + [
        a.inventory for a in world.inhabitants.values()
    ]:
        units += sum(n for k, n in held.items() if world.item_kinds[k].edible)
    return units


def behaviour(store: Store, calls: dict[str, dict]) -> dict:
    """Replay the recorded decisions to see what each model call could have chosen.

    Administrator analysis only. Replay uses the stored decisions, never the model, so it
    reproduces the run exactly (ADR 0006); a mismatch with the checkpoint is reported.
    """
    # Lazy: the schema lives in the Ollama adapter, and mock-only commands never load httpx.
    from jerba.adapters.providers.ollama import action_schema

    row = store.connection.execute("SELECT value FROM metadata WHERE key='initial_config'")
    world = WorldConfig.model_validate_json(row.fetchone()[0]).world()
    offered, chosen = Counter(), Counter()
    hunger_at_eat: list[int] = []
    food = [food_units(world)]
    pairs: Counter[str] = Counter()
    accepted_conversations = 0
    accepted_meals = 0
    for action_id, actor, proposal in store.recorded_decisions():
        prepare(world)
        observation = observe(world, actor)
        by_model = calls.get(action_id, {}).get("source") != "rules"
        if by_model:
            offered.update(
                {b["properties"]["kind"]["enum"][0] for b in action_schema(observation)["anyOf"]}
            )
        outcome, events = apply(world, actor, action_id, proposal)
        if outcome.accepted and by_model:
            chosen[outcome.action] += 1
        if outcome.accepted and outcome.action == "eat":
            hunger_at_eat.append(observation.hunger)
        for event in events:
            if event.kind == "conversation_accepted":
                accepted_conversations += 1
            if event.kind == "meal_accepted":
                accepted_meals += 1
            if event.kind == "claim" and event.claim is not None:
                pairs["/".join(sorted({event.actor, *event.claim.recipients}))] += 1
        food.append(food_units(world))
    threshold = world.rules.eat_min_hunger
    return {
        "replay_matches": asdict(world) == asdict(store.state()),
        "offered_chosen": {k: [offered[k], chosen[k]] for k in sorted(offered | chosen)},
        "food_units": {"start": food[0], "min": min(food), "end": food[-1]},
        "hunger_at_eat": {
            "count": len(hunger_at_eat),
            "min": min(hunger_at_eat, default=None),
            "median": percentile(hunger_at_eat, 0.5),
            "below_threshold": sum(h < threshold for h in hunger_at_eat),
        },
        "conversations_accepted": accepted_conversations,
        "claims_per_pair": dict(sorted(pairs.items())),
        "shared_meals": accepted_meals,
        "completed_works": dict(Counter(w.content["medium"] for w in world.works.values())),
    }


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
    if report.get("creative_calls"):
        lines.append(
            f"Extra ontwerpaanroepen: {report['creative_calls']} | "
            f"HTTP-modelaanroepen totaal: {report['model_requests_total']}"
        )
    lines.append(f"Latentie ms: p50 {lat['p50']} | p95 {lat['p95']} | max {lat['max']}")
    lines.append(
        f"Prompttokens: eerste kwart {tok['mean_first_quarter']} -> laatste kwart "
        f"{tok['mean_last_quarter']} | max {tok['max']}"
    )
    lines.append(f"Breaker: {report['breaker']}")
    if "behaviour" in report:
        b = report["behaviour"]
        pairs = ", ".join(f"{k} {v}/{c}" for k, (v, c) in b["offered_chosen"].items())
        lines.append(f"Mogelijk/gekozen per actie (modelbeslissingen): {pairs}")
        f, h = b["food_units"], b["hunger_at_eat"]
        lines.append(
            f"Voedsel (eenheden): start {f['start']} | minimum {f['min']} | eind {f['end']}"
        )
        lines.append(
            f"Honger bij eten: {h['count']} keer, laagste {h['min']}, mediaan {h['median']}, "
            f"onder de drempel {h['below_threshold']}"
        )
        lines.append(
            f"Gesprekken geaccepteerd: {b['conversations_accepted']} | "
            f"uitspraken per paar: {b['claims_per_pair'] or 'geen'}"
        )
        if b.get("completed_works") or b.get("shared_meals"):
            lines.append(f"Samen gegeten: {b['shared_meals']} | werken: {b['completed_works']}")
        if not b["replay_matches"]:
            lines.append("LET OP: replay komt niet overeen met de opgeslagen toestand.")
    if "resources" in report:
        lines.append(f"Resources: {report['resources']}")
    for probe in report["probes"][-3:]:
        lines.append(f"Model: {probe}")
    return "\n".join(lines)
