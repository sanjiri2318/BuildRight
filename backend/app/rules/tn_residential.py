from ..geometry import metrics
from ..geometry.build import window_need
from ..geometry.layout import NEEDS_AIR
from ..geometry.plot import OPPOSITE
from ..schemas.plan import CheckResult, Plan
from . import values
from .base import Rule


def gaps(plan: Plan) -> dict[str, float] | None:
    """Distance from each plot edge to the nearest outer wall on any floor."""
    boxes = [b for f in range(plan.floors) if (b := metrics.footprint(plan, f))]
    if not boxes:
        return None
    p = plan.plot
    return {"S": min(b[1] for b in boxes), "W": min(b[0] for b in boxes),
            "N": min(p.depth_m - b[1] - b[3] for b in boxes), "E": min(p.width_m - b[0] - b[2] for b in boxes)}


class FrontSetbackRule(Rule):
    id, key = "TN-SETBACK-FRONT", "front_setback_m"

    def check(self, plan):
        g = gaps(plan)
        return self.compare(g and g[plan.plot.road_sides[0]], values.front_setback(plan.plot), "m", True)


class SideSetbackRule(Rule):
    id, key = "TN-SETBACK-SIDE", "side_setback_m"

    def check(self, plan):
        g = gaps(plan)
        need, one = values.side_setback(plan.plot, plan.floors)
        sides = "EW" if plan.plot.road_sides[0] in "NS" else "NS"
        return self.compare(g and (max if one else min)(g[s] for s in sides), need, "m", True)


class RearSetbackRule(Rule):
    id, key = "TN-SETBACK-REAR", "rear_setback_m"

    def check(self, plan):
        g = gaps(plan)
        return self.compare(g and g[OPPOSITE[plan.plot.road_sides[0]]], values.rear_setback(plan.floors), "m", True)


class CoverageRule(Rule):
    id, key = "TN-COVERAGE", "max_coverage_pct"

    def check(self, plan):
        return self.compare(metrics.coverage_pct(plan), values.load()[self.key]["value"], "%")


class FsiRule(Rule):
    id, key = "TN-FSI", "max_fsi"

    def check(self, plan):
        return self.compare(metrics.fsi(plan), values.load()[self.key]["value"], "ratio")


class FloorsRule(Rule):
    id, key = "TN-FLOORS", "max_floors"

    def check(self, plan):
        return self.compare(plan.floors, values.load()[self.key]["value"], "floors")


class HeightRule(Rule):
    id, key = "TN-HEIGHT", "max_height_m"

    def check(self, plan):
        return self.compare(values.height(plan.floors), values.load()[self.key]["value"], "m")


class ParkingRule(Rule):
    id, key = "TN-PARKING", "parking_spaces"

    def check(self, plan):
        have = 0
        for r in plan.rooms:
            if r.type == "parking":
                have += max(int((r.w + 1e-6) // 2.5) if r.h >= 5 - 1e-6 else 0, int((r.h + 1e-6) // 2.5) if r.w >= 5 - 1e-6 else 0)
        return self.compare(have, values.parking_needed(metrics.dwelling_area(plan)), "spaces", True)


class MinRoomSizeRule(Rule):
    id, key = "TN-ROOM-SIZE", "min_rooms"

    def check(self, plan):
        v = values.load()[self.key]
        dining = any(r.type == "dining" for r in plan.rooms)
        small, worst = [], None
        for r in plan.rooms:
            name = {"hall": "habitable", "bedroom": "habitable", "dining": "habitable", "bathroom": "bathroom",
                    "kitchen": "kitchen_with_dining_room" if dining else "kitchen_without_dining_room"}.get(r.type)
            if not name:
                continue
            need = v[name]
            if r.w * r.h < need["area_sqm"] - 1e-6 or min(r.w, r.h) < need["width_m"] - 1e-6:
                small.append(r.id)
                worst = worst or (r.w * r.h, need["area_sqm"])
        if small:
            return self.result("FAIL", worst[0], worst[1], "m2", small)
        return self.result("PASS" if plan.rooms else "UNKNOWN", hint=None if plan.rooms else "empty")


class VentilationRule(Rule):
    id, key = "TN-VENTILATION", "ventilation"

    def check(self, plan):
        poor, worst = [], None
        for r in plan.rooms:
            if r.type in NEEDS_AIR:
                have = sum(w.width * w.height for w in plan.windows if w.room == r.id)
                if have < window_need(r) - 1e-6:
                    poor.append(r.id)
                    worst = worst or (have, window_need(r))
        if poor:
            return self.result("FAIL", worst[0], worst[1], "m2", poor)
        return self.result("PASS" if plan.rooms else "UNKNOWN", hint=None if plan.rooms else "empty")


class AccessRule(Rule):
    id = "BR-ACCESS"

    def check(self, plan):
        lost = [r.id for r in metrics.unreachable(plan)]
        if not plan.rooms:
            return self.result("UNKNOWN", hint="empty")
        if lost:
            return self.result("WARN", targets=lost)
        off_bedroom = {r.id for r in plan.rooms if r.type == "bathroom" and metrics.opens_from(plan, r, "bedroom")}
        poor = [r for r in metrics.poorly_reached(plan) if not r.auto]
        baths = [r for r in plan.rooms if r.type == "bathroom"]
        shared = any(r not in poor for r in baths)                     # one bathroom for everyone; others may open from a bedroom
        through = [r.id for r in poor if not (r.id in off_bedroom and (shared or r.attached_to))]
        return self.result("WARN" if through else "PASS", targets=through, hint="through" if through else None)


class ParapetRule(Rule):
    id, key = "TN-PARAPET", "parapet"

    def check(self, plan):
        return self.compare(plan.terrace.parapet_height if plan.terrace else None, values.load()[self.key]["min_m"], "m", True)


class StairsRule(Rule):
    """The tallest step of any stairs in the plan, with their width and treads."""
    id, key = "TN-STAIRS", "stairs"

    def check(self, plan):
        v, t = values.load()[self.key], plan.terrace
        if not t:
            return self.result("UNKNOWN", hint="empty")
        if t.stairs == "none":
            return self.result("WARN")
        s = t.outside
        got = [(s.riser, s.going, s.width, s.most_risers)] if s else []
        got += [(values.FLOOR_HEIGHT / 18, 0.25, min(r.w, r.h) / 2, 9) for r in plan.rooms if r.type == "stair" and r.floor < plan.floors]
        ok = all(rise <= v["riser_m"] and tread >= v["tread_m"] and wide >= v["width_m"] and n <= v["risers_in_a_flight"] for rise, tread, wide, n in got)
        return self.result("PASS" if ok else "FAIL", max(g[0] for g in got), v["riser_m"], "mm")


RULES: list[Rule] = [FrontSetbackRule(), SideSetbackRule(), RearSetbackRule(), CoverageRule(), FsiRule(), FloorsRule(),
                     HeightRule(), ParkingRule(), MinRoomSizeRule(), VentilationRule(), StairsRule(), ParapetRule(), AccessRule()]


def run_all(plan: Plan) -> list[CheckResult]:
    return [r.check(plan) for r in RULES]


def limits(plan: Plan) -> dict:
    v = values.load()
    return {"front_setback_m": values.front_setback(plan.plot), "side_setback_m": values.side_setback(plan.plot, plan.floors)[0],
            "side_one_only": values.side_setback(plan.plot, plan.floors)[1], "rear_setback_m": values.rear_setback(plan.floors),
            "max_fsi": v["max_fsi"]["value"], "max_built_sqm": round(v["max_fsi"]["value"] * metrics.plot_area(plan), 2),
            "max_floors": v["max_floors"]["value"], "coverage_pct": v["max_coverage_pct"]["value"],
            "parking_required": values.parking_needed(metrics.dwelling_area(plan))}
