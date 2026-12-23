"""Shared line styles and their geometry in output units."""

import math
from dataclasses import dataclass, replace
from uuid import uuid4


@dataclass(frozen=True)
class LineStyle:
    name: str
    kind: str
    width: float
    dash: float = 5
    gap: float = 2
    template: str = ""
    wavelength: float = 4
    break_width: float = 4
    break_height: float = 2
    # LAB4: ПАРАМЕТРЫ ЛИНИЙ — количество изломов и амплитуда волны.
    break_count: int = 1
    amplitude: float = .7

    def pattern(self):
        dots = {"dash": 0, "dot": 1, "double": 2}.get(self.kind)
        if dots is None:
            return ()
        return (self.dash, self.gap) + (self.width, self.gap) * dots


PRESETS = {
    "main": LineStyle("Сплошная основная", "solid", .8),
    "thin": LineStyle("Сплошная тонкая", "solid", .4),
    "wave": LineStyle("Сплошная волнистая", "wave", .4),
    "dash": LineStyle("Штриховая", "dash", .4, 5, 1.5),
    "heavy": LineStyle("Штрихпунктирная утолщенная", "dot", .5, 5, 3.5),
    "axis": LineStyle("Штрихпунктирная тонкая", "dot", .4, 12, 4),
    "double": LineStyle("Штрихпунктирная с двумя точками", "double", .4, 12, 5),
    "break": LineStyle("Сплошная тонкая с изломами", "break", .4),
}

LIMITS = {"dash": (2, 8, 1, 2), "heavy": (3, 8, 3, 4),
          "axis": (5, 30, 3, 5), "double": (5, 30, 4, 6)}


class LinePalette:
    def __init__(self):
        self.styles = PRESETS.copy()

    @staticmethod
    def width_limits(template, main_width, standard):
        if template == "main":
            return .5, 1.4
        if not standard:
            return .25, .7
        if template == "heavy":
            return main_width / 2, main_width * 2 / 3
        return max(.25, main_width / 3), main_width / 2

    def save(self, key, name, template, width, dash, gap, wavelength=4, *,
             break_width=4, break_height=2, break_count=1, amplitude=.7):
        if key in PRESETS:
            template = key
            name = PRESETS[key].name
        name = name.strip()
        if not name or any(s.name.casefold() == name.casefold()
                           for k, s in self.styles.items() if k != key):
            raise ValueError("Введите уникальное название стиля.")
        base = PRESETS[template]
        old_main = self.styles["main"].width
        low, high = self.width_limits(template, old_main, key in PRESETS)
        if not math.isfinite(width) or not low - 1e-9 <= width <= high + 1e-9:
            raise ValueError(f"Толщина: {low:.6g}–{high:.6g} мм.")
        if base.pattern():
            a, b, c, d = LIMITS[template] if key in PRESETS else (.1, 30, .1, 10)
            if not (a <= dash <= b and c <= gap <= d):
                raise ValueError(f"Штрих: {a:g}–{b:g} мм. Интервал: {c:g}–{d:g} мм.")
        else:
            dash, gap = base.dash, base.gap
        if base.kind == "wave":
            if not .1 <= amplitude <= 20:
                raise ValueError("Амплитуда волны: 0,1–20 мм.")
            if not 1 - 1e-9 <= wavelength <= 100 + 1e-9:
                raise ValueError("Шаг волны: от 1 до 100 мм.")
            wavelength = min(100, max(1, wavelength))
        else:
            wavelength = base.wavelength
            amplitude = base.amplitude
        if base.kind == "break":
            if type(break_count) is not int or not 1 <= break_count <= 100:
                raise ValueError("Количество изломов: целое число от 1 до 100.")
            if not 1 <= break_width <= 100 or not .1 <= break_height <= 20:
                raise ValueError("Ширина излома: 1–100 мм. Высота выступа: 0,1–20 мм.")
        else:
            break_width, break_height = base.break_width, base.break_height
            break_count = base.break_count
        key = key or uuid4().hex
        self.styles[key] = replace(base, name=name, width=width, dash=dash, gap=gap,
                                   template=template, wavelength=wavelength,
                                   break_width=break_width, break_height=break_height,
                                   break_count=break_count, amplitude=amplitude)
        if key == "main":
            for other in PRESETS.keys() - {"main"}:
                style = self.styles[other]
                low, high = self.width_limits(other, width, True)
                scaled = style.width * width / old_main
                self.styles[other] = replace(style, width=min(high, max(low, scaled)))
        return key


def stroke_points(style, x1, y1, x2, y2, units, viewport=None):
    length = math.hypot(x2 - x1, y2 - y1)
    if not length or style.kind not in ("wave", "break"):
        return [(x1, y1), (x2, y2)]
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    if style.kind == "break":
        half_width = style.break_width * units / 2
        section = length / style.break_count
        span = min(half_width, section / 5)
        height = style.break_height * units * (span / half_width)
        profile = [(0, 0)]
        for i in range(style.break_count):
            middle = (i + .5) * section
            profile.extend([(middle-span, 0), (middle-span/3, -height),
                            (middle+span/3, height), (middle+span, 0)])
        profile.append((length, 0))
    else:
        step = style.wavelength * units / 8
        start, stop = 0, math.ceil(length / step)
        if viewport:
            w, h = viewport
            margin = style.amplitude * units
            projections = [(x-x1)*ux + (y-y1)*uy
                           for x in (-margin, w+margin) for y in (-margin, h+margin)]
            start = max(start, math.floor(min(projections) / step) - 4)
            stop = min(stop, math.ceil(max(projections) / step) + 4)
        profile = [(i * step, style.amplitude * units * math.sin(i * math.pi / 4))
                   for i in range(start, stop)]
        if stop == math.ceil(length / step):
            profile.append((length, 0))
    return [(x1 + ux*t - uy*n, y1 + uy*t + ux*n) for t, n in profile]
