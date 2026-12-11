"""Export scene geometry to a printable A4 SVG in millimetres."""

import math
from xml.etree import ElementTree as ET

from line_styles import stroke_points


def export_segments(path, shapes, palette, color):
    width, height = 297, 210
    points = [point for shape in shapes for point in (shape.p1, shape.p2)]
    xmin, xmax = min(p.x for p in points), max(p.x for p in points)
    ymin, ymax = min(p.y for p in points), max(p.y for p in points)
    dx, dy = xmax - xmin, ymax - ymin
    extent = max(dx, dy)
    if not math.isfinite(extent):
        raise ValueError("Слишком большой диапазон координат для экспорта.")
    extent = extent or 1
    nx, ny = dx / extent, dy / extent
    scale = min((width - 20) / nx if nx else float("inf"),
                (height - 20) / ny if ny else float("inf"))
    if not dx and not dy:
        scale = 1
    left = (width - nx * scale) / 2
    top = (height - ny * scale) / 2
    root = ET.Element("svg", xmlns="http://www.w3.org/2000/svg",
                      width=f"{width}mm", height=f"{height}mm",
                      viewBox=f"0 0 {width} {height}")
    for shape in shapes:
        style = palette.styles[shape.style_id]
        p1, p2 = shape.p1, shape.p2
        points = stroke_points(style, left + (p1.x-xmin)/extent*scale, top + (ymax-p1.y)/extent*scale,
                               left + (p2.x-xmin)/extent*scale, top + (ymax-p2.y)/extent*scale, 1)
        attrs = {"fill": "none", "stroke": color, "stroke-width": str(style.width)}
        if style.pattern():
            attrs["stroke-dasharray"] = " ".join(map(str, style.pattern()))
        ET.SubElement(root, "polyline", points=" ".join(f"{x:.5f},{y:.5f}" for x, y in points), **attrs)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
