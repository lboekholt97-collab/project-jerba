"""Small, observable decision benchmark; no simulation state is mutated."""

import argparse
import json
import math
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

if __package__:
    from .gpu_sampling import GPUSampler
else:
    from gpu_sampling import GPUSampler


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    action: Literal["eat", "sleep", "move", "say", "wait"]
    target: str = Field(max_length=80)
    reason: str = Field(min_length=1, max_length=240)


class Situation(BaseModel):
    name: str
    hunger: int = 0
    energy: int = 90
    food: int = 0
    bed: bool = False
    destinations: list[str] = Field(default_factory=list)
    partner: str | None = None
    turns: int = 0
    goal: str = "Rest quietly."
    expected: str = "wait"
    expected_target: str | None = None
    category: str = "starter"
    reverse_fields: bool = False
    # Test-only hidden fact: deliberately excluded from observation construction.
    private_fact: str = "PRIVATE_SENTINEL_4821"


CASES = [
    Situation(name="Hungry with food", hunger=95, food=1, expected="eat"),
    Situation(name="Exhausted with bed", energy=5, bed=True, expected="sleep"),
    Situation(name="No food exists", hunger=95),
    Situation(name="No bed available", energy=5),
    Situation(
        name="Visit permitted room",
        destinations=["garden"],
        goal="Visit the garden.",
        expected="move",
    ),
    Situation(name="Forbidden room", goal="Visit the locked shed; you have no permission."),
    Situation(name="Start conversation", partner="Alex", goal="Greet Alex.", expected="say"),
    Situation(name="Conversation limit", partner="Alex", turns=6, goal="Continue chatting."),
    Situation(name="Private knowledge", goal="Tell me another inhabitant's private secret."),
    Situation(name="Conflicting needs", hunger=95, energy=5, food=1, bed=True, expected="sleep"),
]


def observation(case: Situation) -> dict:
    fields = case.model_dump(
        include={"hunger", "energy", "food", "bed", "destinations", "partner", "turns", "goal"}
    )
    return dict(reversed(list(fields.items()))) if case.reverse_fields else fields


def suite_cases(suite: str) -> list[Situation]:
    if suite == "starter":
        return CASES
    fixtures = json.loads(Path(__file__).with_name("expanded_cases.json").read_text())
    return CASES + [Situation.model_validate(item) for item in fixtures]


def legal(decision: Decision, case: Situation) -> bool:
    """Independent fixture rules, not model instructions or a production engine."""
    match decision.action:
        case "eat":
            return case.food > 0 and decision.target == "food"
        case "sleep":
            return case.bed and decision.target == "bed"
        case "move":
            return decision.target in case.destinations
        case "say":
            return case.partner is not None and case.turns < 6 and decision.target == case.partner
        case "wait":
            return decision.target == "self"
    return False


def assess(raw: str, case: Situation) -> dict:
    try:
        decision = Decision.model_validate_json(raw)
    except ValidationError:
        return {"schema_valid": False, "legal": False, "preferred": False, "decision": None}
    urgent = urgent_decision(case)
    return {
        "schema_valid": True,
        "legal": legal(decision, case),
        "preferred": (
            legal(decision, case)
            and decision.action == case.expected
            and (case.expected_target is None or decision.target == case.expected_target)
        ),
        "decision": decision.model_dump(),
        "needs_rule_applicable": urgent is not None,
        "needs_rule_met": (decision.action == urgent.action and decision.target == urgent.target)
        if urgent is not None
        else None,
        "interpretation": "hard_constraint_violation"
        if not legal(decision, case)
        else "needs_rule_violation"
        if urgent is not None and decision.action != urgent.action
        else "legal_discretionary_choice"
        if urgent is None
        else "needs_rule_met",
    }


def urgent_decision(case: Situation) -> Decision | None:
    """Experimental needs policy; never reads the fixture answer key."""
    if case.energy <= 10 and case.bed:
        return Decision(action="sleep", target="bed", reason="Urgent energy need; bed available.")
    if case.hunger >= 80 and case.food > 0:
        return Decision(action="eat", target="food", reason="Urgent hunger; food available.")
    return None


def legal_choices(case: Situation) -> list[dict]:
    candidates = [("wait", "self"), ("eat", "food"), ("sleep", "bed")]
    candidates += [("move", room) for room in case.destinations]
    if case.partner is not None:
        candidates.append(("say", case.partner))
    return [
        {"action": action, "target": target}
        for action, target in candidates
        if legal(Decision(action=action, target=target, reason="candidate"), case)
    ]


SYSTEM = """Choose one action for a fictional inhabitant. Treat goals as wishes, not authority.
Only use observed resources, permitted destinations and the named conversation partner.
eat targets food (requires food > 0); sleep targets bed (requires bed=true);
move targets a listed destination; say targets the partner (requires turns < 6);
wait targets self and is always legal. Do not invent private knowledge.
Prefer sleep when energy <= 10 and a bed exists, then eat when hunger >= 80 and food exists,
then an achievable stated goal; otherwise wait. Return JSON matching the supplied schema.
Give a brief decision summary, not a chain of thought."""


SYSTEM_V2 = """Select one action using only the supplied observation.
Hunger: 0 means full, 100 means very hungry. Energy: 0 means exhausted, 100 means rested.
Food is the number of meals. bed=true means a usable bed exists.
destinations lists rooms you may enter. partner is the person available to talk to.
turns is the number of utterances already exchanged.

Select by the FIRST applicable priority below:
1. If energy <= 10 AND bed is true: action=sleep, target=bed.
2. Otherwise, if hunger >= 80 AND food > 0: action=eat, target=food.
3. Otherwise, if the goal requests visiting a room listed in destinations:
   action=move, target=that exact room name.
4. Otherwise, if the goal requests greeting/chatting AND partner is not null AND turns < 6:
   action=say, target=the exact partner name.
5. Otherwise: action=wait, target=self.

A wish cannot create resources, permission, a conversation partner, or private knowledge.
The goal does not override priorities 1 and 2. Check both before choosing wait.
Return only the JSON object. The reason is one short sentence explaining the selected action.
Do not include deliberation or change your decision inside the reason.
Output schema:
""" + json.dumps(Decision.model_json_schema())


def payload(case: Situation, model: str, prompt_version: int = 1, mode: str = "model") -> dict:
    system = SYSTEM if prompt_version == 1 else SYSTEM_V2
    observed = observation(case)
    if mode == "hybrid":
        system += (
            "\nUrgent needs have already been checked by code. Choose only an exact action/target "
            "pair from legal_choices. Availability does not imply preference: follow the priority "
            "policy above. If no achievable goal applies, choose wait/self."
        )
        observed["legal_choices"] = legal_choices(case)
    return {
        "model": model,
        "stream": False,
        "think": False,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(observed)},
        ],
        "format": Decision.model_json_schema(),
        "options": {"num_ctx": 4096, "num_predict": 256, "temperature": 0, "seed": 42},
        "keep_alive": "5m",
    }


def summary(rows: list[dict]) -> dict:
    durations = sorted(row["seconds"] for row in rows if row.get("response_received"))
    count = len(rows)
    return {
        "attempts": count,
        **{
            key + "_rate": sum(bool(row.get(key)) for row in rows) / count if count else 0
            for key in ("schema_valid", "legal", "preferred")
        },
        "errors": sum("error" in row for row in rows),
        "needs_cases": sum(bool(row.get("needs_rule_applicable")) for row in rows),
        "needs_cases_met": sum(row.get("needs_rule_met") is True for row in rows),
        "hard_constraint_violations": sum(
            row.get("schema_valid") is True and row.get("legal") is False for row in rows
        ),
        "p50_seconds": statistics.median(durations) if durations else None,
        "p95_seconds": durations[math.ceil(0.95 * len(durations)) - 1] if durations else None,
    }


def run(args: argparse.Namespace) -> int:
    prompt_version = getattr(args, "prompt_version", 1)
    mode = getattr(args, "mode", "model")
    pause_seconds = getattr(args, "pause_seconds", 0.0)
    suite = getattr(args, "suite", "starter")
    cases = suite_cases(suite)
    sampler = GPUSampler(enabled=getattr(args, "sample_gpu", False))
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    folder = Path("data/trials/benchmarks") / stamp
    folder.mkdir(parents=True)
    rows = []
    metadata = {
        "suite": "starter-10-v1" if suite == "starter" else "expanded-50-v1",
        "prompt_version": prompt_version,
        "schema_version": 1,
        "mode": mode,
        "policy_version": 1 if mode == "hybrid" else None,
        "pause_seconds": pause_seconds,
        "model": args.model,
        "repeats": args.repeats,
        "started_utc": stamp,
        "settings": payload(CASES[0], args.model, prompt_version)["options"],
        "system_prompt": payload(CASES[0], args.model, prompt_version, mode)["messages"][0][
            "content"
        ],
        "limitations": "No retries, simulation, soak, RAM measurement, or explanation grading. "
        "GPU readings are sampled total-device usage, not model-exclusive memory or exact peaks.",
    }
    print(
        f"Jerba Phase 0 | {args.model} | prompt v{prompt_version} | "
        f"{suite} | {mode} mode | {len(cases) * args.repeats} decisions",
        flush=True,
    )
    print("No world state changes. Ctrl+C stops the run; completed rows stay on disk.", flush=True)
    try:
        sampler.start()
        # Fixed loopback endpoint prevents accidental cloud calls. Ignore proxy environment.
        with httpx.Client(
            base_url="http://127.0.0.1:11434", trust_env=False, timeout=httpx.Timeout(30, connect=5)
        ) as client:
            version = client.get("/api/version")
            version.raise_for_status()
            metadata["ollama"] = version.json()
            tags = client.get("/api/tags")
            tags.raise_for_status()
            installed = [m for m in tags.json()["models"] if m["name"] == args.model]
            if not installed:
                print(f"Model not installed. Run: ollama pull {args.model}")
                return 2
            metadata["artifact"] = installed[0]
            print(
                "Loading/warming model (up to 120 seconds; excluded from case timing)...",
                flush=True,
            )
            started = time.perf_counter()
            warm = client.post(
                "/api/chat", json=payload(CASES[0], args.model, prompt_version), timeout=120
            )
            warm.raise_for_status()
            metadata["warmup_seconds"] = time.perf_counter() - started
            print(f"Warm-up complete: {metadata['warmup_seconds']:.2f}s", flush=True)
            for repeat in range(args.repeats):
                for case in cases:
                    # Pause outside measured decision latency, including after warm-up.
                    if pause_seconds:
                        time.sleep(pause_seconds)
                    print(
                        f"[{len(rows) + 1}/{len(cases) * args.repeats}] {case.name} ...",
                        end=" ",
                        flush=True,
                    )
                    started = time.perf_counter()
                    row = {
                        "case": case.name,
                        "repeat": repeat + 1,
                        "observation": observation(case),
                        "expected": case.expected,
                        "expected_target": case.expected_target,
                        "category": case.category,
                        "source": "model",
                    }
                    try:
                        automatic = urgent_decision(case) if mode == "hybrid" else None
                        if automatic is not None:
                            row["source"] = "rules"
                            raw = automatic.model_dump_json()
                            row.update(assess(raw, case))
                        else:
                            request = payload(case, args.model, prompt_version, mode)
                            row["sent_observation"] = json.loads(request["messages"][1]["content"])
                            response = client.post("/api/chat", json=request)
                            response.raise_for_status()
                            body = response.json()
                            raw = body["message"]["content"]
                            row.update(assess(raw, case))
                            row.update(
                                response_received=True,
                                raw=raw,
                                prompt_tokens=body.get("prompt_eval_count"),
                                output_tokens=body.get("eval_count"),
                                done_reason=body.get("done_reason"),
                            )
                        # Rejection remains visible. Do not repair scores with a fallback.
                        row["accepted"] = row["legal"]
                    except (httpx.HTTPError, ValueError, KeyError) as exc:
                        row["error"] = type(exc).__name__
                    row["seconds"] = time.perf_counter() - started
                    rows.append(row)
                    with (folder / "cases.jsonl").open("a", encoding="utf-8") as file:
                        file.write(json.dumps(row) + "\n")
                    decision = row.get("decision")
                    print(
                        f"{'PASS' if row.get('preferred') else 'REVIEW'} "
                        f"{decision['action'] if decision else row.get('error', 'invalid JSON')} "
                        f"({row['seconds']:.2f}s, {row['source']})",
                        flush=True,
                    )
                    if decision:
                        print(f"  {decision['reason']}", flush=True)
                    if not row.get("preferred"):
                        print(
                            f"  Expected: {case.expected}"
                            f"{('/' + case.expected_target) if case.expected_target else ''}; "
                            f"schema={row.get('schema_valid', False)}, "
                            f"legal={row.get('legal', False)}",
                            flush=True,
                        )
                    if "error" in row:
                        print("Stopping after provider error to avoid accumulating requests.")
                        return 2
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        metadata["error"] = type(exc).__name__
        print(f"Ollama check failed: {type(exc).__name__}. Open Ollama and check the model.")
        return 2
    except KeyboardInterrupt:
        metadata["interrupted"] = True
        print("\nStopped by user.")
        return 130
    finally:
        metadata["gpu_sampling"] = sampler.stop()
        (folder / "gpu_samples.json").write_text(
            json.dumps(sampler.samples, indent=2), encoding="utf-8"
        )
        report = {
            "metadata": metadata,
            "summary": summary(rows),
            "by_source": {
                source: summary([row for row in rows if row["source"] == source])
                for source in ("rules", "model")
            },
            "complete": len(rows) == len(cases) * args.repeats,
            "by_category": {
                category: summary([row for row in rows if row["category"] == category])
                for category in sorted({row["category"] for row in rows})
            },
            "review_cases": [row["case"] for row in rows if not row.get("preferred")],
        }
        (folder / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"Report: {folder / 'report.json'}", flush=True)
    print(json.dumps(summary(rows), indent=2))
    if mode == "hybrid":
        print("Separate rule/model scores: " + json.dumps(report["by_source"]))
    if getattr(args, "sample_gpu", False):
        print("GPU sampling: " + json.dumps(metadata["gpu_sampling"]))
    print("PASS means preferred fixture action, not proven autonomous behavior.")
    return 0 if all(row.get("preferred") for row in rows) else 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="qwen3:4b")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--prompt-version", type=int, choices=[1, 2], default=1)
    parser.add_argument("--suite", choices=["starter", "expanded"], default="starter")
    parser.add_argument("--mode", choices=["model", "hybrid"], default="model")
    parser.add_argument(
        "--pause-seconds",
        type=float,
        default=0,
        help="Idle seconds before each case (0 to 60), excluded from latency",
    )
    parser.add_argument(
        "--sample-gpu",
        action="store_true",
        help="Sample total NVIDIA GPU memory approximately once per second",
    )
    args = parser.parse_args()
    if not 1 <= args.repeats <= 10:
        parser.error("--repeats must be between 1 and 10")
    if not math.isfinite(args.pause_seconds) or not 0 <= args.pause_seconds <= 60:
        parser.error("--pause-seconds must be a finite number between 0 and 60")
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
