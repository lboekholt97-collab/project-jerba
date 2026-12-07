"""Strict fictional configuration boundary, separate from the benchmark fixtures."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from jerba.domain.world import (
    COGNITION_VERSION,
    CONVERSATION_VERSION,
    RULES_VERSION,
    Inhabitant,
    Room,
    Rules,
    World,
    can_enter,
)

Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]
Quantity = Annotated[int, Field(ge=0, le=1_000_000)]
Need = Annotated[int, Field(ge=0, le=100)]
Duration = Annotated[int, Field(ge=1, le=1000)]


class Boundary(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class RoomConfig(Boundary):
    id: Identifier
    name: Annotated[str, Field(min_length=1, max_length=100)]
    public: bool = False
    allowed: list[Identifier] = Field(default_factory=list)
    neighbors: list[Identifier]
    food: Quantity = 0


class InhabitantConfig(Boundary):
    id: Identifier
    name: Annotated[str, Field(min_length=1, max_length=100)]
    home: Identifier
    room: Identifier
    hunger: Need = 20
    energy: Need = 80
    private_note: Annotated[str, Field(max_length=1000)] = "Fictieve testbewoner."


class RulesConfig(Boundary):
    wait_ticks: Duration = 1
    move_ticks: Duration = 2
    eat_ticks: Duration = 2
    sleep_ticks: Duration = 8
    hunger_per_tick: Need = 1
    energy_per_tick: Need = 1
    meal_relief: Need = 35
    sleep_recovery: Need = 55


class WorldConfig(Boundary):
    fictional: bool
    cognition: bool = False
    conversations: bool = False
    rooms: list[RoomConfig] = Field(min_length=1, max_length=100)
    inhabitants: list[InhabitantConfig] = Field(min_length=1, max_length=100)
    rules: RulesConfig = Field(default_factory=RulesConfig)

    @model_validator(mode="after")
    def references(self) -> "WorldConfig":
        if self.conversations and not self.cognition:
            raise ValueError("Conversations require cognition")
        if not self.fictional:
            raise ValueError("M1a requires explicitly fictional fixtures")
        world = self.world()
        if len(world.rooms) != len(self.rooms) or len(world.inhabitants) != len(self.inhabitants):
            raise ValueError("Duplicate identifiers")
        for room in world.rooms.values():
            if not set(room.allowed) <= world.inhabitants.keys():
                raise ValueError("Unknown permission holder")
            for neighbor in room.neighbors:
                if neighbor not in world.rooms or room.id not in world.rooms[neighbor].neighbors:
                    raise ValueError("Room links must exist and be bidirectional")
        for actor in world.inhabitants.values():
            if not all(can_enter(world, actor.id, room) for room in (actor.room, actor.home)):
                raise ValueError("Inhabitant must have access to initial room and home")
        return self

    def world(self) -> World:
        version = CONVERSATION_VERSION if self.conversations else COGNITION_VERSION
        return World(
            rooms={r.id: Room(**r.model_dump()) for r in self.rooms},
            inhabitants={a.id: Inhabitant(**a.model_dump()) for a in self.inhabitants},
            rules=Rules(**self.rules.model_dump()),
            cognition_version=version if self.cognition else None,
            rules_version=version if self.cognition else RULES_VERSION,
        )
