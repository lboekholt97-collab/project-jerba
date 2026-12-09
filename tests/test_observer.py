"""M3a uses the real store and HTTP entry point to observe committed state."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

import pytest

from jerba.adapters.observer.projection import EVENT_WINDOW, snapshot
from jerba.adapters.observer.server import viewer_server
from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.sqlite.store import Store
from jerba.cli.app import main
from jerba.engine.configuration import WorldConfig


@pytest.fixture
def config():
    return WorldConfig.model_validate_json(Path("config/worlds/m2c_demo.json").read_bytes())


@contextmanager
def serving(path):
    with viewer_server(path, 0) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def request(port, path, method="GET", headers=None):
    client = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        client.request(method, path, headers=headers or {})
        response = client.getresponse()
        return response.status, response.read()
    finally:
        client.close()


def test_projection_and_delivered_speech(tmp_path, config):
    path = tmp_path / "demo.sqlite3"
    with Store(path, config) as writer:
        actions = [
            ("lot", {"kind": "wait"}),
            ("mira", {"kind": "invite", "target": "sam"}),
            ("sam", {"kind": "accept", "conversation_id": "conversation:m1"}),
            ("lot", {"kind": "wait"}),
            ("mira", {"kind": "say", "conversation_id": "conversation:m1", "text": "<fictief>"}),
        ]
        for i, (actor, action) in enumerate(actions):
            assert writer.submit(f"m{i}", actor, json.dumps(action)).accepted
        view = snapshot(path)
        assert view["tick"] == writer.state().tick
        claims = [e for e in view["events"] if e["kind"] == "claim"]
        assert [(e["actor"], e["room"], e["text"]) for e in claims] == [
            ("mira", "noord_slaapkamer", "<fictief>")
        ]
        for actor in view["actors"]:
            saved = writer.state().inhabitants[actor["id"]]
            assert actor["position"] == {"x": saved.position.x, "y": saved.position.y}
            assert actor["room"] == saved.room
            assert actor["activity"] == (saved.activity.kind if saved.activity else None)
            assert actor["needs"] == {k: getattr(saved, k) for k in ("energy", "hunger", "leisure")}
        payload = json.dumps(view)
        for private in ["private_note", "memories", "recipients", "proposal", "inventory"]:
            assert private not in payload
        assert all(
            actor.private_note not in payload for actor in writer.state().inhabitants.values()
        )


def test_projected_route_accounts_for_each_step_in_one_commit(tmp_path, config):
    path = tmp_path / "walk.sqlite3"
    with Store(path, config) as writer:
        writer.submit("rest-l", "lot", '{"kind":"sleep"}')
        writer.submit("walk", "mira", '{"kind":"move","target":"noord_woonkamer"}')
        writer.submit("rest-s", "sam", '{"kind":"sleep"}')
        before = snapshot(path)
        walking = next(a for a in before["actors"] if a["id"] == "mira")
        route = walking["route"]
        assert [(p["x"], p["y"]) for p in route] == [(0, 0), (1, 0), (2, 0), (2, 1)]
        writer.submit("rest-m", "mira", '{"kind":"wait"}')
        after = snapshot(path, before["cursor"])
        events = [e for e in after["events"] if e["sequence"] > before["cursor"]]
        steps = [e for e in events if e.get("walk") == walking["walk"]]
        assert [e["kind"] for e in steps] == ["movement_step"] * len(route) + ["completed"]
        arrival = next(a for a in after["actors"] if a["id"] == "mira")
        room = next(r for r in after["rooms"] if r["id"] == steps[-1]["room"])
        assert arrival["position"] == room["doorways"][walking["room"]]


def test_reader_sees_only_committed_state(tmp_path, config):
    path = tmp_path / "commit.sqlite3"
    with Store(path, config) as writer:
        initial = snapshot(path)

        def interrupt(stage):
            assert stage == "before_commit"
            assert snapshot(path) == initial
            raise RuntimeError("interrupt commit")

        with pytest.raises(RuntimeError):
            writer.step(MockProvider(), fault=interrupt)
        assert snapshot(path) == initial


def test_two_clients_and_reopen_match_unwatched_world(tmp_path, config):
    path = tmp_path / "live.sqlite3"
    provider = MockProvider()
    with Store(path, config) as writer, Store(tmp_path / "control.sqlite3", config) as control:
        with serving(path) as port, ThreadPoolExecutor(max_workers=2) as clients:
            for _ in range(10):
                writer.step(provider)
                control.step(provider)
                views = list(clients.map(lambda _: request(port, "/api/world"), range(2)))
                assert views[0] == views[1]
                assert views[0][0] == 200
                assert json.loads(views[0][1]) == snapshot(path)
            last_seen = snapshot(path)["cursor"]
            assert request(port, f"/api/world?since={last_seen}") == (204, b"")
            for asset in ["/", "/viewer.js", "/scene.js", "/neighborhood.js", "/viewer.css"]:
                assert request(port, asset)[0] == 200
            assert request(port, "/api/world", "POST")[0] == 501
            assert request(port, "/api/world", headers={"Host": "outside.test"})[0] == 403
            assert request(port, "/api/world", headers={"Sec-Fetch-Site": "cross-site"})[0] == 403
            assert request(port, "/api/world?since=nope")[0] == 400
            assert request(port, "/config/m2c_demo.json")[0] == 404
        for _ in range(60):
            writer.step(provider)
            control.step(provider)
        with serving(path) as reopened:
            status, body = request(reopened, f"/api/world?since={last_seen}")
            assert status == 200
            view = json.loads(body)
            assert view == snapshot(path)
            assert last_seen < view["oldest"] and len(view["events"]) <= EVENT_WINDOW
        assert writer.state() == control.state()
        assert writer.events() == control.events()
        assert writer.recorded_decisions() == control.recorded_decisions()
        assert [k for k, _ in writer.provider_calls()] == [k for k, _ in control.provider_calls()]


def test_viewer_never_initializes_or_upgrades_a_database(tmp_path):
    path = tmp_path / "missing.sqlite3"
    with pytest.raises(sqlite3.OperationalError):
        snapshot(path)
    with pytest.raises(SystemExit):
        main(["--db", str(path), "viewer"])
    assert not path.exists()
    config = WorldConfig.model_validate_json(Path("tests/fixtures/m1a.json").read_bytes())
    with Store(path, config):
        pass
    before = path.read_bytes()
    with pytest.raises(ValueError, match="M2c"):
        viewer_server(path, 0)
    assert path.read_bytes() == before
