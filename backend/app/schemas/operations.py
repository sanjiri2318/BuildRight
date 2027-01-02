"""The operation set: the contract between the chat and the core."""
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .plan import Hex, Side

Kind = Literal["hall", "bedroom", "kitchen", "dining", "bathroom", "parking", "pooja", "stair",
               "balcony", "dressing", "store", "utility", "sitout", "study", "library", "office", "gym", "theatre", "servant", "prayer", "courtyard", "shop", "custom"]
Where = Literal["left", "right", "front", "back", "middle"]
Unit = Literal["ft", "m"]


class Params(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SetPlot(Params):
    """Replace the plot. Use only when the user gives new plot measurements."""
    width: float = Field(gt=0, description="East-west size")
    depth: float = Field(gt=0, description="North-south size")
    road_width: float = Field(gt=0)
    road_sides: list[Side] = Field(min_length=1, max_length=1)
    unit: Unit = "ft"


class AddRoom(Params):
    """Add one or more rooms of a type. The layout engine decides where they go."""
    type: Kind
    count: int = Field(1, ge=1, le=6)
    w: float | None = Field(None, gt=0, description="Clear east-west size, only if the user said it")
    h: float | None = Field(None, gt=0, description="Clear north-south size, only if the user said it")
    unit: Unit = "ft"
    near: str | None = Field(None, description="Room id to place it beside")
    attached_to: str | None = Field(None, description="Bedroom id this bathroom belongs to")
    floor: int = Field(0, ge=0, le=3, description="0 is the ground floor")
    spaces: int = Field(1, ge=1, le=4, description="Car spaces, for parking only")
    side: Where | None = Field(None, description="Where in the house, as people see it when they come in from the road")
    beside: str | None = Field(None, description="Room id it should be close to, when the whole house is planned at once")
    own_bath: bool = Field(False, description="Bedrooms only: each with its own attached bathroom")
    l_shape: bool = Field(False, description="Bedrooms only: L-shaped, with a dressing corner beside the attached bathroom")
    balcony: Literal["any", "opposite"] | None = Field(None, description="Bedrooms only: each with a balcony. opposite: facing the door of the room")
    open: bool = Field(False, description="Kitchen or stairs with no wall towards the hall")
    wide: bool = Field(False, description="Car parking with extra width")
    big: bool = Field(False, description="Larger than usual")
    look: str | None = Field(None, max_length=20, description="pooja: temple. stair: wood, stone, steel or glass")
    label: str | None = Field(None, max_length=40)


class RemoveRoom(Params):
    """Remove a room."""
    target: str


class ResizeRoom(Params):
    """Change a room's clear size. Give w and/or h for exact sizes, or delta to grow (or shrink, if negative) both."""
    target: str
    w: float | None = Field(None, gt=0)
    h: float | None = Field(None, gt=0)
    delta: float | None = None
    unit: Unit = "ft"

    @model_validator(mode="after")
    def some_size(self):
        if self.w is None and self.h is None and not self.delta:
            raise ValueError("give w, h or delta")
        return self


class MoveRoom(Params):
    """Move a room to a side of the house, beside another room, or to a point."""
    target: str
    side: Side | None = None
    near: str | None = None
    x: float | None = None
    y: float | None = None
    unit: Unit = "ft"

    @model_validator(mode="after")
    def one_way(self):
        if sum([self.side is not None, self.near is not None, self.x is not None and self.y is not None]) != 1:
            raise ValueError("give exactly one of side, near, or x with y")
        return self


class SwapRooms(Params):
    """Exchange the positions of two rooms."""
    a: str
    b: str


class RenameRoom(Params):
    """Change the label shown for a room."""
    target: str
    label: str = Field(min_length=1, max_length=40)


class AddDoor(Params):
    """Add a door on a wall of a room."""
    room: str
    wall: Side
    offset: float | None = Field(None, ge=0, description="From the west or south end of the wall")
    width: float | None = Field(None, gt=0)
    unit: Unit = "ft"


class MoveDoor(Params):
    """Move a door along its wall or to another wall of the same room."""
    door: str
    wall: Side | None = None
    offset: float | None = Field(None, ge=0)
    unit: Unit = "ft"


class SetDoorSwing(Params):
    """Set which side a door hinges on and whether it opens into the room."""
    door: str
    hinge: Literal["left", "right"] | None = None
    swing: Literal["in", "out"] | None = None

    @model_validator(mode="after")
    def some_change(self):
        if not self.hinge and not self.swing:
            raise ValueError("give hinge or swing")
        return self


class AddWindow(Params):
    """Add a window on an outer wall of a room."""
    room: str
    wall: Side
    width: float | None = Field(None, gt=0)
    unit: Unit = "ft"


Part = Literal["bed", "wardrobe", "toilet", "counter", "cabinets", "tv", "sofa", "table", "ceiling", "lights", "floor", "feature", "walltiles", "switches", "car", "car2", "windows"]
Extra = Literal["bed", "wardrobe", "bedside", "study", "dresser", "tv", "sofa", "coffee", "table", "shoes", "counter", "fridge", "washer", "toilet", "shower",
                "basin", "altar", "car"]


class SetStyle(Params):
    """Choose the kind of a fitting. Leave room out to change every room that has it. Choices by part:
    bed: single, double, queen, king. wardrobe (cupboard in a bedroom): hinged, sliding, open. toilet: western, indian.
    counter (kitchen shape): straight, l, parallel, u. cabinets (kitchen cupboards): closed, open.
    tv: slab (floating TV slab), cabinet (standing), full (full wall unit). sofa: two, three, l. table (dining): four, six, eight.
    ceiling: plain, border (false ceiling along the walls), full (full false ceiling). switches: modular, smart, piano.
    lights: full (with spot, cove and wall lights), simple. floor: tile type. feature: design of one wall. walltiles: bathroom and kitchen wall tiles.
    car (type of the car in the parking) and car2 (the second car): hatchback, sedan, suv, muv, 4x4, jeep."""
    part: Part
    choice: str = Field(max_length=20)
    room: str | None = None


class SetFinish(Params):
    """Paint and materials for the whole house. paint is the name of a colour set; single colours can be changed after it."""
    paint: str | None = Field(None, max_length=20)
    outer: Hex | None = None
    second: Hex | None = None
    trim: Hex | None = None
    inside: Hex | None = None
    accent: Hex | None = None
    cladding: str | None = Field(None, max_length=20)
    railing: str | None = Field(None, max_length=20)
    terrace: str | None = Field(None, max_length=20)
    drive: str | None = Field(None, max_length=20)
    look: str | None = Field(None, max_length=20)
    auto: bool | None = None                 # the look came from us, not from the user

    @model_validator(mode="after")
    def some_change(self):
        if not self.model_dump(exclude_none=True):
            raise ValueError("give at least one change")
        return self


class SetColour(Params):
    """Paint the walls of one room, or its designed wall, in a colour of its own. Leave colour out to go back to the colour set."""
    room: str
    colour: Hex | None = None
    wall: Literal["all", "feature"] = "all"


class PlaceItem(Params):
    """Move furniture or a fitting to a wall of its room. item is the fitting and the room id, such as bed_bedroom_1 or tv_hall_1."""
    item: str = Field(max_length=80)
    wall: Side
    offset: float | None = Field(None, ge=0, description="From the west or south end of the wall, only if the user said it")
    unit: Unit = "ft"


class AddItem(Params):
    """Add furniture or a fitting to a room, or bring back one that was removed."""
    kind: Extra
    room: str


class RemoveItem(Params):
    """Take furniture or a fitting out of a room. item is the fitting and the room id, such as wardrobe_bedroom_2."""
    item: str = Field(max_length=80)


class SetFloors(Params):
    """Set the number of floors. Ground plus one is 2."""
    floors: int = Field(ge=1, le=4)


class DrawnRoom(Params):
    """One room of the drawing. x, y, w and h are in the units of the picture, from the middle of the walls, with y going down."""
    kind: Literal["hall", "bedroom", "kitchen", "dining", "bathroom", "parking", "pooja", "stair", "passage", "store", "utility", "sitout", "balcony", "study"]
    label: str | None = Field(None, max_length=40)
    x: float
    y: float
    w: float = Field(gt=0)
    h: float = Field(gt=0)
    want_w: float | None = Field(None, ge=0.9, le=30, description="Written clear size across the picture, in metres")
    want_h: float | None = Field(None, ge=0.9, le=30, description="Written clear size down the picture, in metres")
    spaces: int = Field(1, ge=1, le=4)


class DrawnDoor(Params):
    x: float
    y: float


class DrawnFloor(Params):
    rooms: list[DrawnRoom] = Field(min_length=1, max_length=30)
    doors: list[DrawnDoor] = Field([], max_length=80)


class UseDrawing(Params):
    """Build the house from a plan drawing that the user uploaded and checked. It replaces the rooms in the plan."""
    floors: list[DrawnFloor] = Field(min_length=1, max_length=3)
    road: Literal["top", "right", "bottom", "left"] = Field(description="The side of the picture the road is on")
    scale: float | None = Field(None, gt=0, description="Metres for one unit of the picture, if a length is known")
    shrink: bool = Field(False, description="Make the house smaller when it does not fit the plot")
    lang: Literal["en", "ta"] = "en"


class SetTerraceStairs(Params):
    """Choose where the stairs to the terrace go: inside the house, or open steps outside."""
    place: Literal["inside", "outside"]


class AskClarification(Params):
    """Ask the user one short question, in their language, when the request is unclear or cannot be done."""
    question: str = Field(min_length=1, max_length=400)


class ChangeRoom(Params):
    """Change what a room is like: where it is, L-shaped, its own bathroom, a balcony, an open kitchen or a wide car space."""
    target: str
    side: Where | None = None
    own_bath: bool | None = None
    l_shape: bool | None = None
    balcony: Literal["any", "opposite", "none"] | None = None
    open: bool | None = None
    wide: bool | None = None
    look: str | None = Field(None, max_length=20)
    spaces: int | None = Field(None, ge=1, le=4, description="Cars in the car space")
    floor: int | None = Field(None, ge=0, le=3)

    @model_validator(mode="after")
    def some_change(self):
        if len(self.model_fields_set) < 2:
            raise ValueError("give at least one change")
        return self


class AddFeature(Params):
    """Add something to the garden, or a statue, swing or plant inside the house."""
    kind: str = Field(max_length=20)
    style: str = Field("", max_length=20)
    label: str = Field("", max_length=40, description="custom only: what the user calls it")
    w: float | None = Field(None, gt=0, le=200, description="Only if the user said it")
    d: float | None = Field(None, gt=0, le=200)
    h: float | None = Field(None, gt=0, le=60)
    unit: Unit = "ft"
    inside: bool = False
    roof: bool = Field(False, description="On the terrace")
    side: Where | None = None
    behind: str | None = Field(None, max_length=60, description="Feature id it stands behind, seen from the road")
    within: str | None = Field(None, max_length=60, description="Feature id it stands in the middle of")
    between: list[str] = Field([], max_length=2, description="Two room ids")
    near: str | None = Field(None, max_length=60)
    room: str | None = Field(None, max_length=60, description="Room id it has to stand in")


class ChangeFeature(Params):
    """Move something in the garden or a room, give it another size or another name."""
    target: str = Field(max_length=60)
    w: float | None = Field(None, gt=0, le=200)
    d: float | None = Field(None, gt=0, le=200)
    h: float | None = Field(None, gt=0, le=60)
    unit: Unit = "ft"
    scale: float | None = Field(None, ge=0.3, le=3, description="1.3 is 30 percent longer and wider")
    side: Where | None = None
    near: str | None = Field(None, max_length=60)
    room: str | None = Field(None, max_length=60, description="Room id it has to stand in")
    roof: bool | None = None
    label: str | None = Field(None, max_length=40)

    @model_validator(mode="after")
    def some_change(self):
        if len(self.model_fields_set - {"unit"}) < 2:
            raise ValueError("give at least one change")
        return self


class RemoveFeature(Params):
    """Take a garden feature or a statue away. garden is the garden itself."""
    target: str = Field(max_length=60)


class SetGarden(Params):
    """A garden round the house, or none."""
    on: bool = True


class NewDesign(Params):
    """The same rooms and wishes, put together in another way, with another look."""


class StartOver(Params):
    """Empty the plan before a completely new house. The plot stays."""


class Note(Params):
    """Something to tell the user with the answer. It changes nothing."""
    text: str = Field(max_length=900)
    first: bool = False                       # before anything else: why something is not possible


class Undo(Params):
    """Undo the last change."""


class Redo(Params):
    """Redo the change that was undone."""


OPS: dict[str, type[Params]] = {
    "set_plot": SetPlot, "add_room": AddRoom, "remove_room": RemoveRoom, "resize_room": ResizeRoom,
    "move_room": MoveRoom, "swap_rooms": SwapRooms, "rename_room": RenameRoom, "add_door": AddDoor,
    "move_door": MoveDoor, "set_door_swing": SetDoorSwing, "add_window": AddWindow, "set_floors": SetFloors, "set_terrace_stairs": SetTerraceStairs,
    "use_drawing": UseDrawing,
    "set_style": SetStyle, "set_finish": SetFinish, "change_room": ChangeRoom, "add_feature": AddFeature, "change_feature": ChangeFeature, "remove_feature": RemoveFeature,
    "set_garden": SetGarden, "new_design": NewDesign, "start_over": StartOver, "set_colour": SetColour, "place_item": PlaceItem, "add_item": AddItem, "remove_item": RemoveItem,
    "note": Note, "undo": Undo, "redo": Redo, "ask_clarification": AskClarification,
}


class Operation(BaseModel):
    op: str
    params: dict[str, Any] = {}
