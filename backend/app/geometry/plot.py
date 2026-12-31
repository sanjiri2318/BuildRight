"""Buildable zone, and the mapping between the road-facing frame and plot coordinates (integer mm)."""
import math
from ..rules import values
from ..schemas.plan import OpError, Plot

OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}
Rect = tuple[int, int, int, int]  # x, y, w, h


def mm(metres: float) -> int:
    return round(metres * 1000)


def zone_mm(plot: Plot, floors: int = 1) -> Rect:
    """Gaps round up and the plot rounds down, so rounding can never eat into a setback."""
    road = plot.road_sides[0]
    gap = dict.fromkeys("NSEW", math.ceil(values.side_setback(plot, floors)[0] * 1000))
    gap[road] = math.ceil(values.front_setback(plot) * 1000)
    gap[OPPOSITE[road]] = math.ceil(values.rear_setback(floors) * 1000)
    w = math.floor(plot.width_m * 1000 + 1e-6) - gap["W"] - gap["E"]
    h = math.floor(plot.depth_m * 1000 + 1e-6) - gap["S"] - gap["N"]
    if w < 3000 or h < 3000:
        raise OpError("This plot is too small to leave the required gaps and still build a room.")
    return gap["W"], gap["S"], w, h


def zone(plot: Plot, floors: int = 1) -> dict[str, float]:
    return dict(zip("xywh", (v / 1000 for v in zone_mm(plot, floors))))


class Frame:
    """u runs along the road, v runs from the road into the plot. When back is set, v runs the other way,
    starting that far from the front of the zone."""
    back: int | None = None

    def __init__(self, plot: Plot, floors: int, keep: tuple[int, int] = (0, 0)):
        self.road = plot.road_sides[0]
        self.x, self.y, self.w, self.h = zone_mm(plot, floors)
        side, back = keep                     # strips left free beside and behind the house
        if self.road in "NS":
            self.x, self.y, self.w, self.h = self.x, self.y + back * (self.road == "N"), self.w - side, self.h - back
        else:
            self.x, self.y, self.w, self.h = self.x + back * (self.road == "E"), self.y, self.w - back, self.h - side
        self.width, self.depth = (self.w, self.h) if self.road in "NS" else (self.h, self.w)

    def shift(self, along: int, inwards: int) -> None:
        """Move the house away from the start of the zone, along the road and away from it."""
        if self.road in "NS":
            self.x += along
            self.y, self.h = (self.y + inwards, self.h) if self.road == "S" else (self.y, self.h - inwards)
        else:
            self.y += along
            self.x, self.w = (self.x + inwards, self.w) if self.road == "W" else (self.x, self.w - inwards)

    @property
    def left_first(self) -> bool:
        """Whether u starts on the left of a person who comes in from the road."""
        return self.road in "SE"

    def on_road(self, box: Rect, wall: int) -> bool:
        """Is this room against the front wall?"""
        return box[1] == wall if self.back is None else box[1] + box[3] == self.back - wall

    def rect(self, u: int, v: int, du: int, dv: int) -> Rect:
        if self.back is not None:
            v = self.back - v - dv
        if self.road == "S":
            return self.x + u, self.y + v, du, dv
        if self.road == "N":
            return self.x + u, self.y + self.h - v - dv, du, dv
        if self.road == "W":
            return self.x + v, self.y + u, dv, du
        return self.x + self.w - v - dv, self.y + u, dv, du

    def along(self, axis: str) -> str:
        """Plot axis for a frame axis ('u' or 'v')."""
        return "x" if (axis == "u") == (self.road in "NS") else "y"


def seen_from(road: str, side: str) -> str:
    """A compass side as people see it when they come in from the road."""
    left = {"S": "W", "N": "E", "W": "N", "E": "S"}[road]
    return {road: "front", OPPOSITE[road]: "back", left: "left", OPPOSITE[left]: "right"}[side]
