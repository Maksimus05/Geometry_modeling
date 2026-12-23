import unittest

from geometry import Point, Segment
from primitive_ui import build_shape
from primitives import Arc, Circle, Ellipse, Polygon, Rectangle, Spline
from shapes import SegmentShape
from snapping import nearest_snap


# LAB4: ТЕСТЫ — построение фигур, ручки и привязки.
class PrimitiveTests(unittest.TestCase):
    def test_circle_construction_modes(self):
        a, b, c = Point(3, 0), Point(0, 3), Point(-3, 0)
        center = Point(0, 0)
        for mode, points in enumerate(([center, a], [center, Point(6, 0)], [a, c], [a, b, c])):
            shape = build_shape(Circle, mode, points, [], "main")
            self.assertEqual(shape.center, center)
            self.assertEqual(shape.data["r"], 3)
            self.assertEqual(shape.moved(1, Point(5, 0)).data["r"], 5)

    def test_arc_goes_through_second_point(self):
        shape = build_shape(Arc, 0, [Point(1, 0), Point(0, -1), Point(-1, 0)], [], "main")
        self.assertAlmostEqual(shape.sweep(), -180)
        middle = shape.path()[len(shape.path()) // 2]
        self.assertAlmostEqual(middle.y, -1)

    def test_closed_contours_and_spline_handles(self):
        a, b, c = Point(0, 0), Point(4, 0), Point(1, 3)
        shapes = [build_shape(Rectangle, 4, [a, c], [.2], "dash"),
                  build_shape(Ellipse, 0, [a, b, c], [], "dash"),
                  build_shape(Polygon, 0, [a, b], [6, 1], "dash")]
        for shape in shapes:
            x, y = shape.path()[0], shape.path()[-1]
            self.assertAlmostEqual(x.x, y.x)
            self.assertAlmostEqual(x.y, y.y)
        spline = Spline.from_points([a, b, c]).moved(1, Point(5, 0))
        self.assertEqual(spline.handles()[1], Point(5, 0))
        self.assertEqual(spline.path()[-1], c)

    def test_snaps(self):
        first = SegmentShape(Segment(Point(0, 0), Point(6, 0)))
        second = SegmentShape(Segment(Point(2, -2), Point(2, 2)))
        self.assertEqual(nearest_snap([first], Point(3, .01), .1), ("Середина", Point(3, 0)))
        self.assertEqual(nearest_snap([first, second], Point(2.01, .01), .1)[1], Point(2, 0))
        self.assertEqual(nearest_snap([first], Point(4, .01), .1, Point(4, 3)),
                         ("Перпендикуляр", Point(4, 0)))
        circle = Circle(dict(x=0, y=0, r=1))
        tangent = Point(.5, 3**.5/2)
        self.assertEqual(nearest_snap([circle], tangent, .1, Point(2, 0))[0], "Касательная")
