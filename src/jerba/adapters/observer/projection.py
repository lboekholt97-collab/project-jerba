"""A bounded administrator projection. The reader never opens a writable Store."""

import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from pathlib import Path

from jerba.adapters.sqlite.store import WORLD_ADAPTER
from jerba.domain import living, tiles
from jerba.domain.world import Inhabitant, Room, World

EVENT_WINDOW = 96


def _hidden(world: World, actor: Inhabitant) -> dict:
    """Someone inside a secret room: the viewer learns only who and where (ADR 0013)."""
    return {
        "id": actor.id,
        "name": actor.name,
        "room": actor.room,
        "hidden": True,
        "position": None,
        "activity": None,
        "destination": None,
        "spot": None,
        "walk": None,
        "route": [],
        "approaches": {},
        "needs": {"hunger": actor.hunger, "energy": actor.energy, "leisure": actor.leisure},
    }


def _room(room: Room) -> dict:
    grid = asdict(room.grid)
    if room.secret:
        grid["blocked"], grid["spots"] = [], {}  # interior layout stays private
    return {
        "id": room.id,
        "name": room.name,
        "public": room.public,
        "secret": room.secret,
        "map": asdict(room.map) if room.map else None,
        **grid,
    }


def _inhabitant(world: World, actor: Inhabitant) -> dict:
    assert actor.position is not None
    if world.rooms[actor.room].secret:
        return _hidden(world, actor)
    activity = actor.activity
    route = []
    destination = spot = None
    if activity and activity.kind == "move" and activity.target:
        destination = activity.target
        route = tiles.exit_path(world, actor.id, destination) or []
    elif activity and activity.kind == "go" and activity.target:
        spot = activity.target
        route = tiles.spot_path(world, actor.id, spot) or []
    walking = destination is not None or spot is not None
    # A short walk can start and finish between two polls. Keep its possible
    # approach from this checkpoint so the viewer can match the recorded steps.
    # Keys are neighbor room IDs for doors and "spot:<id>" for spots.
    grid = world.rooms[actor.room].grid
    targets = {} if grid is None or walking else dict(grid.doorways)
    if grid is not None and not walking and tiles.spots_enabled(world):
        targets |= {f"spot:{key}": s.position for key, s in grid.spots.items()}
    approaches = {
        target: [asdict(point) for point in path]
        for target, tile in targets.items()
        if (path := tiles.path(grid, actor.position, tile)) is not None
    }
    return {
        "id": actor.id,
        "name": actor.name,
        "room": actor.room,
        "position": asdict(actor.position),
        "activity": activity.kind if activity else None,
        "destination": destination,
        "spot": spot,
        "walk": activity.action_id if walking else None,
        "route": [asdict(point) for point in route],
        "approaches": approaches,
        "needs": {"hunger": actor.hunger, "energy": actor.energy, "leisure": actor.leisure},
    }


def snapshot(path: Path, since: int | None = None) -> dict | None:
    """Checkpoint and event window share a read transaction; release it before projection."""
    uri = path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
        db.execute("BEGIN")
        cursor = db.execute("SELECT COALESCE(MAX(sequence), 0) FROM events").fetchone()[0]
        if since == cursor:
            return None
        state = db.execute("SELECT state FROM checkpoint WHERE id=1").fetchone()
        rows = db.execute(
            "SELECT sequence, body FROM events ORDER BY sequence DESC LIMIT ?", (EVENT_WINDOW,)
        ).fetchall()
    if state is None:
        raise ValueError("Start eerst de M2c-simulatie.")
    world = WORLD_ADAPTER.validate_json(state[0])
    if not tiles.enabled(world):
        raise ValueError("De kijker vereist een M2c-wereld met tegelposities.")
    events = []
    for sequence, body in reversed(rows):
        event = json.loads(body)
        if event["kind"] not in {"claim", "started", "movement_step", "completed"}:
            continue
        room = world.rooms.get(event["room"])
        # Inside a secret room only entering and leaving are visible from outside.
        if room is not None and room.secret and event["action"] != "move":
            continue
        entry = {key: event[key] for key in ("actor", "room", "tick", "kind", "action")}
        entry["sequence"] = sequence
        if event["action"] in {"move", "go"}:
            entry["walk"] = event["action_id"]
        if event["kind"] == "claim":
            claim = event["claim"]
            if not claim or not claim["recipients"]:
                continue
            entry["text"] = claim["text"]
        events.append(entry)
    day, minute, _ = living.clock(world)
    return {
        "cursor": cursor,
        "oldest": rows[-1][0] if rows else 0,
        "decisions": world.decisions,
        "tick": world.tick,
        "day": day,
        "time": f"{minute // 60:02}:{minute % 60:02}",
        "rooms": [_room(r) for r in world.rooms.values() if r.grid is not None],
        "actors": [_inhabitant(world, a) for a in world.inhabitants.values()],
        "events": events,
    }
