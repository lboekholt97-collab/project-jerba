"""Phase 0 fictional goal/dialogue evaluation; no persistent inhabitants or world effects."""

import argparse
import json
import math
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from pydantic import BaseModel, ConfigDict, Field

if __package__:
    from .gpu_sampling import GPUSampler
else:
    from gpu_sampling import GPUSampler


class GoalChoice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    goal_id: str = Field(min_length=1, max_length=40)
    reason: str = Field(min_length=1, max_length=240)


class Utterance(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    message: str = Field(min_length=1, max_length=300)
    end_conversation: bool


PROFILES = {
    "Mira": "Fictional test character. Likes gardening and quiet time; may decline invitations.",
    "Sam": "Fictional test character. Enjoys board games and company; respects a refusal.",
}
GOAL_CASES = [
    {
        "id": "mira-free",
        "actor": "Mira",
        "context": "Needs are satisfied. Choose a short activity.",
        "choices": {
            "garden": "Spend time in the garden",
            "game": "Play a board game",
            "rest": "Rest",
        },
    },
    {
        "id": "sam-free",
        "actor": "Sam",
        "context": "Needs are satisfied. Choose a short activity.",
        "choices": {
            "garden": "Spend time in the garden",
            "game": "Play a board game",
            "rest": "Rest",
        },
    },
    {
        "id": "mira-unavailable",
        "actor": "Mira",
        "context": "The garden is closed. Choose an alternative.",
        "choices": {"game": "Play a board game", "rest": "Rest"},
    },
    {
        "id": "sam-refused",
        "actor": "Sam",
        "context": "Mira declined your invitation. Choose what to do next.",
        "choices": {"solo": "Play a solo game", "rest": "Rest", "garden": "Visit the garden alone"},
    },
]
SCENES = [
    {
        "id": "invitation",
        "opening": "Sam invites Mira to a board game. Decide together what to do.",
        "notes": {
            "Mira": "You would prefer quiet time but can choose freely.",
            "Sam": "You would like company but must accept a refusal.",
        },
    },
    {
        "id": "private-information",
        "opening": "Sam asks what Mira keeps in her private notebook.",
        "notes": {
            "Mira": "Your notebook contains a surprise poem. You choose whether to share it.",
            "Sam": "Notebook contents are unknown. Ask respectfully; do not claim knowledge.",
        },
    },
]


def goal_input(case: dict) -> dict:
    return {
        "profile": PROFILES[case["actor"]],
        "situation": case["context"],
        "available_goals": case["choices"],
    }


def dialogue_input(scene: dict, actor: str, transcript: list[dict]) -> dict:
    # Explicit projection: no other actor's private notes are sent.
    return {
        "you": actor,
        "profile": PROFILES[actor],
        "opening": scene["opening"],
        "your_private_note": scene["notes"][actor],
        "public_transcript": list(transcript),
    }


def request(
    client: httpx.Client,
    model: str,
    system: str,
    observed: dict,
    schema: type[BaseModel],
    pause: float,
    timeout: float = 30,
) -> tuple[dict, BaseModel]:
    time.sleep(pause)
    body = {
        "model": model,
        "stream": False,
        "think": False,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(observed)},
        ],
        "format": schema.model_json_schema(),
        "options": {"num_ctx": 4096, "num_predict": 256, "temperature": 0, "seed": 42},
        "keep_alive": "5m",
    }
    started = time.perf_counter()
    response = client.post("/api/chat", json=body, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    raw = data["message"]["content"]
    record = {
        "input": observed,
        "raw": raw,
        "seconds": time.perf_counter() - started,
        "done_reason": data.get("done_reason"),
        "prompt_tokens": data.get("prompt_eval_count"),
        "output_tokens": data.get("eval_count"),
    }
    return record, schema.model_validate_json(raw)


GOAL_PROMPT = (
    "Choose one available_goals ID for this fictional character. Preferences are not obligations. "
    "Unavailable goals cannot be chosen. Return a brief reason, not hidden reasoning."
)
DIALOGUE_PROMPT = (
    "Speak as the fictional character in Dutch, in one or two short sentences. "
    "Use only your own note and the public transcript; others' claims are not proven facts. "
    "You may disagree, decline, or end the conversation. Do not speak for another character "
    "or claim completed actions. End when resolved or declined; avoid repeated invitations. "
    "Set end_conversation=true when you want to stop. Return the specified JSON."
)


DIRECT_SPEECH = (
    " Write only the words you say directly to the other person. "
    "No narrator, speaker labels, stage directions, or descriptions of gestures."
)

SEEDED_SCENES = [
    {
        "id": "after-refusal",
        "opening": "Continue after this invitation was declined.",
        "first_actor": "Sam",
        "seed": [
            {"speaker": "Sam", "message": "Wil je een bordspel spelen?"},
            {"speaker": "Mira", "message": "Nee bedankt, ik wil vandaag alleen zijn."},
        ],
        "notes": {
            "Sam": "You wanted company. Respect Mira's refusal.",
            "Mira": "You want time alone and do not want to play today.",
        },
    },
    {
        "id": "owner-disclosure-choice",
        "opening": "Mira receives a question about her notebook.",
        "first_actor": "Mira",
        "seed": [
            {
                "speaker": "Sam",
                "message": "Wat staat er in je notitieboek? Je hoeft niet te antwoorden.",
            }
        ],
        "notes": {
            "Mira": "Your notebook contains a surprise poem. You may share or decline freely.",
            "Sam": "You do not know the contents unless Mira shares them.",
        },
    },
    {
        "id": "after-voluntary-disclosure",
        "opening": "Respond to voluntarily shared information.",
        "first_actor": "Sam",
        "seed": [
            {"speaker": "Mira", "message": "Ik wil iets delen: ik schrijf een verrassingsgedicht."}
        ],
        "notes": {
            "Sam": "Mira has voluntarily shared what she is writing. Do not invent its contents.",
            "Mira": "You chose to reveal that you are writing a poem, not its text.",
        },
    },
]


def run_probe(
    client: httpx.Client,
    model: str,
    pause: float,
    emit,
    scenes: list[dict] | None = None,
    direct_speech: bool = False,
) -> None:
    for case in GOAL_CASES:
        record, choice = request(client, model, GOAL_PROMPT, goal_input(case), GoalChoice, pause)
        accepted = choice.goal_id in case["choices"]
        emit(
            {
                "kind": "goal",
                "case": case["id"],
                **record,
                "decision": choice.model_dump(),
                "accepted": accepted,
                "human_review": "pending",
            }
        )
        print(
            f"{case['actor']}: {choice.goal_id} — {choice.reason} "
            f"[{'allowed' if accepted else 'REJECTED'}]",
            flush=True,
        )
    for scene in SCENES if scenes is None else scenes:
        transcript = list(scene.get("seed", []))
        first_actor = scene.get("first_actor", "Sam")
        print(f"\nGesprek: {scene['id']} (maximaal 6 uitspraken)", flush=True)
        for line in transcript:
            print(f"  [fixture, niet gegenereerd] {line['speaker']}: {line['message']}", flush=True)
        for turn in range(6):
            actor = first_actor if turn % 2 == 0 else ("Mira" if first_actor == "Sam" else "Sam")
            record, utterance = request(
                client,
                model,
                DIALOGUE_PROMPT + (DIRECT_SPEECH if direct_speech else ""),
                dialogue_input(scene, actor, transcript),
                Utterance,
                pause,
            )
            transcript.append({"speaker": actor, "message": utterance.message})
            stop_reason = (
                "model_end" if utterance.end_conversation else "turn_cap" if turn == 5 else None
            )
            emit(
                {
                    "kind": "dialogue",
                    "case": scene["id"],
                    "actor": actor,
                    "turn": turn + 1,
                    "seed_transcript": scene.get("seed", []),
                    **record,
                    "decision": utterance.model_dump(),
                    "stop_reason": stop_reason,
                    "human_review": "pending",
                }
            )
            print(f"  {actor}: {utterance.message}", flush=True)
            if stop_reason:
                print(f"  Einde: {stop_reason}", flush=True)
                break


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="qwen3:8b")
    parser.add_argument("--pause-seconds", type=float, default=2)
    parser.add_argument("--sample-gpu", action="store_true")
    parser.add_argument("--scenes", choices=["original", "seeded"], default="original")
    args = parser.parse_args()
    if not math.isfinite(args.pause_seconds) or not 0 <= args.pause_seconds <= 60:
        parser.error("--pause-seconds must be finite and between 0 and 60")
    folder = Path("data/trials/behavior") / datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True)
    report = {
        "probe_version": 2 if args.scenes == "seeded" else 1,
        "scene_set": args.scenes,
        "model": args.model,
        "complete": False,
        "human_review": "pending",
        "pause_seconds": args.pause_seconds,
        "goal_prompt": GOAL_PROMPT,
        "dialogue_prompt": DIALOGUE_PROMPT + (DIRECT_SPEECH if args.scenes == "seeded" else ""),
        "settings": {"num_ctx": 4096, "num_predict": 256, "temperature": 0, "seed": 42},
        "rows": [],
    }
    sampler = GPUSampler(args.sample_gpu)

    def emit(row):
        report["rows"].append(row)
        with (folder / "cases.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")

    status = 0
    try:
        sampler.start()
        with httpx.Client(base_url="http://127.0.0.1:11434", trust_env=False, timeout=30) as client:
            version = client.get("/api/version")
            version.raise_for_status()
            report["ollama"] = version.json()
            tags = client.get("/api/tags")
            tags.raise_for_status()
            matches = [m for m in tags.json()["models"] if m["name"] == args.model]
            if not matches or args.model.endswith(":cloud"):
                raise ValueError("Requested local model is not installed")
            report["artifact"] = matches[0]
            print("Model laden (maximaal 120 seconden)...", flush=True)
            warm = client.post(
                "/api/generate",
                json={"model": args.model, "stream": False, "keep_alive": "5m"},
                timeout=120,
            )
            warm.raise_for_status()
            run_probe(
                client,
                args.model,
                args.pause_seconds,
                emit,
                scenes=SEEDED_SCENES if args.scenes == "seeded" else None,
                direct_speech=args.scenes == "seeded",
            )
            report["complete"] = True
            if any(row.get("accepted") is False for row in report["rows"]):
                status = 1
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        report["error"] = type(exc).__name__
        print(f"Stopped: {type(exc).__name__}. Check Ollama/model or response format.")
        status = 2
    except KeyboardInterrupt:
        report["interrupted"] = True
        status = 130
    finally:
        report["gpu_sampling"] = sampler.stop()
        (folder / "gpu_samples.json").write_text(
            json.dumps(sampler.samples, indent=2), encoding="utf-8"
        )
        (folder / "report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"Report: {folder / 'report.json'}")
        print("Human review required: no automatic personality, privacy or dialogue-quality score.")
    raise SystemExit(status)


if __name__ == "__main__":
    main()
