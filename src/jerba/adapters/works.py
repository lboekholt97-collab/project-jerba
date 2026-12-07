"""Administrator exports: trusted SVG and bounded deterministic WAV synthesis from data."""

import hashlib
import html
import math
import struct
import wave
from pathlib import Path

from jerba.domain.world import Work
from jerba.engine.creative import CreativeContent

SAMPLE_RATE = 22050


def svg(content: CreativeContent) -> str:
    cells = []
    for y, row in enumerate(content.pixels):
        for x, index in enumerate(row):
            cells.append(
                f'<rect x="{x}" y="{y}" width="1" height="1" fill="{content.palette[int(index)]}"/>'
            )
    title, description = html.escape(content.title), html.escape(content.description)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="512" height="512" '
        f'role="img" aria-labelledby="title desc" shape-rendering="crispEdges">'
        f'<title id="title">{title}</title><desc id="desc">{description}</desc>'
        + "".join(cells)
        + "</svg>\n"
    )


def wav(path: Path, content: CreativeContent) -> None:
    """Four bars at most, fixed sample rate and amplitude. No input-controlled paths or code."""
    step_seconds = 60 / content.bpm / 4
    steps = len(content.kick)
    duration = steps * step_seconds * 4  # four repeats of the small motif
    notes = (130.813, 146.832, 155.563, 174.614, 195.998, 207.652, 233.082, 261.626)
    pcm = bytearray()
    for i in range(math.ceil(duration * SAMPLE_RATE)):
        t = i / SAMPLE_RATE
        step = int(t / step_seconds) % steps
        phase = t % step_seconds
        value = 0.0
        if content.kick[step] == "1":
            value += (
                0.35
                * math.sin(2 * math.pi * (55 * phase + 1.8 * (1 - math.exp(-30 * phase))))
                * math.exp(-18 * phase)
            )
        # Integer hash noise is reproducible and independent of mutable random state.
        noise = ((i * 1103515245 + 12345) & 0x7FFFFFFF) / 0x40000000 - 1
        if content.snare[step] == "1":
            value += 0.22 * noise * math.exp(-25 * phase)
        if content.hihat[step] == "1":
            value += 0.09 * noise * math.exp(-70 * phase)
        note = content.bass[step]
        if note != "-":
            value += (
                0.22
                * math.sin(2 * math.pi * notes[int(note)] * phase)
                * min(1, phase * 200)
                * math.exp(-5 * phase)
            )
        fade = min(1, t * 100, max(0, duration - t) * 100)
        pcm.extend(struct.pack("<h", round(max(-1, min(1, value * fade)) * 30000)))
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(SAMPLE_RATE)
        stream.writeframes(pcm)


def export_work(work: Work, directory: Path) -> Path:
    content = CreativeContent.model_validate(work.content)
    directory.mkdir(parents=True, exist_ok=True)
    filename = hashlib.sha256(work.id.encode()).hexdigest()[:16]
    path = directory / (filename + (".wav" if content.medium == "beat" else ".svg"))
    if content.medium == "beat":
        wav(path, content)
    else:
        path.write_text(svg(content), encoding="utf-8", newline="\n")
    return path


def export_gallery(works: list[Work], directory: Path, *, source: str) -> Path:
    cards = []
    for work in works:
        path = export_work(work, directory)
        c = CreativeContent.model_validate(work.content)
        media = (
            f'<audio controls preload="metadata" src="{path.name}"></audio>'
            if c.medium == "beat"
            else f'<img src="{path.name}" alt="{html.escape(c.description, quote=True)}">'
        )
        cards.append(
            f'<article><div class="label">{html.escape(work.maker)} · '
            f"{html.escape(c.medium)} · tick {work.tick}</div>"
            f"<h2>{html.escape(c.title)}</h2>{media}<p>{html.escape(c.description)}</p>"
            f'<a href="{path.name}" download>Download {path.suffix[1:].upper()}</a></article>'
        )
    document = """<!doctype html><html lang="nl"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Jerba — het atelier</title><style>
body{margin:0;background:#101e2b;color:#f6ead7;font:17px/1.6 system-ui,sans-serif}
main{max-width:1180px;margin:auto;padding:64px 32px}
.eyebrow,.label{color:#8ed1be;letter-spacing:.08em;font-size:12px;text-transform:uppercase}
h1{font-size:clamp(38px,6vw,76px);line-height:1.1;margin:16px 0}
header p{max-width:700px;color:#c5c6bc}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:24px;margin-top:42px}
article{background:#1b3040;padding:24px;border-radius:16px;border:1px solid #33505b}
h2{font-size:23px}img{width:100%;image-rendering:pixelated;border-radius:8px}
audio{width:100%;margin:55px 0}a{color:#eec990}p{color:#c5c6bc}
</style><main><header><div class="eyebrow">Project Jerba / fictieve inwoners</div>
<h1>Het atelier leeft.</h1><p>Een tekening, een ritme en iets van papier.
Deze werken zijn door de simulatie voltooid en opgeslagen.</p>
"""
    document += (
        f'<p>{html.escape(source)}</p></header><section class="grid">'
        + "".join(cards)
        + "</section></main></html>\n"
    )
    path = directory / "index.html"
    path.write_text(document, encoding="utf-8", newline="\n")
    return path
