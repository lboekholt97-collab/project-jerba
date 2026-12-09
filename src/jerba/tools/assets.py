"""Turn generated pictures into viewer sprites (ADR 0013). Standalone tool; never used by rules.

Shared assets live in `assets/shared/` (in Git); private assets per inhabitant in
`config/private/inhabitants/<id>/` (never in Git). Each holder has an `inbox/`. The file name
says what a picture is:

    front, back, sit, sleep, portrait   poses of an inhabitant  -> sprites/<name>.png
    item-<name>                         a personal item          -> items/<name>.png
    <kind> in assets/shared/inbox       furniture such as bed    -> furniture/<kind>.png

A plain background is removed by flood fill from the edges, the picture is trimmed and scaled,
and the original moves to `inbox/verwerkt/`. Usage:

    python -m jerba.tools.assets            process every inbox
    python -m jerba.tools.assets init noor   create an inhabitant folder with instructions
"""

import argparse
import re
import shutil
from collections import deque
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
SHARED = ROOT / "assets" / "shared"
PRIVATE = ROOT / "config" / "private" / "inhabitants"
PICTURES = {".png", ".jpg", ".jpeg", ".webp"}
POSES = {"front", "back", "sit", "sleep", "portrait"}
FURNITURE = {
    "bed", "table", "sofa", "chair", "desk", "fridge", "cupboard", "counter", "stall",
    "swing", "sandbox", "bench", "plant", "lamp", "rug", "tree", "fountain", "beanbag",
}  # fmt: skip
# Longest side in pixels; the viewer draws at a fixed world size, this only sets sharpness.
SIZES = {"pose": 192, "portrait": 128, "item": 96, "furniture": 160}
TOLERANCE = 30  # colour distance that still counts as background
README = """Map voor de privé assets van {name} (niet in Git).

Zet nieuwe plaatjes in inbox/ en draai daarna in de projectmap: .\\jerba assets
De bestandsnaam zegt wat het is:
  front.png   staand, 3/4 van voren, kijkt naar links-onder (de standaard)
  back.png    staand, 3/4 van achteren, kijkt naar rechts-boven (weglopen)
  sit.png     zittend
  sleep.png   liggend of slapend
  portrait.png  hoofd en schouders voor het profiel
  item-<naam>.png  een eigen voorwerp, bijvoorbeeld item-zitzak.png
Gebruik één figuur per plaatje op een effen achtergrond, zonder vloer, schaduw of tekst.
Een voorbeeldprompt staat in docs/milestones/ASSETS.md.
"""


def remove_background(image: Image.Image) -> Image.Image:
    """Clear the edge-connected area that matches the edge colour; keep existing alpha."""
    image = image.convert("RGBA")
    width, height = image.size
    pixels = image.load()
    edge = [(x, y) for x in range(width) for y in (0, height - 1)]
    edge += [(x, y) for y in range(height) for x in (0, width - 1)]
    if any(pixels[p][3] < 250 for p in edge):
        return image  # already transparent around the subject
    colours = sorted(pixels[p][:3] for p in edge)
    background = colours[len(colours) // 2]

    def near(colour: tuple[int, ...]) -> bool:
        return sum(abs(a - b) for a, b in zip(colour[:3], background, strict=True)) <= TOLERANCE

    seen = set()
    queue = deque(p for p in edge if near(pixels[p]))
    seen.update(queue)
    while queue:
        x, y = queue.popleft()
        pixels[x, y] = (0, 0, 0, 0)
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < width and 0 <= ny < height and (nx, ny) not in seen:
                if near(pixels[nx, ny]) and pixels[nx, ny][3]:
                    seen.add((nx, ny))
                    queue.append((nx, ny))
    return image


def remove_floor(image: Image.Image) -> Image.Image:
    """Clear a flat floor tile under the feet, as concept sheets often draw one.

    Only the bottom fifth is searched, and only a colour that covers most of that band
    and touches the cleared background is removed, so shoes and clothes stay.
    """
    width, height = image.size
    pixels = image.load()
    top = height - max(1, height // 5)
    band = [pixels[x, y][:3] for y in range(top, height) for x in range(width) if pixels[x, y][3]]
    if not band:
        return image
    counts: dict[tuple[int, ...], int] = {}
    for colour in band:
        key = tuple(c // 16 for c in colour)
        counts[key] = counts.get(key, 0) + 1
    key = max(counts.items(), key=lambda item: item[1])[0]
    floor = tuple(c * 16 + 8 for c in key)

    def near(colour: tuple[int, ...]) -> bool:
        return sum(abs(a - b) for a, b in zip(colour[:3], floor, strict=True)) <= TOLERANCE + 18

    # JPEG noise spreads one floor colour over neighbouring buckets; count by distance.
    if sum(near(colour) for colour in band) < len(band) * 0.3:
        return image

    queue = deque(
        (x, y)
        for y in range(top, height)
        for x in range(width)
        if pixels[x, y][3]
        and near(pixels[x, y])
        and any(
            0 <= nx < width and 0 <= ny < height and not pixels[nx, ny][3]
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
        )
    )
    seen = set(queue)
    while queue:
        x, y = queue.popleft()
        pixels[x, y] = (0, 0, 0, 0)
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if top <= ny < height and 0 <= nx < width and (nx, ny) not in seen:
                if pixels[nx, ny][3] and near(pixels[nx, ny]):
                    seen.add((nx, ny))
                    queue.append((nx, ny))
    # The tile's highlighted rim survives as thin lines; feet are solid. Drop thin bits.
    thin = [
        (x, y)
        for y in range(top, height)
        for x in range(width)
        if pixels[x, y][3]
        and sum(
            1
            for dx in range(-2, 3)
            for dy in range(-2, 3)
            if 0 <= x + dx < width and 0 <= y + dy < height and pixels[x + dx, y + dy][3]
        )
        < 10
    ]
    for p in thin:
        pixels[p] = (0, 0, 0, 0)
    return image


def sprite(source: Path, longest: int) -> Image.Image:
    with Image.open(source) as opened:
        image = opened.convert("RGBA")
    # Work at twice the final size: fast background removal, then one clean downscale.
    image.thumbnail((longest * 2, longest * 2), Image.Resampling.LANCZOS)
    image = remove_floor(remove_background(image))
    box = image.getchannel("A").point(lambda a: 255 if a > 24 else 0).getbbox()
    if box is None:
        raise ValueError(f"{source.name}: geen figuur gevonden na het weghalen van de achtergrond")
    image = image.crop(box)
    image.thumbnail((longest, longest), Image.Resampling.LANCZOS)
    # Hard edges keep the pixel-art look when the viewer scales the sprite.
    alpha = image.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    image.putalpha(alpha)
    return image


def target(holder: Path, stem: str, shared: bool) -> tuple[Path, int] | None:
    if stem in POSES:
        size = SIZES["portrait" if stem == "portrait" else "pose"]
        return holder / "sprites" / f"{stem}.png", size
    if stem.startswith("item-") and len(stem) > 5:
        return holder / "items" / f"{stem[5:]}.png", SIZES["item"]
    if shared and stem in FURNITURE:
        return holder / "furniture" / f"{stem}.png", SIZES["furniture"]
    return None


def holders() -> list[tuple[Path, bool]]:
    """(folder, is the shared world folder) for every place that may have an inbox."""
    found = [(SHARED, True)]
    for base in (SHARED / "inhabitants", PRIVATE):
        if base.is_dir():
            found += [(p, False) for p in sorted(base.iterdir()) if p.is_dir()]
    return found


def process(found: list[tuple[Path, bool]]) -> list[str]:
    report = []
    for holder, shared in found:
        inbox = holder / "inbox"
        if not inbox.is_dir():
            continue
        for source in sorted(inbox.iterdir()):
            if source.suffix.lower() not in PICTURES:
                continue
            stem = source.stem.lower()
            destination = target(holder, stem, shared)
            if destination is None:
                report.append(f"overgeslagen (onbekende naam): {source}")
                continue
            path, longest = destination
            try:
                image = sprite(source, longest)
            except (OSError, ValueError) as error:
                report.append(f"mislukt: {source}: {error}")
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            image.save(path)
            done = inbox / "verwerkt"
            done.mkdir(exist_ok=True)
            shutil.move(source, done / source.name)
            report.append(
                f"{source.name} -> {path.relative_to(holder)} {image.size[0]}x{image.size[1]}"
            )
    return report


def init(inhabitant: str, name: str | None = None) -> Path:
    if not re.fullmatch(r"[a-z0-9_]{1,40}", inhabitant):
        raise ValueError("Gebruik de inwoner-id uit de configuratie, bijvoorbeeld noor")
    folder = PRIVATE / inhabitant
    for sub in ("inbox", "sprites", "items"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    readme = folder / "LEESMIJ.txt"
    if not readme.exists():
        readme.write_text(README.format(name=name or inhabitant), encoding="utf-8")
    return folder


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verwerk plaatjes tot sprites voor de kijker")
    parser.add_argument("command", nargs="?", choices=["process", "init"], default="process")
    parser.add_argument("inhabitants", nargs="*")
    args = parser.parse_args(argv)
    if args.command == "init":
        for inhabitant in args.inhabitants:
            print("Map klaar:", init(inhabitant))
        return 0
    (SHARED / "inbox").mkdir(parents=True, exist_ok=True)
    lines = process(holders())
    print("\n".join(lines) if lines else "Geen nieuwe plaatjes in een inbox.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
