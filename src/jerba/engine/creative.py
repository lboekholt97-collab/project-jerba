"""Strict data boundary for creative proposals; never executable graphics or audio code."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from jerba.engine.configuration import Boundary


class CreativeContent(Boundary):
    medium: Literal["draw", "beat", "craft"]
    title: Annotated[str, Field(min_length=1, max_length=60, pattern=r"^[^\x00-\x1f]+$")]
    description: Annotated[str, Field(min_length=1, max_length=160, pattern=r"^[^\x00-\x1f]+$")]
    palette: list[Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]] = Field(
        default_factory=list, max_length=8
    )
    pixels: list[Annotated[str, Field(pattern=r"^[0-7]{16}$")]] = Field(
        default_factory=list, max_length=16
    )
    bpm: Annotated[int, Field(ge=60, le=180)] | None = None
    kick: Annotated[str, Field(pattern=r"^[01]{16}([01]{16})?$")] | None = None
    snare: Annotated[str, Field(pattern=r"^[01]{16}([01]{16})?$")] | None = None
    hihat: Annotated[str, Field(pattern=r"^[01]{16}([01]{16})?$")] | None = None
    bass: Annotated[str, Field(pattern=r"^[0-7-]{16}([0-7-]{16})?$")] | None = None

    @model_validator(mode="after")
    def content_shape(self) -> "CreativeContent":
        if not self.title.strip() or not self.description.strip():
            raise ValueError("Empty title or description")
        tracks = (self.kick, self.snare, self.hihat, self.bass)
        if self.medium == "beat":
            if self.palette or self.pixels or self.bpm is None or any(t is None for t in tracks):
                raise ValueError("Beat needs tempo and four tracks only")
            if len({len(t) for t in tracks if t is not None}) != 1:
                raise ValueError("Tracks must have the same number of steps")
            if not any("1" in t for t in tracks[:3]) and set(self.bass) == {"-"}:
                raise ValueError("Silent beat")
        else:
            if self.bpm is not None or any(t is not None for t in tracks):
                raise ValueError("Pixel work cannot contain audio")
            if not self.palette or len(self.pixels) != 16:
                raise ValueError("Pixel work needs a palette and 16 rows")
            if any(int(cell) >= len(self.palette) for row in self.pixels for cell in row):
                raise ValueError("Unknown palette index")
            if len({cell for row in self.pixels for cell in row}) < 2:
                raise ValueError("Empty picture")
        return self


class Rectangle(Boundary):
    x: Annotated[int, Field(ge=0, le=15)]
    y: Annotated[int, Field(ge=0, le=15)]
    width: Annotated[int, Field(ge=1, le=16)]
    height: Annotated[int, Field(ge=1, le=16)]
    color: Annotated[int, Field(ge=0, le=7)]


class PixelDesign(Boundary):
    """Rectangles paint in order onto a 16x16 canvas, initially palette index zero."""

    medium: Literal["draw", "craft"]
    title: Annotated[str, Field(min_length=1, max_length=60, pattern=r"^[^\x00-\x1f]+$")]
    description: Annotated[str, Field(min_length=1, max_length=160, pattern=r"^[^\x00-\x1f]+$")]
    palette: list[Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]] = Field(
        min_length=2, max_length=8
    )
    shapes: list[Rectangle] = Field(min_length=1, max_length=24)

    def raster(self) -> CreativeContent:
        pixels = [["0"] * 16 for _ in range(16)]
        for r in self.shapes:
            if r.x + r.width > 16 or r.y + r.height > 16 or r.color >= len(self.palette):
                raise ValueError("Rectangle outside canvas or palette")
            for y in range(r.y, r.y + r.height):
                for x in range(r.x, r.x + r.width):
                    pixels[y][x] = str(r.color)
        return CreativeContent(
            medium=self.medium,
            title=self.title,
            description=self.description,
            palette=self.palette,
            pixels=["".join(row) for row in pixels],
        )


def creative_schema(medium: str) -> dict:
    if medium != "beat":
        schema = PixelDesign.model_json_schema()
        schema["properties"]["medium"] = {"enum": [medium]}
        return schema
    schema = CreativeContent.model_json_schema()
    schema["properties"]["medium"] = {"enum": [medium]}
    fields = ["bpm", "kick", "snare", "hihat", "bass"]
    schema["required"] = ["medium", "title", "description", *fields]
    schema["properties"] = {
        key: value for key, value in schema["properties"].items() if key in schema["required"]
    }
    for field in fields:
        schema["properties"][field] = schema["properties"][field]["anyOf"][0]
    return schema
