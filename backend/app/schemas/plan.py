"""The plan document. All lengths are metres and sit on a whole-millimetre grid."""
from typing import Annotated, Literal
from pydantic import BaseModel, Field

FT = 0.3048
Side = Literal["N", "S", "E", "W"]
Hex = Annotated[str, Field(pattern=r"^#[0-9a-f]{6}$")]
RoomType = Literal["hall", "bedroom", "kitchen", "dining", "bathroom", "parking", "pooja", "stair", "passage"]


class Plot(BaseModel):
    width_m: float = Field(ge=3, le=60)
    depth_m: float = Field(ge=3, le=60)
    road_sides: list[Side] = Field(min_length=1, max_length=1)
    road_width_m: float = Field(gt=0, le=100)
    use: Literal["residential"] = "residential"


class Place(BaseModel):
    """Where the user wants a fitting: a wall, and how far along it from the west or south end."""
    wall: Side
    offset: float | None = None


class Room(BaseModel):
    """x, y, w, h is the clear space between wall faces, measured from the plot's south-west corner."""
    id: str
    type: RoomType
    label: str | None = None
    x: float = 0
    y: float = 0
    w: float = 0
    h: float = 0
    floor: int = 0
    attached_to: str | None = None
    want_w: float | None = None      # clear sizes the user asked for (east-west, north-south)
    want_h: float | None = None
    spaces: int = 1                  # parking only
    foot: Side | None = None         # stairs only: the side where the steps start, and arrive from the floor below
    band: int | None = None          # set when the user moves a room: 0 road side, 1 middle, 2 rear
    auto: bool = False               # passages are added and removed by the layout
    style: dict[str, str] = {}       # choices such as toilet: indian. The fittings themselves are worked out from the plan
    placed: dict[str, Place] = {}    # fittings the user put somewhere
    without: list[str] = []          # fittings the user does not want
    extra: list[str] = []            # fittings the user added
    side: Literal["left", "right", "front", "back", "middle"] | None = None      # where the user wants it, as people see it when they come in
    near: str | None = None          # the room it should be close to
    open: bool = False               # a kitchen or stairs with no wall towards the hall
    opposite: bool = False           # a balcony that has to face the door of its room
    wide: bool = False               # a car space with more room around the car


class Door(BaseModel):
    id: str
    room: str
    wall: Side
    offset: float                    # from the west or south end of the room's clear wall
    width: float = 0.9
    height: float = 2.1
    hinge: Literal["left", "right"] = "left"    # seen from inside the room, facing the door
    swing: Literal["in", "out"] = "in"
    kind: Literal["door", "gate", "open", "glass"] = "door"      # open: no wall there at all. glass: a sliding door to a balcony
    to: str | None = None            # room on the other side; None is outside
    auto: bool = True
    turned: bool = False             # the user chose how it opens


class Window(BaseModel):
    id: str
    room: str
    wall: Side
    offset: float
    width: float = 1.2
    height: float = 1.2
    sill: float = 0.9
    auto: bool = True


class Column(BaseModel):
    id: str
    x: float
    y: float
    w: float
    h: float
    top_floor: int = 0


class Wall(BaseModel):
    x: float
    y: float
    w: float
    h: float
    floor: int
    outer: bool
    along: Literal["x", "y"]
    rail: bool = False               # the open side of a balcony: a handrail, not a wall


class Feature(BaseModel):
    """Something with a place of its own: in the garden, or standing in a room. The user says what and roughly where.
    BuildRight works out the exact place each time the house changes. w is 0 when there is no space for it."""
    id: str
    kind: str
    style: str = ""
    label: str = ""                  # the name the user gave it, for a thing BuildRight has no shape for
    size: tuple[float, float, float] | None = None       # width, depth and height the user asked for. 0 is not said
    inside: bool = False
    roof: bool = False               # on the terrace
    side: Literal["left", "right", "front", "back", "middle"] | None = None
    behind: str | None = None        # another feature, seen from the road
    within: str | None = None        # stands in the middle of another feature
    between: list[str] = []          # two rooms
    near: str | None = None          # a room or another feature
    want_room: str | None = None     # the room it has to stand in
    room: str | None = None          # the room it stands in now
    wall: Side | None = None         # the wall at its back
    x: float = 0
    y: float = 0
    w: float = 0
    h: float = 0
    tall: float = 0
    floor: int = 0


class OutsideStair(BaseModel):
    """Open steps from the ground to the terrace, beside one wall of the house."""
    kind: Literal["straight", "double", "spiral"]
    wall: Side
    x: float
    y: float
    w: float
    h: float
    risers: int
    riser: float
    going: float
    width: float                     # clear of the rail
    most_risers: int                 # in one flight
    arrive: tuple[float, float]      # the stretch of the parapet left open, along the wall
    steps: list[tuple[float, float, float, float, float]]             # x, y, w, h and the height of the top
    rails: list[tuple[float, float, float, float, float, float]]      # from x, y, z to x, y, z, at the feet
    wedges: list[tuple[list[tuple[float, float]], float]] = []        # treads that turn round a pole: corners, and the height of the top
    pole: tuple[float, float] | None = None


class Terrace(BaseModel):
    """The flat roof people can walk on. x, y, w, h is the outer edge."""
    stairs: Literal["inside", "outside", "none"]
    x: float
    y: float
    w: float
    h: float
    parapet: list[tuple[float, float, float, float]]
    parapet_height: float
    outside: OutsideStair | None = None


class Deck(BaseModel):
    """Open roof over the floor below, where an upper floor is smaller. floor is the one it is reached from."""
    floor: int
    x: float
    y: float
    w: float
    h: float
    room: str | None = None          # the room with a door to it. Without one it is plain roof, not a place to stand
    door: str | None = None


class Finish(BaseModel):
    """Paint and materials for the whole house. Rooms can differ through their own style."""
    paint: str                       # the name of a colour set, or "own" once a colour is changed by hand
    outer: Hex
    second: Hex
    trim: Hex
    inside: Hex
    accent: Hex
    cladding: Literal["wood", "brick", "stone", "tiles", "ribs", "none"]
    railing: Literal["glass", "steel", "jali", "wall"] = "glass"
    terrace: Literal["cool", "terracotta", "athangudi", "stone"] = "cool"
    drive: Literal["paver", "stone", "checks", "concrete"] = "paver"
    look: Literal["modern", "traditional", "classic", "minimal", "tropical"] = "modern"      # the character of the outside
    asked: bool = False             # the user named the look, so another design keeps it


class Drawn(BaseModel):
    """A house that came from a drawing: rooms in nested rows and columns. axis u is along the road, v into the plot.
    u and v are the size a room was drawn with, in millimetres."""
    axis: Literal["u", "v"] | None = None
    kids: list["Drawn"] = []
    room: str | None = None
    u: int = 0
    v: int = 0


class Link(BaseModel):
    """A door in the drawing: the rooms it joins (b is None for outside), the wall of the first room and how far along it."""
    a: str
    b: str | None = None
    side: Literal["u0", "u1", "v0", "v1"]
    at: float


class Plan(BaseModel):
    plot: Plot
    floors: int = 1
    stairs: Literal["inside", "outside"] | None = None    # the way up to the terrace, once the user has chosen
    terrace: Terrace | None = None
    decks: list[Deck] | None = None                       # None: saved before they were planned
    finish: Finish | None = None                          # None is the usual one
    rooms: list[Room] = []
    doors: list[Door] = []
    windows: list[Window] = []
    drawn: list[Drawn] = []                               # one for each floor when the house came from a drawing
    links: list[Link] = []
    exact: bool = False                                   # the drawing had measurements
    features: list[Feature] = []
    garden: bool = False                                  # green on every side of the house
    variant: int = 0                                      # another design of the same house
    scheme: dict | None = None                            # how the rooms are put together, so that a small change does not move them all
    walls: list[Wall] = []
    columns: list[Column] = []
    version: int = 0


class CheckResult(BaseModel):
    rule_id: str
    status: Literal["PASS", "WARN", "FAIL", "UNKNOWN"]
    actual: float | None = None
    required: float | None = None
    unit: str = ""
    source: str = ""
    basis: str = ""
    hint: str | None = None
    targets: list[str] = []


class OpError(ValueError):
    """An operation that cannot be done. The message is shown to the user."""
