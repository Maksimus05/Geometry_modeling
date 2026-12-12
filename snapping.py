"""Screen-tolerance object snaps in drawing coordinates."""

import math

from geometry import Point
from primitives import Arc, Circle, Ellipse, Polygon, Rectangle, Spline, angle, distance, midpoint, radial
from shapes import SegmentShape


def intersection(a,b,c,d):
    x,y = b.x-a.x,b.y-a.y
    u,v = d.x-c.x,d.y-c.y
    det = x*v-y*u
    if abs(det) <= 1e-12*math.hypot(x,y)*math.hypot(u,v):
        return None
    dx,dy = c.x-a.x,c.y-a.y
    t,s = (dx*v-dy*u)/det,(dx*y-dy*x)/det
    if 0 <= t <= 1 and 0 <= s <= 1:
        return Point(a.x+t*x,a.y+t*y)
    return None


def nearest_snap(shapes, cursor, tolerance, anchor=None):
    candidates = []
    nearby = []

    def offer(label, p):
        error = distance(p,cursor)
        if error <= tolerance:
            candidates.append((error,label,p))

    for obj in shapes:
        segment = isinstance(obj,SegmentShape)
        path = [obj.p1,obj.p2] if segment else obj.path()
        if segment or isinstance(obj, (Arc,Spline)):
            offer("Конец",path[0])
            offer("Конец",path[-1])
        if not segment and not isinstance(obj,Spline):
            offer("Центр",obj.center)
        if isinstance(obj,Arc):
            offer("Середина",radial(obj.center,obj.data["r"],obj.data["start"]+obj.sweep()/2))
        if isinstance(obj,(Rectangle,Polygon)):
            for p in (obj.corners() if isinstance(obj,Rectangle) else path[:-1]):
                offer("Конец",p)
        if isinstance(obj,Ellipse):
            for p in path[::18]:
                offer("Конец",p)
        if isinstance(obj,Circle) and not isinstance(obj,Polygon) and anchor:
            c,r = obj.center,obj.data["r"]
            base = angle(c,anchor)
            length = distance(c,anchor)
            def on_arc(t):
                if not isinstance(obj,Arc):
                    return True
                sign = 1 if obj.sweep() > 0 else -1
                return (sign*(t-obj.data["start"]))%360 <= abs(obj.sweep())+1e-9
            if length:
                for t in (base,base+180):
                    if on_arc(t):
                        offer("Перпендикуляр",radial(c,r,t))
            if length >= r:
                alpha = math.degrees(math.acos(r/length))
                for t in (base-alpha,base+alpha):
                    if on_arc(t):
                        offer("Касательная",radial(c,r,t))
        linear = segment or isinstance(obj,(Rectangle,Polygon))
        sides = (obj.corners()+obj.corners()[:1] if isinstance(obj,Rectangle) else path)
        if linear:
            for a,b in zip(sides,sides[1:]):
                offer("Середина",midpoint(a,b))
        for a,b in zip(path,path[1:]):
            if not (min(a.x,b.x)-tolerance <= cursor.x <= max(a.x,b.x)+tolerance
                    and min(a.y,b.y)-tolerance <= cursor.y <= max(a.y,b.y)+tolerance):
                continue
            nearby.append((obj,a,b))
            if anchor and linear:
                x,y = b.x-a.x,b.y-a.y
                norm = x*x+y*y
                if norm:
                    t = ((anchor.x-a.x)*x+(anchor.y-a.y)*y)/norm
                    if 0 <= t <= 1:
                        offer("Перпендикуляр",Point(a.x+t*x,a.y+t*y))
    for i,(obj,a,b) in enumerate(nearby):
        for other,c,d in nearby[:i]:
            if obj is not other:
                p = intersection(a,b,c,d)
                if p is not None:
                    offer("Пересечение",p)
    if candidates:
        _,label,p = min(candidates,key=lambda item:item[0])
        return label,p
