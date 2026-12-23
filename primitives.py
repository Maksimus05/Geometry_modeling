"""Editable geometry for the CAD scene."""

# primitives.py: модели фигур, контуры и контрольные точки.
# primitive_ui.py: варианты построения и редактирование.
# snapping.py: объектные привязки.
# canvas_view.py и path_render.py: отрисовка и начертания.
# app.py: выделение, назначение стилей и удаление.
# print_svg.py: экспорт. test_primitives.py: проверки.

import math
from dataclasses import dataclass

from geometry import Point
from shapes import Shape


def distance(a, b):
    return math.hypot(a.x-b.x, a.y-b.y)


def angle(a, b):
    return math.degrees(math.atan2(b.y-a.y, b.x-a.x))


# LAB4: РАДИАЛЬНАЯ ТОЧКА — косинус даёт смещение по X, синус по Y.
def radial(c, r, degrees):
    t = math.radians(degrees)
    return Point(c.x+r*math.cos(t), c.y+r*math.sin(t))


def midpoint(a, b):
    return Point((a.x+b.x)/2, (a.y+b.y)/2)


# LAB4: ОКРУЖНОСТЬ ПО ТРЁМ ТОЧКАМ — вычисление центра.
def circumcenter(a, b, c):
    x, y = b.x-a.x, b.y-a.y
    u, v = c.x-a.x, c.y-a.y
    # LAB4: ЦЕНТР ПО ТРЁМ ТОЧКАМ — нулевой определитель означает вырожденный треугольник.
    det = 2*(x*v-y*u)
    if abs(det) <= 1e-12*math.hypot(x, y)*math.hypot(u, v):
        raise ValueError("Точки должны быть различны и не лежать на одной прямой.")
    return Point(a.x+((x*x+y*y)*v-(u*u+v*v)*y)/det,
                 a.y+(x*(u*u+v*v)-u*(x*x+y*y))/det)


@dataclass
# LAB4: ИЕРАРХИЯ — общие параметры, проверка и интерфейс новых фигур.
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
        # LAB4: ПЕРЕМЕЩЕНИЕ РУЧКИ — копируем параметры, чтобы исходная фигура сохранилась до применения.
        d = self.data.copy()
        if index == 0:
            d.update(x=p.x, y=p.y)
        else:
            self.move_handle(d, index, p)
        return type(self)(d, self.style_id)


XY = (("x", "X центра"), ("y", "Y центра"))


# LAB4: ОКРУЖНОСТЬ — контур, центр и ручка радиуса.
class Circle(Primitive):
    label = "Окружность"
    fields = XY + (("r", "Радиус"),)

    def path(self):
        # LAB4: КОНТУР ОКРУЖНОСТИ — точки через 5°, включая точку замыкания.
        return [radial(self.center, self.data["r"], i*5) for i in range(73)]

    def handles(self):
        return [self.center, radial(self.center, self.data["r"], 0)]

    def move_handle(self, d, index, p):
        # LAB4: РАДИУС РУЧКОЙ — расстояние от центра до новой точки.
        d["r"] = distance(self.center, p)


# LAB4: ДУГА — радиус, начальный и конечный углы, направление обхода.
class Arc(Circle):
    label = "Дуга"
    fields = Circle.fields + (("start", "Начальный угол, °"), ("end", "Конечный угол, °"))

    def sweep(self):
        # LAB4: ОБХОД ДУГИ — знак разности углов задаёт направление.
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
        # LAB4: РУЧКИ ДУГИ — меняем угол выбранного конца, сохраняя направление обхода.
        key, other = ("start", "end") if index == 1 else ("end", "start")
        t = angle(self.center, p)
        direction = 1 if self.sweep() > 0 else -1
        sign = direction if key == "end" else -direction
        d[key] = d[other] + sign*((sign*(t-d[other])) % 360)


# LAB4: ПРЯМОУГОЛЬНИК — размеры, фаски, скругления и угловые ручки.
class Rectangle(Primitive):
    label = "Прямоугольник"
    fields = XY + (("w", "Ширина"), ("h", "Высота"), ("chamfer", "Фаска"), ("rounding", "Скругление"))

    def __post_init__(self):
        super().__post_init__()
        d = self.data
        # LAB4: ОБРАБОТКА УГЛОВ — фаска или скругление ограничены половиной меньшей стороны.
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
            # LAB4: КОНТУР УГЛА — фаска соединяет две точки, скругление разбивает дугу на участки.
            samples = 12 if d["rounding"] else 1
            points.extend(radial(c, r, -90+i*90+j*90/samples) for j in range(samples+1))
        return points + points[:1]

    def handles(self):
        return [self.center, *self.corners()]

    def move_handle(self, d, index, p):
        d.update(w=2*abs(p.x-d["x"]), h=2*abs(p.y-d["y"]))
        for key in ("chamfer", "rounding"):
            d[key] = min(d[key], d["w"]/2, d["h"]/2)


# LAB4: ЭЛЛИПС — полуоси, поворот и ручки осей.
class Ellipse(Primitive):
    label = "Эллипс"
    fields = XY + (("a", "Первая полуось"), ("b", "Вторая полуось"), ("rotation", "Поворот, °"))

    def path(self):
        c, d = self.center, self.data
        t = math.radians(d["rotation"])
        # LAB4: КОНТУР ЭЛЛИПСА — точки на полуосях преобразуются поворотом и переносом к центру.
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
            # LAB4: ВТОРАЯ ПОЛУОСЬ — длина проекции ручки на перпендикуляр к первой оси.
            d["b"] = abs(-(p.x-d["x"])*math.sin(t)+(p.y-d["y"])*math.cos(t))


# LAB4: МНОГОУГОЛЬНИК — число углов, вписанный и описанный варианты.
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
        # LAB4: РАДИУС МНОГОУГОЛЬНИКА — у описанного варианта переводим расстояние до стороны в расстояние до вершины.
        r = d["r"]/math.cos(math.pi/n) if d["outer"] else d["r"]
        return [radial(self.center, r, d["rotation"]+i*360/n) for i in range(n+1)]


# LAB4: СПЛАЙН — интерполяция и перемещение контрольных точек.
class Spline(Primitive):
    label = "Сплайн"
    fields = ()

    @classmethod
    def from_points(cls, points, style_id="main"):
        if not 2 <= len(points) <= 200:
            raise ValueError("Нужно от 2 до 200 контрольных точек.")
        # LAB4: ТОЧКИ СПЛАЙНА — координаты хранятся попарно по индексам.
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
                # LAB4: КОНТУР СПЛАЙНА — веса Катмулла — Рома задают участок между двумя соседними точками.
                weights = (-t+2*t*t-t**3, 2-5*t*t+3*t**3,
                           t+4*t*t-3*t**3, -t*t+t**3)
                result.append(Point(sum(k*p.x for k,p in zip(weights,(a,b,c,d)))/2,
                                    sum(k*p.y for k,p in zip(weights,(a,b,c,d)))/2))
        return result + points[-1:]
