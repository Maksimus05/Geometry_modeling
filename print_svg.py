"""Export scene geometry to a printable A4 SVG in millimetres."""

import math
from xml.etree import ElementTree as ET

from line_styles import stroke_points
from path_render import styled_path
from shapes import SegmentShape


# LAB4: ЭКСПОРТ SVG — отрезки и контуры новых фигур на одном листе.
def export_segments(path, shapes, palette, color):
    width, height = 297, 210
    paths = [[shape.p1,shape.p2] if isinstance(shape,SegmentShape) else shape.path() for shape in shapes]
    points = [point for path_points in paths for point in path_points]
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
    left = (width - nx * scale) / 2 #масштаб
    root = ET.Element("svg", xmlns="http://www.w3.org/2000/svg",
                      width=f"{width}mm", height=f"{height}mm",
                      viewBox=f"0 0 {width} {height}")
    for shape, path_points in zip(shapes,paths):
        style = palette.styles[shape.style_id]
        points = [(left+(p.x-xmin)/extent*scale,top+(ymax-p.y)/extent*scale) for p in path_points]
        if isinstance(shape,SegmentShape):
            points = stroke_points(style,*points[0],*points[1],1)
        else:
            points = styled_path(style,points,1)
        attrs = {"fill": "none", "stroke": color, "stroke-width": str(style.width)}
        if style.pattern():
            attrs["stroke-dasharray"] = " ".join(map(str, style.pattern()))
        ET.SubElement(root, "polyline", points=" ".join(f"{x:.5f},{y:.5f}" for x, y in points), **attrs)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
