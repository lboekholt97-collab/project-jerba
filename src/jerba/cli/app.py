"""Local administrator terminal. No model runtime is imported unless Ollama is selected."""

import argparse
import json
import sqlite3
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.sampling import Sampler
from jerba.adapters.sqlite.store import Store
from jerba.cli.soak import build_report, render, run_loop
from jerba.domain import items, living, tiles
from jerba.domain.world import CONVERSATION_VERSION
from jerba.engine.configuration import WorldConfig
from jerba.engine.needs import urgent_action
from jerba.engine.observations import observe
from jerba.engine.ports import Provider


def status(store: Store) -> str:
    world = store.state()
    milestone = "M1b.1" if world.cognition_version else "M1a"
    if world.cognition_version == CONVERSATION_VERSION:
        milestone = "M1b.2"
    if items.enabled(world):
        milestone = "M2a"
    if living.enabled(world):
        milestone = "M2b"
    if tiles.enabled(world):
        milestone = "M2c"
    lines = [f"{milestone} ADMIN | tick {world.tick} | beslissingen {world.decisions}"]
    if living.enabled(world):
        day, minute, period = living.clock(world)
        lines.append(
            f"Dag {day} | {minute // 60:02}:{minute % 60:02} | {period} | taal {world.language}"
        )
    for actor in sorted(world.inhabitants.values(), key=lambda a: a.id):
        activity = actor.activity
        doing = f"{activity.kind} tot tick {activity.end_tick}" if activity else "vrij"
        position = f" ({actor.position.x},{actor.position.y})" if actor.position else ""
        lines.append(
            f"{actor.name}: {actor.room}{position} | honger {actor.hunger} | "
            f"energie {actor.energy} | {doing}"
        )
        if tiles.enabled(world):
            if activity and activity.kind == "move":
                detail = (
                    f"; blokkades {activity.blocked_attempts}/3"
                    if tiles.blocking(world)
                    else "; inwoners lopen door elkaar heen"
                )
                lines.append(f"  Onderweg naar {activity.target}{detail}")
            last = store.connection.execute(
                "SELECT body FROM events WHERE actor=? ORDER BY sequence DESC", (actor.id,)
            )
            movement = next(
                (
                    e
                    for row in last
                    if (e := json.loads(row[0]))["action"] == "move"
                    and e["kind"] in {"completed", "movement_failed"}
                ),
                None,
            )
            if movement:
                lines.append(f"  Beweging: {movement['kind']} op tick {movement['tick']}")
        if world.cognition_version:
            goal = actor.goal
            description = f"{goal.kind} {goal.target} ({goal.status})" if goal else "geen"
            lines.append(f"  Doel: {description} | herinneringen: {len(actor.memories)}")
        if items.enabled(world):
            lines.append(f"  Draagt: {_items(actor.inventory)}")
        if living.enabled(world):
            lines.append(f"  Vrije tijd: {actor.leisure}/100 | hobby's: {', '.join(actor.hobbies)}")
    for c in world.conversations.values():
        lines.append(
            f"Gesprek {c.id}: {' / '.join(c.participants)} | {c.status} | "
            f"uitspraken {c.turns}/6 | deadline {c.deadline}"
        )
    if items.enabled(world):
        for c in sorted(world.containers.values(), key=lambda c: c.id):
            lines.append(f"{c.name} ({c.room}, {c.owner or 'publiek'}): {_items(c.items)}")
        return "\n".join(lines)
    lines.append(
        "Voedsel: "
        + ", ".join(f"{r.id}={r.food}" for r in sorted(world.rooms.values(), key=lambda r: r.id))
    )
    return "\n".join(lines)


def _items(held: dict[str, int]) -> str:
    return ", ".join(f"{n} {k}" for k, n in sorted(held.items())) or "niets"


def make_provider(kind: str, model: str, store: Store, *, require_model: bool = False) -> Provider:
    if kind == "mock":
        return MockProvider()
    # Imported lazily so the default path never loads an HTTP client or model code.
    from jerba.adapters.providers.ollama import OllamaProvider, OllamaSettings, ProviderError

    provider = OllamaProvider(OllamaSettings(model=model))
    try:
        info = provider.probe()
    except ProviderError as error:
        # Reason code only, never server text.
        if require_model:
            raise ValueError(f"Ollama of model {model} niet beschikbaar ({error.reason})") from None
        print(f"Waarschuwing: Ollama/model niet gecontroleerd ({error.reason}); wachtfallback.")
        return provider
    print("Ollama: " + json.dumps(info))
    if store.record_probe(info):
        print("Waarschuwing: de digest van dit model is veranderd sinds een eerdere run.")
    return provider


def provider_status(store: Store) -> str:
    world = store.state()
    breaker = store.breaker()
    state = (
        f"OPEN tot tick {breaker.open_until}"
        if breaker.open_until > world.tick
        else "dicht (volgende aanroep is gewoon of proef)"
    )
    probes = store.probes()
    calls = store.provider_calls()[-5:]
    lines = [
        f"Gepauzeerd: {'ja' if store.paused() else 'nee'} | tick {world.tick}",
        f"Breaker: {state} | opeenvolgende fouten {breaker.failures}",
        f"Laatste model: {probes[-1] if probes else 'geen run met Ollama opgeslagen'}",
    ]
    lines += [
        f"  {action_id}: {call['reason'] or 'ok'} {call['latency_ms']} ms"
        for action_id, call in calls
    ]
    return "\n".join(lines)


def add_run_options(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--delay", type=float, default=0.25, help="Pauze per beslissing (0..60 seconden)"
    )
    command.add_argument(
        "--model", default="qwen3:8b", help="Ollama-model (alleen met --provider ollama)"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Jerba — fictieve simulatie (M1a-M2a)")
    parser.add_argument("--db", type=Path, default=Path("data/runs/cli/world.sqlite3"))
    parser.add_argument(
        "--config", type=Path, help="Alleen fictieve JSON; moet bij herstart overeenkomen"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    viewer = sub.add_parser("viewer", help="Bekijk een M2c-wereld in de lokale browser")
    viewer.add_argument("--port", type=int, default=8765, help="Lokale HTTP-poort")
    sub.add_parser("status", help="Toon opgeslagen adminstatus zonder tijd te verplaatsen")
    inspection = sub.add_parser("observe", help="Inspecteer de eigen observatie van een inwoner")
    inspection.add_argument("actor", help="Geconfigureerde inwoner-ID, bijvoorbeeld mira")
    run = sub.add_parser("run", help="Start of hervat vanaf opgeslagen tick; Ctrl+C stopt")
    run.add_argument("--steps", type=int, default=20, help="Aantal beslissingen (1..1000000)")
    run.add_argument(
        "--provider",
        choices=("mock", "ollama"),
        default="mock",
        help="Beslisbron; ollama gebruikt uitsluitend een lokale Ollama op 127.0.0.1",
    )
    add_run_options(run)
    sub.add_parser("pause", help="Zet de pauzevlag; een lopende run wacht na de huidige beslissing")
    sub.add_parser("resume", help="Haal de pauzevlag weg")
    sub.add_parser("provider-status", help="Pauze, breaker, laatste model en recente aanroepen")
    sub.add_parser("report", help="Rapport uit opgeslagen telemetrie (fallbacks, latentie, tokens)")
    sub.add_parser("works", help="Toon voltooide creatieve werken (beheerder)")
    export = sub.add_parser("export", help="Exporteer een werk of alle werken als lokale galerie")
    export.add_argument("work", help="Werk-ID of all")
    export.add_argument("--out", type=Path, default=Path("data/runs/works"))
    unload = sub.add_parser("unload", help="Laat Ollama het model uit RAM/VRAM halen")
    unload.add_argument("--model", default="qwen3:8b")
    soak = sub.add_parser("soak", help="Getimede run met Ollama, resource-samples en rapport")
    soak.add_argument("--minutes", type=float, default=120, help="Duur in minuten (1..720)")
    soak.add_argument("--sample-seconds", type=float, default=30, help="Interval resource-sample")
    soak.add_argument("--out", type=Path, help="Uitvoermap (standaard naast de database)")
    add_run_options(soak)
    soak.set_defaults(delay=0.5)
    args = parser.parse_args(argv)
    if args.command == "run" and (not 1 <= args.steps <= 1_000_000 or not 0 <= args.delay <= 60):
        parser.error("Gebruik 1..1000000 stappen en 0..60 seconden pauze")
    if args.command == "soak" and (
        not 1 <= args.minutes <= 720
        or not 0 <= args.delay <= 60
        or not 5 <= args.sample_seconds <= 600
    ):
        parser.error("Gebruik 1..720 minuten, 0..60 seconden pauze en 5..600 seconden sampling")
    needs_db = (
        "status",
        "observe",
        "pause",
        "resume",
        "provider-status",
        "report",
        "works",
        "export",
    )
    if args.command in needs_db and not args.db.is_file():
        parser.error("Geen opgeslagen simulatie; start eerst run")
    if args.command == "unload":
        return unload_model(args.model)
    config = None
    try:
        if args.command == "viewer":
            from jerba.adapters.observer.server import viewer_server

            if not 1 <= args.port <= 65535:
                parser.error("Gebruik een poort tussen 1 en 65535")
            if not args.db.is_file():
                parser.error("Start eerst een M2c-simulatie met deze database")
            with viewer_server(args.db, args.port) as server:
                print(f"Jerba-kijker: http://127.0.0.1:{server.server_port}/", flush=True)
                try:
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass
            return 0
        if args.config is not None or not args.db.exists():
            config_path = (
                args.config or Path(__file__).resolve().parents[3] / "config/worlds/m3b_demo.json"
            )
            config = WorldConfig.model_validate_json(config_path.read_text(encoding="utf-8"))
            if config.private and "private" not in config_path.resolve().parts:
                raise ValueError("Een privéwereld hoort in config/private (buiten Git).")
        with Store(args.db, config) as store:
            if args.command in {"works", "export"}:
                from jerba.adapters.works import export_gallery, export_work

                works = store.state().works
                if args.command == "works":
                    for w in works.values():
                        print(
                            f"{w.id} | {w.maker} | {w.content['title']} | "
                            f"{w.content['medium']} | {w.room} | tick {w.tick}"
                        )
                    if not works:
                        print("Nog geen voltooide werken.")
                elif args.work == "all":
                    print(
                        export_gallery(
                            list(works.values()),
                            args.out,
                            source="Opgeslagen werken; zie rungegevens voor mock/model-herkomst.",
                        )
                    )
                elif args.work in works:
                    print(export_work(works[args.work], args.out))
                else:
                    parser.error("Werk niet gevonden")
                return 0
            if args.command == "observe":
                world = store.state()
                if args.actor not in world.inhabitants:
                    parser.error("Observatie niet beschikbaar")
                print(json.dumps(asdict(observe(world, args.actor)), ensure_ascii=False, indent=2))
                return 0
            if args.command in ("pause", "resume"):
                store.set_paused(args.command == "pause")
                print("Gepauzeerd." if args.command == "pause" else "Hervat.")
                return 0
            if args.command == "provider-status":
                print(provider_status(store))
                return 0
            if args.command == "report":
                print(render(build_report(store)))
                return 0
            if args.command == "run":
                provider = make_provider(args.provider, args.model, store)
                try:
                    run_loop(
                        store,
                        provider,
                        steps=args.steps,
                        deadline=None,
                        delay=args.delay,
                        needs=urgent_action if args.provider == "ollama" else None,
                    )
                except KeyboardInterrupt:
                    print("Gestopt; hervatten gebruikt de laatste gecommitte tick.")
                stats = getattr(provider, "stats", None)
                if stats:
                    print("Provider: " + ", ".join(f"{k}={v}" for k, v in sorted(stats.items())))
            if args.command == "soak":
                return soak_run(store, args)
            print(status(store))
    except (OSError, ValueError, ValidationError, sqlite3.Error) as exc:
        parser.exit(1, f"Simulatie niet gestart/voortgezet: {exc}\n")
    return 0


def unload_model(model: str) -> int:
    from jerba.adapters.providers.ollama import OllamaProvider, OllamaSettings, ProviderError

    try:
        OllamaProvider(OllamaSettings(model=model)).unload()
    except ProviderError as error:
        print(f"Model niet ontladen ({error.reason}).")
        return 1
    print(f"Ollama is gevraagd {model} uit het geheugen te halen.")
    return 0


def soak_run(store: Store, args: argparse.Namespace) -> int:
    out = args.out or args.db.parent / "soak" / datetime.now().strftime("%Y%m%d-%H%M%S")
    provider = make_provider("ollama", args.model, store, require_model=True)
    sampler = Sampler(out / "samples.csv", args.sample_seconds)
    sampler.start()
    print(f"Soak {args.minutes:g} minuten; uitvoer in {out}. Ctrl+C stopt netjes.")
    deadline = time.monotonic() + args.minutes * 60
    try:
        run_loop(
            store,
            provider,
            steps=None,
            deadline=deadline,
            delay=args.delay,
            needs=urgent_action,
        )
    except KeyboardInterrupt:
        print("Soak vroegtijdig gestopt; rapport volgt.")
    finally:
        sampler.stop()
    report = build_report(store, out / "samples.csv")
    (out / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n"
    )
    text = render(report)
    (out / "report.txt").write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
