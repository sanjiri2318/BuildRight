import io
import ezdxf
import pytest
from PIL import Image
from app.export import dxf, pdf, png
from app.export.drawing import feet
from app.ops.engine import apply_all
from test_ops import BASE


@pytest.fixture
def home(make, op):
    extra = [("set_floors", {"floors": 2}), ("add_room", {"type": "bedroom", "floor": 1})]
    return apply_all(make(), [op(n, **p) for n, p in BASE + extra])


def poly_box(e):
    xs, ys = [p[0] for p in e.get_points()], [p[1] for p in e.get_points()]
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


def test_dxf_round_trip(home):
    doc = ezdxf.read(io.StringIO(dxf.render(home, "Test house").decode()))
    assert not doc.audit().errors
    assert doc.units == ezdxf.units.M
    msp = doc.modelspace()
    assert {"PLOT", "SETBACK", "WALLS", "DOORS", "WINDOWS", "ROOMS", "TEXT", "DIMENSIONS", "PILLARS"} <= {la.dxf.name for la in doc.layers}
    shift = home.plot.width_m + 6
    rooms = sorted(tuple(round(v, 3) for v in poly_box(e)) for e in msp.query('LWPOLYLINE[layer=="ROOMS"]'))
    assert rooms == sorted((round(r.x + r.floor * shift, 3), r.y, r.w, r.h) for r in home.rooms)
    pillars = [tuple(round(v, 3) for v in poly_box(e)) for e in msp.query('LWPOLYLINE[layer=="PILLARS"]')]
    assert sorted(pillars) == sorted((round(c.x + f * shift, 3), c.y, c.w, c.h) for c in home.columns for f in range(c.top_floor + 1))
    arcs = msp.query('ARC[layer=="DOORS"]')
    assert sorted(round(a.dxf.radius, 3) for a in arcs) == sorted(d.width for d in home.doors if d.kind == "door")
    assert all(abs((a.dxf.end_angle - a.dxf.start_angle) % 360 - 90) < 1e-6 for a in arcs)


def test_pdf_and_png(home, make):
    for p in (home, make()):
        assert pdf.render(p, "Test <house> & co").startswith(b"%PDF")
        img = Image.open(io.BytesIO(png.render(p, "வீடு")))
        assert img.width > 800 and len(img.getcolors(1 << 24)) > 5


@pytest.mark.parametrize("metres,text", [(3.048, "10'0\""), (3.353, "11'0\""), (2.75, "9'0½\""), (0.3047, "1'0\"")])
def test_feet(metres, text):
    assert feet(metres) == text


def test_export_endpoint(user):
    r = user.post("/api/v1/projects", json={"name": "வீடு 1", "plot": {"width": 40, "depth": 60, "road_width": 30, "road_sides": ["N"]}})
    pid = r.json()["project_id"]
    for f in ("dxf", "pdf", "png"):
        r = user.get(f"/api/v1/projects/{pid}/export?format={f}")
        assert r.status_code == 200 and f".{f}" in r.headers["content-disposition"]
    assert user.get(f"/api/v1/projects/{pid}/export?format=exe").status_code == 422


def test_tamil_room_names_do_not_break_downloads(make, op):
    from app.export.drawing import room_name
    p = apply_all(make(), [op("add_room", type="hall"), op("rename_room", target="hall_1", label="வரவேற்பறை")])
    assert room_name(p, p.rooms[0]) == "Hall"
