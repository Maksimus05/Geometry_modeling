"""Map a line style profile onto a polyline by arc length."""

import math
from bisect import bisect_right

from line_styles import stroke_points


# LAB4: ВОЛНЫ И ИЗЛОМЫ НА КОНТУРЕ — перенос профиля по длине пути.
def styled_path(style, points, units):
    if len(points) < 2 or style.kind not in ("wave", "break"):
        return points
    vertices = [points[0]]
    lengths = [0.]
    for p in points[1:]:
        length = math.dist(vertices[-1], p)
        if length:
            vertices.append(p)
            lengths.append(lengths[-1]+length)
    if len(vertices) < 2 or not math.isfinite(lengths[-1]):
        return points
    # Limit tessellation for very large off-screen geometry.
    if style.kind == "wave" and lengths[-1] / (style.wavelength*units) > 2500:
        return points
    profile = stroke_points(style,0,0,lengths[-1],0,units)
    samples = sorted(set(lengths).union(t for t,_ in profile))
    result = []
    j = 0
    for t in samples:
        while j+1 < len(profile)-1 and profile[j+1][0] < t:
            j += 1
        a,n = profile[j]
        b,m = profile[j+1]
        if b != a:
            n += (m-n)*(t-a)/(b-a)
        i = min(len(vertices)-2,bisect_right(lengths,t)-1)
        x,y = vertices[i]
        u,v = vertices[i+1]
        length = lengths[i+1]-lengths[i]
        dx,dy = (u-x)/length,(v-y)/length
        along = t-lengths[i]
        result.append((x+dx*along-dy*n,y+dy*along+dx*n))
    return result
