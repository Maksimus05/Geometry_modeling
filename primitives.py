"""Editable geometry for the CAD scene."""

import math
from dataclasses import dataclass

from geometry import Point
from shapes import Shape


def distance(a, b):
    return math.hypot(a.x-b.x, a.y-b.y)


def angle(a, b):
    return math.degrees(math.atan2(b.y-a.y, b.x-a.x))


def radial(c, r, degrees):
    t = math.radians(degrees)
    return Point(c.x+r*math.cos(t), c.y+r*math.sin(t))


def midpoint(a, b):
    return Point((a.x+b.x)/2, (a.y+b.y)/2)


def circumcenter(a, b, c):
    x, y = b.x-a.x, b.y-a.y
    u, v = c.x-a.x, c.y-a.y
    det = 2*(x*v-y*u)
    if abs(det) <= 1e-12*math.hypot(x, y)*math.hypot(u, v):
        raise ValueError("Точки должны быть различны и не лежать на одной прямой.")
    return Point(a.x+((x*x+y*y)*v-(u*u+v*v)*y)/det,
                 a.y+(x*(u*u+v*v)-u*(x*x+y*y))/det)


@dataclass
class Primitive(Shape):
    data: dict
    style_id: str = "main"
    label = ""
    fields = ()

    def __post_init__(self):
        if not all(math.isfinite(v) for v in self.data.values()):
            raise ValueError("Параметры должны быть конечными числами.")
        for key in ("r", "w", "h", "a", "b"):
            if key in self.data and self.data[key] <= 0:
                raise ValueError("Размеры должны быть положительными.")

    @property
    def center(self):
        return Point(self.data["x"], self.data["y"])

    def title(self, index):
        return f"{index}: {self.label}"

    def draw(self, canvas, *, index, active):
        canvas.draw_primitive(self, active)

    def handles(self):
        return [self.center]

    def moved(self, index, p):
        d = self.data.copy()
        if index == 0:
            d.update(x=p.x, y=p.y)
        else:
            self.move_handle(d, index, p)
        return type(self)(d, self.style_id)


XY = (("x", "X центра"), ("y", "Y центра"))


class Circle(Primitive):
    label = "Окружность"
    fields = XY + (("r", "Радиус"),)

    def path(self):
        return [radial(self.center, self.data["r"], i*5) for i in range(73)]

    def handles(self):
        return [self.center, radial(self.center, self.data["r"], 0)]

    def move_handle(self, d, index, p):
        d["r"] = distance(self.center, p)


class Arc(Circle):
    label = "Дуга"
    fields = Circle.fields + (("start", "Начальный угол, °"), ("end", "Конечный угол, °"))

    def sweep(self):
        delta = self.data["end"]-self.data["start"]
        return (delta % 360 or 360) if delta >= 0 else -((-delta) % 360 or 360)

    def path(self):
        sweep = self.sweep()
        count = max(2, math.ceil(abs(sweep)/5))
        return [radial(self.center, self.data["r"], self.data["start"]+sweep*i/count)
                for i in range(count+1)]

    def handles(self):
        path = self.path()
        return [self.center, path[0], path[-1]]

    def move_handle(self, d, index, p):
        super().move_handle(d, index, p)
        key, other = ("start", "end") if index == 1 else ("end", "start")
        t = angle(self.center, p)
        direction = 1 if self.sweep() > 0 else -1
        sign = direction if key == "end" else -direction
        d[key] = d[other] + sign*((sign*(t-d[other])) % 360)


class Rectangle(Primitive):
    label = "Прямоугольник"
    fields = XY + (("w", "Ширина"), ("h", "Высота"), ("chamfer", "Фаска"), ("rounding", "Скругление"))

    def __post_init__(self):
        super().__post_init__()
        d = self.data
        limit = min(d["w"], d["h"])/2
        if not all(0 <= d[k] <= limit for k in ("chamfer", "rounding")) or d["chamfer"]*d["rounding"]:
            raise ValueError("Задайте одну обработку углов, не больше половины меньшей стороны.")

    def corners(self):
        c, d = self.center, self.data
        w, h = d["w"]/2, d["h"]/2
        return [Point(c.x+sx*w, c.y+sy*h) for sx, sy in ((1,-1),(1,1),(-1,1),(-1,-1))]

    def path(self):
        d = self.data
        r = d["rounding"] or d["chamfer"]
        points = []
        for i, (p, signs) in enumerate(zip(self.corners(), ((1,-1),(1,1),(-1,1),(-1,-1)))):
            if not r:
                points.append(p)
                continue
            c = Point(p.x-signs[0]*r, p.y-signs[1]*r)
            samples = 12 if d["rounding"] else 1
            points.extend(radial(c, r, -90+i*90+j*90/samples) for j in range(samples+1))
        return points + points[:1]

    def handles(self):
        return [self.center, *self.corners()]

    def move_handle(self, d, index, p):
        d.update(w=2*abs(p.x-d["x"]), h=2*abs(p.y-d["y"]))
        for key in ("chamfer", "rounding"):
            d[key] = min(d[key], d["w"]/2, d["h"]/2)


class Ellipse(Primitive):
    label = "Эллипс"
    fields = XY + (("a", "Первая полуось"), ("b", "Вторая полуось"), ("rotation", "Поворот, °"))

    def path(self):
        c, d = self.center, self.data
        t = math.radians(d["rotation"])
        ct, st = math.cos(t), math.sin(t)
        result = []
        for i in range(73):
            u, v = d["a"]*math.cos(i*math.tau/72), d["b"]*math.sin(i*math.tau/72)
            result.append(Point(c.x+u*ct-v*st, c.y+u*st+v*ct))
        return result

    def handles(self):
        c, d = self.center, self.data
        return [c, radial(c, d["a"], d["rotation"]), radial(c, d["b"], d["rotation"]+90)]

    def move_handle(self, d, index, p):
        if index == 1:
            d.update(a=distance(self.center, p), rotation=angle(self.center,p))
        else:
            t = math.radians(d["rotation"])
            d["b"] = abs(-(p.x-d["x"])*math.sin(t)+(p.y-d["y"])*math.cos(t))


class Polygon(Circle):
    label = "Многоугольник"
    fields = Circle.fields + (("sides", "Число углов"), ("outer", "Описанный (0/1)"), ("rotation", "Поворот, °"))

    def __post_init__(self):
        super().__post_init__()
        n = self.data["sides"]
        if not 3 <= n <= 200 or n != int(n) or self.data["outer"] not in (0,1):
            raise ValueError("Углов: 3–200. Вариант: 0 — вписанный, 1 — описанный.")

    def path(self):
        d = self.data
        n = int(d["sides"])
        r = d["r"]/math.cos(math.pi/n) if d["outer"] else d["r"]
        return [radial(self.center, r, d["rotation"]+i*360/n) for i in range(n+1)]


class Spline(Primitive):
    label = "Сплайн"
    fields = ()

    @classmethod
    def from_points(cls, points, style_id="main"):
        if not 2 <= len(points) <= 200:
            raise ValueError("Нужно от 2 до 200 контрольных точек.")
        return cls({f"{axis}{i}": getattr(p, axis) for i,p in enumerate(points)
                    for axis in ("x", "y")}, style_id)

    def handles(self):
        return [Point(self.data[f"x{i}"], self.data[f"y{i}"]) for i in range(len(self.data)//2)]

    def moved(self, index, p):
        points = self.handles()
        points[index] = p
        return self.from_points(points, self.style_id)

    def path(self):
        points = self.handles()
        result = []
        for i, (b,c) in enumerate(zip(points, points[1:])):
            a, d = points[max(0,i-1)], points[min(len(points)-1,i+2)]
            for j in range(16):
                t = j/16
                weights = (-t+2*t*t-t**3, 2-5*t*t+3*t**3,
                           t+4*t*t-3*t**3, -t*t+t**3)
                result.append(Point(sum(k*p.x for k,p in zip(weights,(a,b,c,d)))/2,
                                    sum(k*p.y for k,p in zip(weights,(a,b,c,d)))/2))
        return result + points[-1:]
