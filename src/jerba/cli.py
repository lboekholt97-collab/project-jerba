"""Local administrator terminal for M1a. No model runtime is imported."""

import argparse
import json
import sqlite3
import time
from dataclasses import asdict
from pathlib import Path

from pydantic import ValidationError

from jerba.configuration import WorldConfig
from jerba.domain import CONVERSATION_VERSION
from jerba.mock_provider import MockProvider, Provider
from jerba.observations import observe
from jerba.persistence import Store


def status(store: Store) -> str:
    world = store.state()
    milestone = "M1b.1" if world.cognition_version else "M1a"
    if world.cognition_version == CONVERSATION_VERSION:
        milestone = "M1b.2"
    lines = [f"{milestone} ADMIN | tick {world.tick} | beslissingen {world.decisions}"]
    for actor in sorted(world.inhabitants.values(), key=lambda a: a.id):
        activity = actor.activity
        doing = f"{activity.kind} tot tick {activity.end_tick}" if activity else "vrij"
        lines.append(
            f"{actor.name}: {actor.room} | honger {actor.hunger} | energie {actor.energy} | {doing}"
        )
        if world.cognition_version:
            goal = actor.goal
            description = f"{goal.kind} {goal.target} ({goal.status})" if goal else "geen"
            lines.append(f"  Doel: {description} | herinneringen: {len(actor.memories)}")
    for c in world.conversations.values():
        lines.append(
            f"Gesprek {c.id}: {' / '.join(c.participants)} | {c.status} | "
            f"uitspraken {c.turns}/6 | deadline {c.deadline}"
        )
    lines.append(
        "Voedsel: "
        + ", ".join(f"{r.id}={r.food}" for r in sorted(world.rooms.values(), key=lambda r: r.id))
    )
    return "\n".join(lines)


def make_provider(kind: str, model: str) -> Provider:
    if kind == "mock":
        return MockProvider()
    # Imported lazily so the default path never loads an HTTP client or model code.
    from jerba.ollama_provider import OllamaProvider, OllamaSettings, ProviderError

    provider = OllamaProvider(OllamaSettings(model=model))
    try:
        print("Ollama: " + json.dumps(provider.probe()))
    except ProviderError as error:
        # Not fatal: failures fall back to waiting. Reason code only, never server text.
        print(f"Waarschuwing: Ollama/model niet gecontroleerd ({error.reason}); wachtfallback.")
    return provider


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Jerba M1a — fictieve mocksimulatie")
    parser.add_argument("--db", type=Path, default=Path("data/m1a/world.sqlite3"))
    parser.add_argument(
        "--config", type=Path, help="Alleen fictieve JSON; moet bij herstart overeenkomen"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="Toon opgeslagen adminstatus zonder tijd te verplaatsen")
    inspection = sub.add_parser("observe", help="Inspecteer de eigen observatie van een inwoner")
    inspection.add_argument("actor", help="Geconfigureerde inwoner-ID, bijvoorbeeld mira")
    run = sub.add_parser("run", help="Start of hervat vanaf opgeslagen tick; Ctrl+C stopt")
    run.add_argument("--steps", type=int, default=20, help="Aantal beslissingen (1..1000000)")
    run.add_argument(
        "--delay", type=float, default=0.25, help="Pauze per beslissing (0..60 seconden)"
    )
    run.add_argument(
        "--provider",
        choices=("mock", "ollama"),
        default="mock",
        help="Beslisbron; ollama gebruikt uitsluitend een lokale Ollama op 127.0.0.1",
    )
    run.add_argument(
        "--model", default="qwen3:8b", help="Ollama-model (alleen met --provider ollama)"
    )
    args = parser.parse_args(argv)
    if args.command == "run" and (not 1 <= args.steps <= 1_000_000 or not 0 <= args.delay <= 60):
        parser.error("Gebruik 1..1000000 stappen en 0..60 seconden pauze")
    if args.command in ("status", "observe") and not args.db.is_file():
        parser.error("Geen opgeslagen simulatie; start eerst run")
    config = None
    try:
        if args.config is not None or not args.db.exists():
            config_path = args.config or Path(__file__).resolve().parents[2] / "config/m1a.json"
            config = WorldConfig.model_validate_json(config_path.read_text(encoding="utf-8"))
        with Store(args.db, config) as store:
            if args.command == "observe":
                world = store.state()
                if args.actor not in world.inhabitants:
                    parser.error("Observatie niet beschikbaar")
                print(json.dumps(asdict(observe(world, args.actor)), ensure_ascii=False, indent=2))
                return 0
            if args.command == "run":
                provider = make_provider(args.provider, args.model)
                try:
                    for _ in range(args.steps):
                        result = store.step(provider)
                        print(
                            f"tick {result.tick}: {result.actor} "
                            f"{result.action} [{result.action_id}]"
                        )
                        time.sleep(args.delay)
                except KeyboardInterrupt:
                    print("Gestopt; hervatten gebruikt de laatste gecommitte tick.")
                stats = getattr(provider, "stats", None)
                if stats:
                    print("Provider: " + ", ".join(f"{k}={v}" for k, v in sorted(stats.items())))
            print(status(store))
    except (OSError, ValueError, ValidationError, sqlite3.Error) as exc:
        parser.exit(1, f"Simulatie niet gestart/voortgezet: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
