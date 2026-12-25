"""Reads the rule values. Everything that needs a legal number asks here."""
from functools import lru_cache
from pathlib import Path
import yaml
from ..schemas.plan import Plot

FLOOR_HEIGHT = 3.0
PLINTH = 0.45


@lru_cache
def load(rule_set: str = "tn_2019") -> dict:
    return yaml.safe_load((Path(__file__).parent / "values" / f"{rule_set}.yaml").read_text(encoding="utf-8"))


def step(steps: list[dict], x: float) -> dict:
    """First step whose upper limit holds x. Above every step, the last one applies."""
    return next((s for s in steps if s["upto"] is None or x <= s["upto"] + 1e-9), steps[-1])


def height(floors: int) -> float:
    return PLINTH + FLOOR_HEIGHT * floors


def frontage(plot: Plot) -> float:
    return plot.width_m if plot.road_sides[0] in "NS" else plot.depth_m


def front_setback(plot: Plot) -> float:
    return step(load()["front_setback_m"]["by_road_width_m"], plot.road_width_m)["value"]


def side_setback(plot: Plot, floors: int) -> tuple[float, bool]:
    by_width = step(load()["side_setback_m"]["by_height_m"], height(floors))["by_plot_width_m"]
    s = step(by_width, frontage(plot))
    return s["value"], s["one_side"]


def rear_setback(floors: int) -> float:
    return step(load()["rear_setback_m"]["by_height_m"], height(floors))["value"]


def parking_needed(area_sqm: float) -> int:
    v = load()["parking_spaces"]
    if area_sqm <= v["none_upto_sqm"]:
        return 0
    return 1 if area_sqm <= v["half_upto_sqm"] else max(1, int(area_sqm // v["sqm_per_space"]))
