import io
from PIL import Image, ImageDraw, ImageFont
from ..schemas.plan import Plan
from .drawing import DISCLAIMER, floor_name, levels, shapes

COLOURS = {"PLOT": "#5b5a52", "SETBACK": "#2c8a5b", "WALLS": "#24323a", "PILLARS": "#c0392b", "DOORS": "#a8590f", "WINDOWS": "#1f6fa8", "STAIRS": "#7d8f94",
           "TEXT": "#24323a", "DIMENSIONS": "#5b6b73", "FURNITURE": "#7d8f94", "GARDEN": "#3f8f5a", "RAILS": "#7d8f94", "CEILING": "#b07d2b", "ELECTRICAL": "#24323a", "WIRE_LIGHT": "#d98a00",
           "WIRE_POWER": "#b3261e", "SOIL": "#7a4a1e", "WASTE": "#8c7a5a", "DRAIN": "#7a4a1e", "COLD": "#1f6fa8", "HOT": "#c0392b", "PLUMBING": "#24323a"}
SHADE = {"FURNITURE": "#f7f9f9", "STAIRS": "#f7f6f1"}
WIDE = {"SOIL": 4, "DRAIN": 4, "WASTE": 2, "COLD": 1, "HOT": 1}
PAD = 2.6                                    # metres of margin for dimensions


def paint(plan: Plan, floor: int, scale: int, sheets: tuple[str, ...] = ("plan",)) -> Image.Image:
    """One floor. scale is pixels per metre."""
    p = plan.plot
    w, h = round((p.width_m + 2 * PAD) * scale), round((p.depth_m + 2 * PAD) * scale)
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)

    def pt(x, y):
        return (x + PAD) * scale, h - (y + PAD) * scale

    def font(size):
        return ImageFont.load_default(max(9, size * scale * 1.25))

    for s in sorted(shapes(plan, floor, sheets), key=lambda s: s.kind == "text"):
        c = COLOURS.get(s.layer)
        thin = max(1, scale // 40)
        if s.kind == "rect" and s.layer != "ROOMS":
            x, y, rw, rh = s.at
            a, b = pt(x, y + rh), pt(x + rw, y)
            if s.data.get("dash"):
                _dashes(d, [a, (b[0], a[1]), b, (a[0], b[1]), a], c, thin, scale)
                continue
            d.rectangle([a, b], fill=c if s.fill else {"PLOT": "#efece2", "SETBACK": "#ffffff", **SHADE}.get(s.layer), outline=None if s.fill else c, width=thin)
        elif s.kind == "line":
            d.line([pt(*s.at[:2]), pt(*s.at[2:])], fill=c, width=WIDE.get(s.layer, 0 if s.layer in ("FURNITURE", "ELECTRICAL", "WIRE_LIGHT", "WIRE_POWER") else 1) + thin)
        elif s.kind == "ellipse":
            (cx, cy), rx, ry = pt(*s.at[:2]), s.at[2] * scale, s.at[3] * scale
            d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=c, fill="#ffffff" if s.layer in ("ELECTRICAL", "PLUMBING") else None, width=thin)
        elif s.kind == "arc":
            cx, cy = pt(*s.at[:2])
            r = s.at[2] * scale
            end = s.at[4] if s.at[4] > s.at[3] else s.at[4] + 360
            d.arc([cx - r, cy - r, cx + r, cy + r], -end, -s.at[3], fill=c, width=thin)
        elif s.kind == "text":
            d.text(pt(*s.at[:2]), s.text, fill=c, font=font(s.at[2]), anchor="mm", stroke_width=max(1, scale // 30), stroke_fill="#ffffff")
        elif s.kind == "dim":
            x1, y1, x2, y2 = s.at
            off = s.data["off"]
            flat = y1 == y2
            a, b = (pt(x1, y1 + off), pt(x2, y2 + off)) if flat else (pt(x1 - off, y1), pt(x2 - off, y2))
            d.line([a, b], fill=c, width=thin)
            t = scale * 0.1
            for q in (a, b):
                d.line([(q[0] - t, q[1] + t), (q[0] + t, q[1] - t)], fill=c, width=thin + 1)
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            label = Image.new("RGBA", (round(4 * scale), round(0.4 * scale)), (255, 255, 255, 0))
            ImageDraw.Draw(label).text((label.width / 2, label.height / 2), f"{s.text}  ({x2 - x1 + y2 - y1:.3f} m)", fill=c, font=font(0.2), anchor="mm")
            label = label if flat else label.rotate(90, expand=True)
            shift = 0.22 * scale
            img.paste(label, (round(mid[0] - label.width / 2 - (0 if flat else shift)), round(mid[1] - label.height / 2 - (shift if flat else 0))), label)
    return img


def _dashes(d: ImageDraw.ImageDraw, corners, colour, width: int, scale: int) -> None:
    step = 0.12 * scale
    for (ax, ay), (bx, by) in zip(corners, corners[1:]):
        n = max(1, round((abs(bx - ax) + abs(by - ay)) / step))
        for i in range(0, n, 2):
            j = min(i + 1, n)
            d.line([(ax + (bx - ax) * i / n, ay + (by - ay) * i / n), (ax + (bx - ax) * j / n, ay + (by - ay) * j / n)], fill=colour, width=width)


def render(plan: Plan, name: str) -> bytes:
    scale = max(40, min(90, round(1400 / max(plan.plot.width_m, plan.plot.depth_m))))
    pages = [paint(plan, f, scale) for f in levels(plan)]
    head, foot = 70, 60
    img = Image.new("RGB", (max(900, sum(p.width for p in pages)), pages[0].height + head + foot), "white")
    d = ImageDraw.Draw(img)
    x = 0
    for f, page in enumerate(pages):
        img.paste(page, (x, head))
        d.text((x + 24, 22), f"{name} · {floor_name(f, plan)}" if name.isascii() else floor_name(f, plan), fill="#24323a", font=ImageFont.load_default(28))
        x += page.width
    half = len(DISCLAIMER) // 2
    cut = DISCLAIMER.index(" ", half)
    d.multiline_text((24, img.height - foot + 6), DISCLAIMER[:cut] + "\n" + DISCLAIMER[cut + 1:], fill="#5b6b73", font=ImageFont.load_default(17))
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()
