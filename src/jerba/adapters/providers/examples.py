"""Explicit fictional mock designs for repeatable demos and tests, not model output."""

from jerba.engine.creative import CreativeContent


def example_content(medium: str) -> CreativeContent:
    if medium == "beat":
        return CreativeContent(
            medium="beat",
            title="Avond op het plein",
            description="Een rustige fictieve 96 BPM beat.",
            bpm=96,
            kick="1000000010100000",
            snare="0000100000001000",
            hihat="1010101010101010",
            bass="0---3---5---3---",
        )
    pixels = [["0"] * 16 for _ in range(16)]
    if medium == "craft":
        for y in range(7, 14):
            for x in range(3, 13):
                pixels[y][x] = "2"
        for y in range(2, 8):
            for x in range(8 - y + 2, 8 + y - 1):
                pixels[y][x] = "1"
        for y in range(10, 14):
            pixels[y][7:9] = ["3", "3"]
        for y in (8, 9):
            pixels[y][4:6] = ["4", "4"]
            pixels[y][10:12] = ["4", "4"]
        title, description = (
            "Huisje van papier",
            "Een klein gevouwen huisje, gemaakt van papier en lijm.",
        )
    else:
        for y in range(10, 16):
            for x in range(16):
                pixels[y][x] = "3" if (x + y) % 4 else "4"
        for y in range(2, 6):
            for x in range(10, 14):
                pixels[y][x] = "2"
        for y in range(7, 12):
            for x in range(2, 8):
                pixels[y][x] = "1" if y == 7 or x in (2, 7) else "0"
        title, description = (
            "Bankje aan het water",
            "Zonlicht boven een stil water, met een bankje op de oever.",
        )
    return CreativeContent(
        medium=medium,
        title=title,
        description=description,
        palette=["#142c45", "#e47b63", "#f6d893", "#398887", "#87cfc0"],
        pixels=["".join(row) for row in pixels],
    )
