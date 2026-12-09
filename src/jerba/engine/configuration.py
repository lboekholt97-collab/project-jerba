"""Strict fictional configuration boundary, separate from the benchmark fixtures."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from jerba.domain.world import (
    COGNITION_VERSION,
    CONVERSATION_VERSION,
    M2A_VERSION,
    M2B_VERSION,
    M2C_PASS_THROUGH_VERSION,
    M2C_VERSION,
    M3B_DIALOGUE_VERSION,
    M3B_VERSION,
    RULES_VERSION,
    Container,
    Grid,
    Household,
    Inhabitant,
    ItemKind,
    Position,
    Restock,
    Room,
    Rules,
    Spot,
    World,
    can_enter,
)

Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]
Quantity = Annotated[int, Field(ge=0, le=1_000_000)]
Need = Annotated[int, Field(ge=0, le=100)]
Duration = Annotated[int, Field(ge=1, le=1000)]
Name = Annotated[str, Field(min_length=1, max_length=100)]


class Boundary(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class PositionConfig(Boundary):
    x: Annotated[int, Field(ge=0, le=63)]
    y: Annotated[int, Field(ge=0, le=63)]


SpotUse = Literal["sleep", "eat", "create", "leisure", "sit"]


class SpotConfig(Boundary):
    name: Name
    position: PositionConfig
    uses: list[SpotUse] = Field(default_factory=list, max_length=5)


class GridConfig(Boundary):
    width: Annotated[int, Field(ge=1, le=64)]
    height: Annotated[int, Field(ge=1, le=64)]
    blocked: list[PositionConfig] = Field(default_factory=list, max_length=4096)
    doorways: dict[Identifier, PositionConfig] = Field(default_factory=dict)
    spots: dict[Identifier, SpotConfig] = Field(default_factory=dict, max_length=64)

    def grid(self) -> Grid:
        return Grid(
            self.width,
            self.height,
            [Position(**p.model_dump()) for p in self.blocked],
            {key: Position(**p.model_dump()) for key, p in self.doorways.items()},
            {
                key: Spot(s.name, Position(**s.position.model_dump()), tuple(s.uses))
                for key, s in self.spots.items()
            },
        )


class RoomConfig(Boundary):
    id: Identifier
    name: Name
    public: bool = False
    allowed: list[Identifier] = Field(default_factory=list)
    neighbors: list[Identifier]
    food: Quantity = 0
    travel: dict[Identifier, Duration] = Field(default_factory=dict)
    grid: GridConfig | None = None
    map: PositionConfig | None = None  # presentation only (ADR 0012)
    secret: bool = False  # viewer shows only that someone is inside (ADR 0013)


class InhabitantConfig(Boundary):
    id: Identifier
    name: Name
    home: Identifier
    room: Identifier
    hunger: Need = 20
    energy: Need = 80
    private_note: Annotated[str, Field(max_length=1000)] = "Fictieve testbewoner."
    inventory: dict[Identifier, Annotated[int, Field(ge=1, le=100)]] = Field(default_factory=dict)
    leisure: Need = 70
    hobbies: list[Literal["draw", "beat", "craft", "read"]] = Field(
        default_factory=list, max_length=4
    )
    position: PositionConfig | None = None


class ItemKindConfig(Boundary):
    id: Identifier
    name: Name
    edible: bool = False
    meal_relief: Need = 0


class RestockConfig(Boundary):
    every_ticks: Duration
    amount: Annotated[int, Field(ge=1, le=100)]
    limits: dict[Identifier, Annotated[int, Field(ge=1, le=1000)]] = Field(min_length=1)


class ContainerConfig(Boundary):
    id: Identifier
    name: Name
    room: Identifier
    owner: Identifier | None = None  # None means public
    capacity: Annotated[int, Field(ge=1, le=1000)]
    items: dict[Identifier, Annotated[int, Field(ge=1, le=1000)]] = Field(default_factory=dict)
    restock: RestockConfig | None = None
    spot: Identifier | None = None  # M3b: a spot in the container's room


class HouseholdConfig(Boundary):
    id: Identifier
    name: Name
    members: list[Identifier] = Field(min_length=1, max_length=100)


class RulesConfig(Boundary):
    floor_steps: bool = False
    wait_ticks: Duration = 1
    move_ticks: Duration = 2
    eat_ticks: Duration = 2
    sleep_ticks: Duration = 8
    hunger_per_tick: Need = 1
    energy_per_tick: Need = 1
    meal_relief: Need = 35
    sleep_recovery: Need = 55
    eat_min_hunger: Need = 0
    move_energy_extra: Need = 0
    inventory_limit: Annotated[int, Field(ge=0, le=100)] = 5
    take_ticks: Duration = 1
    put_ticks: Duration = 1
    give_ticks: Duration = 1
    leisure_ticks: Duration = 6
    create_ticks: Duration = 8
    meal_ticks: Duration = 3
    leisure_decay: Need = 1
    leisure_recovery: Need = 40
    leisure_start_max: Need = 70
    day_ticks: Annotated[int, Field(ge=24, le=10000)] = 240
    start_hour: Annotated[int, Field(ge=0, le=23)] = 8
    works_per_actor: Annotated[int, Field(ge=1, le=100)] = 12


class WorldConfig(Boundary):
    fictional: bool
    # A world with real people must say so and live in config/private (ADR 0013).
    private: bool = False
    version: Literal["m1", "m2a", "m2b", "m2c"] = "m1"
    # Absent in original configurations: preserve their rules when replaying them.
    rules_version: Literal["m2c-1", "m2c-2", "m3b-1", "m3b-2"] | None = None
    language: Literal["en", "nl"] = "en"
    craft_materials: dict[Identifier, Annotated[int, Field(ge=1, le=5)]] = Field(
        default_factory=dict
    )
    cognition: bool = False
    conversations: bool = False
    rooms: list[RoomConfig] = Field(min_length=1, max_length=100)
    inhabitants: list[InhabitantConfig] = Field(min_length=1, max_length=100)
    rules: RulesConfig = Field(default_factory=RulesConfig)
    items: list[ItemKindConfig] = Field(default_factory=list, max_length=100)
    containers: list[ContainerConfig] = Field(default_factory=list, max_length=200)
    households: list[HouseholdConfig] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def references(self) -> "WorldConfig":
        if self.rules.floor_steps and self.rules_version != M2C_PASS_THROUGH_VERSION:
            raise ValueError("Floor steps require pass-through tile rules")
        if self.rules_version is not None and self.version != "m2c":
            raise ValueError("Explicit movement rules require version m2c")
        if self.rules_version not in {M3B_VERSION, M3B_DIALOGUE_VERSION} and (
            any(c.spot for c in self.containers) or any(r.grid and r.grid.spots for r in self.rooms)
        ):
            raise ValueError("Spots require rules version m3b-1 or later")
        if self.version == "m1" and self.language != "en":
            raise ValueError("World language requires M2")
        if self.version not in {"m2b", "m2c"} and (
            self.craft_materials or any(a.hobbies for a in self.inhabitants)
        ):
            raise ValueError("Hobbies require M2b")
        if self.version in {"m2b", "m2c"}:
            kinds = {k.id: k for k in self.items}
            if any(k not in kinds or kinds[k].edible for k in self.craft_materials):
                raise ValueError("Craft materials must be known non-food items")
            if any("craft" in a.hobbies for a in self.inhabitants) and not self.craft_materials:
                raise ValueError("Crafting requires materials")
            if sum(self.craft_materials.values()) > self.rules.inventory_limit:
                raise ValueError("Craft materials must fit inventory")
        if self.conversations and not self.cognition:
            raise ValueError("Conversations require cognition")
        if not self.fictional and not self.private:
            raise ValueError("A non-fictional world must be marked private")
        if any(r.secret and r.public for r in self.rooms):
            raise ValueError("A secret room cannot be public")
        if self.version == "m1":
            uses_m2a = self.items or self.containers or self.households
            uses_m2a = uses_m2a or any(r.travel for r in self.rooms)
            if uses_m2a or any(a.inventory for a in self.inhabitants):
                raise ValueError("Items, containers, households and travel require version m2a")
        else:
            self._m2a_references()
        world = self.world()
        if len(world.rooms) != len(self.rooms) or len(world.inhabitants) != len(self.inhabitants):
            raise ValueError("Duplicate identifiers")
        holders = world.inhabitants.keys() | world.households.keys()
        for room in world.rooms.values():
            if not set(room.allowed) <= holders:
                raise ValueError("Unknown permission holder")
            for neighbor in room.neighbors:
                if neighbor not in world.rooms or room.id not in world.rooms[neighbor].neighbors:
                    raise ValueError("Room links must exist and be bidirectional")
            for neighbor, ticks in room.travel.items():
                if neighbor not in room.neighbors:
                    raise ValueError("Travel times must name a neighbor")
                if world.rooms[neighbor].travel.get(room.id, ticks) != ticks:
                    raise ValueError("Travel times must be symmetric")
        for actor in world.inhabitants.values():
            if not all(can_enter(world, actor.id, room) for room in (actor.room, actor.home)):
                raise ValueError("Inhabitant must have access to initial room and home")
        if self.version == "m2c":
            self._tile_references(world)
        return self

    def _tile_references(self, world: World) -> None:
        occupied: set[tuple[str, Position]] = set()
        for room in world.rooms.values():
            grid = room.grid
            if (
                grid is None
                or len(room.neighbors) != len(set(room.neighbors))
                or grid.doorways.keys() != set(room.neighbors)
            ):
                raise ValueError("M2c requires a grid and paired doorway for every connection")
            if len(set(grid.blocked)) != len(grid.blocked) or any(
                not (0 <= p.x < grid.width and 0 <= p.y < grid.height) for p in grid.blocked
            ):
                raise ValueError("Blocked coordinates must be unique and in bounds")
            if any(not grid.walkable(p) for p in grid.doorways.values()):
                raise ValueError("Doorways must be walkable and in bounds")
            doors = set(grid.doorways.values())
            if any(
                not grid.walkable(s.position) or s.position in doors for s in grid.spots.values()
            ):
                raise ValueError("Spots must be walkable, in bounds and not on a doorway")
        for c in world.containers.values():
            if c.spot is None:
                continue
            if c.spot not in world.rooms[c.room].grid.spots:
                raise ValueError("A container spot must be a spot in its room")
        for actor in world.inhabitants.values():
            grid = world.rooms[actor.room].grid
            if actor.position is None or not grid.walkable(actor.position):
                raise ValueError("M2c starting position must be walkable and in bounds")
            key = (actor.room, actor.position)
            if world.rules_version == M2C_VERSION and key in occupied:
                raise ValueError("Duplicate starting occupancy")
            occupied.add(key)

    def _m2a_references(self) -> None:
        if not self.conversations:
            raise ValueError("Version m2a requires cognition and conversations")
        if any(r.food for r in self.rooms):
            raise ValueError("Version m2a keeps food in containers, not in rooms")
        ids = [a.id for a in self.inhabitants] + [h.id for h in self.households]
        if len(ids) != len(set(ids)):
            raise ValueError("Inhabitant and household IDs must be distinct")
        kinds = {k.id for k in self.items}
        if len(kinds) != len(self.items) or len({c.id for c in self.containers}) != len(
            self.containers
        ):
            raise ValueError("Duplicate identifiers")
        if any(k.edible != (k.meal_relief > 0) for k in self.items):
            raise ValueError("Edible items need meal relief, others none")
        members = [m for h in self.households for m in h.members]
        known = {a.id for a in self.inhabitants}
        if len(members) != len(set(members)) or not set(members) <= known:
            raise ValueError("Household members must exist and belong to one household")
        for actor in self.inhabitants:
            if not actor.inventory.keys() <= kinds:
                raise ValueError("Unknown item kind")
            if sum(actor.inventory.values()) > self.rules.inventory_limit:
                raise ValueError("Inventory over limit")
        rooms = {r.id for r in self.rooms}
        for c in self.containers:
            limits = c.restock.limits if c.restock else {}
            if c.room not in rooms or not (c.items.keys() | limits.keys()) <= kinds:
                raise ValueError("Unknown container room or item kind")
            if c.owner is not None and c.owner not in ids:
                raise ValueError("Unknown container owner")
            if sum(c.items.values()) > c.capacity or sum(limits.values()) > c.capacity:
                raise ValueError("Container over capacity")

    def world(self) -> World:
        version = CONVERSATION_VERSION if self.conversations else COGNITION_VERSION
        rules_version = version if self.cognition else RULES_VERSION
        if self.version == "m2a":
            rules_version = M2A_VERSION
        elif self.version == "m2b":
            rules_version = M2B_VERSION
        elif self.version == "m2c":
            rules_version = self.rules_version or M2C_VERSION
        return World(
            rooms={
                r.id: Room(
                    **r.model_dump(exclude={"grid", "map"}),
                    grid=r.grid.grid() if r.grid else None,
                    map=Position(**r.map.model_dump()) if r.map else None,
                )
                for r in self.rooms
            },
            inhabitants={
                a.id: Inhabitant(
                    **a.model_dump(exclude={"position"}),
                    position=Position(**a.position.model_dump()) if a.position else None,
                )
                for a in self.inhabitants
            },
            rules=Rules(**self.rules.model_dump()),
            cognition_version=version if self.cognition else None,
            rules_version=rules_version,
            item_kinds={k.id: ItemKind(**k.model_dump()) for k in self.items},
            containers={
                c.id: Container(
                    c.id,
                    c.name,
                    c.room,
                    c.owner,
                    c.capacity,
                    dict(c.items),
                    Restock(**c.restock.model_dump()) if c.restock else None,
                    c.spot,
                )
                for c in self.containers
            },
            households={h.id: Household(h.id, h.name, tuple(h.members)) for h in self.households},
            language=self.language,
            craft_materials=dict(self.craft_materials),
        )
