"""Screen-tolerance object snaps in drawing coordinates."""

import math

from geometry import Point
from primitives import Arc, Circle, Ellipse, Polygon, Rectangle, Spline, angle, distance, midpoint, radial
from shapes import SegmentShape


# LAB4: ПЕРЕСЕЧЕНИЕ — пересечение двух конечных участков контура.
def intersection(a,b,c,d):
    x,y = b.x-a.x,b.y-a.y
    u,v = d.x-c.x,d.y-c.y
    det = x*v-y*u
    # Нулевой определитель означает параллельные или совпадающие прямые.
    if abs(det) <= 1e-12*math.hypot(x,y)*math.hypot(u,v):
        return None
    dx,dy = c.x-a.x,c.y-a.y
    t,s = (dx*v-dy*u)/det,(dx*y-dy*x)/det
    # Параметры от 0 до 1 оставляют только пересечение внутри обоих участков.
    if 0 <= t <= 1 and 0 <= s <= 1:
        return Point(a.x+t*x,a.y+t*y)
    return None


# LAB4: ОБЪЕКТНЫЕ ПРИВЯЗКИ — поиск ближайшего кандидата.
def nearest_snap(shapes, cursor, tolerance, anchor=None):
    candidates = []
    nearby = []

    def offer(label, p):
        # Допуск отсекает точки, слишком далёкие от курсора.
        error = distance(p,cursor)
        if error <= tolerance:
            candidates.append((error,label,p))

    for obj in shapes:
        segment = isinstance(obj,SegmentShape)
        path = [obj.p1,obj.p2] if segment else obj.path()
        # LAB4: КОНЕЦ — первая и последняя точки открытого контура.
        if segment or isinstance(obj, (Arc,Spline)):
            offer("Конец",path[0])
            offer("Конец",path[-1])
        # LAB4: ЦЕНТР — берём координаты центра из модели фигуры.
        if not segment and not isinstance(obj,Spline):
            offer("Центр",obj.center)
        # LAB4: СЕРЕДИНА ДУГИ — прибавляем половину угла обхода к начальному углу.
        if isinstance(obj,Arc):
            offer("Середина",radial(obj.center,obj.data["r"],obj.data["start"]+obj.sweep()/2))
        # LAB4: КОНЕЦ ЗАМКНУТОЙ ФИГУРЫ — вершины или концы полуосей эллипса.
        if isinstance(obj,(Rectangle,Polygon)):
            for p in (obj.corners() if isinstance(obj,Rectangle) else path[:-1]):
                offer("Конец",p)
        if isinstance(obj,Ellipse):
            for p in path[::18]:
                offer("Конец",p)
        # LAB4: КАСАТЕЛЬНАЯ И ПЕРПЕНДИКУЛЯР — кандидаты для окружности и дуги.
        if isinstance(obj,Circle) and not isinstance(obj,Polygon) and anchor:
            c,r = obj.center,obj.data["r"]
            base = angle(c,anchor)
            length = distance(c,anchor)
            # Для дуги оставляем точки только в пределах её углового диапазона.
            def on_arc(t):
                if not isinstance(obj,Arc):
                    return True
                sign = 1 if obj.sweep() > 0 else -1
                return (sign*(t-obj.data["start"]))%360 <= abs(obj.sweep())+1e-9
            # LAB4: ПЕРПЕНДИКУЛЯР К ОКРУЖНОСТИ — две точки на прямой через центр и anchor.
            if length:
                for t in (base,base+180):
                    if on_arc(t):
                        offer("Перпендикуляр",radial(c,r,t))
            # LAB4: КАСАТЕЛЬНАЯ — радиус перпендикулярен касательной, поэтому cos(alpha) = r / length.
            if length >= r:
                alpha = math.degrees(math.acos(r/length))
                for t in (base-alpha,base+alpha):
                    if on_arc(t):
                        offer("Касательная",radial(c,r,t))
        linear = segment or isinstance(obj,(Rectangle,Polygon))
        sides = (obj.corners()+obj.corners()[:1] if isinstance(obj,Rectangle) else path)
        # LAB4: СЕРЕДИНА СТОРОНЫ — среднее координат её концов.
        if linear:
            for a,b in zip(sides,sides[1:]):
                offer("Середина",midpoint(a,b))
        # Для пересечения и проекции достаточно участков вблизи курсора.
        for a,b in zip(path,path[1:]):
            if not (min(a.x,b.x)-tolerance <= cursor.x <= max(a.x,b.x)+tolerance
                    and min(a.y,b.y)-tolerance <= cursor.y <= max(a.y,b.y)+tolerance):
                continue
            nearby.append((obj,a,b))
            # LAB4: ПЕРПЕНДИКУЛЯР К ОТРЕЗКУ — проекция предыдущей точки.
            if anchor and linear:
                x,y = b.x-a.x,b.y-a.y
                norm = x*x+y*y
                if norm:
                    # Скалярное произведение даёт положение проекции вдоль участка.
                    t = ((anchor.x-a.x)*x+(anchor.y-a.y)*y)/norm
                    if 0 <= t <= 1:
                        offer("Перпендикуляр",Point(a.x+t*x,a.y+t*y))
    # LAB4: ПЕРЕСЕЧЕНИЕ КОНТУРОВ — сравниваем участки разных фигур.
    # Для кривых участки взяты из ломаной path(), поэтому результат приближённый.
    for i,(obj,a,b) in enumerate(nearby):
        for other,c,d in nearby[:i]:
            if obj is not other:
                p = intersection(a,b,c,d)
                if p is not None:
                    offer("Пересечение",p)
    # LAB4: ВЫБОР ПРИВЯЗКИ — побеждает ближайшая к курсору точка.
    if candidates:
        _,label,p = min(candidates,key=lambda item:item[0])
        return label,p
