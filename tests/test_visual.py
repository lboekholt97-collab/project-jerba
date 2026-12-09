"""ADR 0013: secret rooms stay closed to the viewer, and pictures come only from asset folders."""

import json
from pathlib import Path

import pytest
from PIL import Image
from pydantic import ValidationError

from jerba.adapters.observer.projection import snapshot
from jerba.adapters.observer.server import Pictures
from jerba.adapters.providers.mock import MockProvider
from jerba.adapters.sqlite.store import Store
from jerba.cli.app import main
from jerba.engine.configuration import WorldConfig
from jerba.tools import assets


@pytest.fixture
def raw():
    return json.loads(Path("config/worlds/buurt.json").read_text("utf-8"))


def test_viewer_cannot_look_inside_a_secret_room(raw, tmp_path):
    noor = next(i for i in raw["inhabitants"] if i["id"] == "noor")
    noor["room"], noor["position"] = "d_schuur", {"x": 1, "y": 1}
    path = tmp_path / "shed.sqlite3"
    with Store(path, WorldConfig.model_validate(raw)) as store:
        for _ in range(40):
            store.step(MockProvider())
            view = snapshot(path)
            shed = next(r for r in view["rooms"] if r["id"] == "d_schuur")
            assert shed["secret"] and shed["blocked"] == [] and shed["spots"] == {}
            for actor in view["actors"]:
                if actor["room"] == "d_schuur":
                    assert actor["hidden"] and actor["position"] is None
                    assert actor["activity"] is None and actor["approaches"] == {}
            inside = [e for e in view["events"] if e["room"] == "d_schuur"]
            assert all(e["action"] == "move" and "text" not in e for e in inside)
            assert "werkbank" not in json.dumps(view)
        # The rules still see the workbench; only the projection hides it.
        assert store.state().rooms["d_schuur"].grid.spots["werkbank"]


def test_secret_and_private_configuration_rules(raw):
    with pytest.raises(ValidationError, match="secret room cannot be public"):
        WorldConfig.model_validate(_with(raw, "d_schuur", public=True))
    with pytest.raises(ValidationError, match="must be marked private"):
        WorldConfig.model_validate({**raw, "fictional": False})
    assert WorldConfig.model_validate({**raw, "fictional": False, "private": True}).private


def _with(raw, room_id, **changes):
    rooms = [{**r, **changes} if r["id"] == room_id else r for r in raw["rooms"]]
    if changes.get("public"):  # a public room has no allowed list
        rooms = [
            {k: v for k, v in r.items() if k != "allowed" or r["id"] != room_id} for r in rooms
        ]
    return {**raw, "rooms": rooms}


def test_cli_refuses_a_private_world_outside_config_private(raw, tmp_path):
    config = tmp_path / "echt.json"
    config.write_text(json.dumps({**raw, "fictional": False, "private": True}), "utf-8")
    database = tmp_path / "echt.sqlite3"
    with pytest.raises(SystemExit) as stopped:
        main(["--db", str(database), "--config", str(config), "run", "--steps", "1"])
    assert stopped.value.code == 1 and not database.exists()


def figure_on_plain_background(path, floor=False):
    image = Image.new("RGB", (240, 360), (242, 232, 214))
    for x in range(90, 150):
        for y in range(40, 330):
            image.putpixel((x, y), (60, 70, 120) if y > 120 else (200, 150, 110))
    if floor:  # a flat tile under the feet, as concept sheets draw
        for x in range(30, 210):
            for y in range(320, 345):
                if image.getpixel((x, y)) == (242, 232, 214):
                    image.putpixel((x, y), (190, 160, 120))
    image.save(path)


def test_asset_tool_cuts_out_scales_and_files_pictures(tmp_path, monkeypatch):
    shared, private = tmp_path / "shared", tmp_path / "private"
    monkeypatch.setattr(assets, "SHARED", shared)
    monkeypatch.setattr(assets, "PRIVATE", private)
    folder = assets.init("noor")
    assert (folder / "LEESMIJ.txt").is_file() and (folder / "inbox").is_dir()
    figure_on_plain_background(folder / "inbox" / "front.png", floor=True)
    figure_on_plain_background(folder / "inbox" / "item-zitzak.jpg")
    (folder / "inbox" / "vakantie.png").write_bytes(b"")
    (shared / "inbox").mkdir(parents=True)
    figure_on_plain_background(shared / "inbox" / "bed.png")
    report = assets.process(assets.holders())
    front = Image.open(folder / "sprites" / "front.png")
    assert front.mode == "RGBA" and max(front.size) == assets.SIZES["pose"]
    # Background and floor tile are gone: only the 60x290 figure is left.
    assert front.width < front.height / 3 and front.getchannel("A").getextrema() == (255, 255)
    assert max(Image.open(folder / "items" / "zitzak.png").size) == assets.SIZES["item"]
    assert (shared / "furniture" / "bed.png").is_file()
    assert (folder / "inbox" / "verwerkt" / "front.png").is_file()
    assert any("onbekende naam" in line for line in report)
    with pytest.raises(ValueError):
        assets.init("../buiten")


def test_viewer_serves_only_pictures_of_this_worlds_inhabitants(tmp_path):
    root = tmp_path
    own = root / "config" / "private" / "inhabitants" / "noor" / "sprites"
    own.mkdir(parents=True)
    Image.new("RGBA", (4, 8)).save(own / "front.png")
    (own.parent / "concept.png").write_bytes(b"private sheet")
    other = root / "config" / "private" / "inhabitants" / "lot" / "sprites"
    other.mkdir(parents=True)
    Image.new("RGBA", (4, 8)).save(other / "front.png")
    furniture = root / "assets" / "shared" / "furniture"
    furniture.mkdir(parents=True)
    Image.new("RGBA", (4, 4)).save(furniture / "bed.png")
    pictures = Pictures(root, {"noor", "mira"})
    assert pictures.listing() == {
        "shared": {"furniture": ["bed"], "items": []},
        "inhabitants": {"noor": {"sprites": ["front"]}},
    }
    found = pictures.find("/assets/inhabitants/noor/sprites/front.png")
    assert found == (own / "front.png").resolve()
    assert pictures.find("/assets/shared/furniture/bed.png")
    for path in (
        "/assets/inhabitants/lot/sprites/front.png",  # not in this world
        "/assets/inhabitants/noor/concept.png",
        "/assets/inhabitants/noor/sprites/../concept.png",
        "/assets/inhabitants/noor/sprites/%2e%2e/concept.png",
        "/assets/shared/../../config/private/inhabitants/noor/sprites/front.png",
        "/assets/inhabitants/noor/sprites/missing.png",
    ):
        assert pictures.find(path) is None, path
