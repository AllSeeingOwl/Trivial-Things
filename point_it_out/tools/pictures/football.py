"""A football pitch from above, drawn to scale (105 m by 68 m)."""
import math

from .svg import Canvas, STROKE

LENGTH, WIDTH = 105, 68
SCALE = 8                 # pixels per metre
MARGIN = 30
LINE = '#ffffff'


def pictures():
    w = MARGIN * 2 + LENGTH * SCALE
    h = MARGIN * 2 + WIDTH * SCALE
    c = Canvas(w, h)
    c.rect(0, 0, w, h, fill='#4e8a3e')
    for i in range(14):                                    # mown stripes
        c.rect(MARGIN + i * 60, MARGIN, 60, WIDTH * SCALE, fill='#5d9b4b' if i % 2 else '#56943f')
    left, top = MARGIN, MARGIN
    right, bottom = MARGIN + LENGTH * SCALE, MARGIN + WIDTH * SCALE
    cx, cy = w / 2, h / 2

    def m(v):
        return v * SCALE

    line = {'fill': 'none', 'stroke': LINE, 'stroke_width': 3}
    c.rect(left, top, LENGTH * SCALE, WIDTH * SCALE, **line)
    c.line(cx, top, cx, bottom, stroke=LINE, stroke_width=3)
    c.circle(cx, cy, m(9.15), **line)
    c.circle(cx, cy, 4, fill=LINE)
    c.spot('centre_circle', cx - m(9.15), cy - m(9.15), 2 * m(9.15), 2 * m(9.15))
    c.spot('centre_spot', cx - 12, cy - 12, 24, 24)
    c.spot('halfway_line', cx - 12, top + 10, 24, cy - m(9.15) - 14 - top)
    c.spot('halfway_line', cx - 12, cy + m(9.15) + 4, 24, bottom - cy - m(9.15) - 14)
    c.spot('touchline', left + 30, top - 8, LENGTH * SCALE - 60, 16)
    c.spot('touchline', left + 30, bottom - 8, LENGTH * SCALE - 60, 16)

    for goal_x, sign in ((left, 1), (right, -1)):
        def x(metres):
            return goal_x + sign * m(metres)

        def box(name, x1, x2, y1, y2):
            c.spot(name, min(x1, x2), y1, abs(x2 - x1), y2 - y1)

        # Penalty area and goal area.
        pa_half, ga_half = m(40.32) / 2, m(18.32) / 2
        c.rect(min(goal_x, x(16.5)), cy - pa_half, m(16.5), 2 * pa_half, **line)
        box('penalty_area', goal_x, x(16.5), cy - pa_half, cy + pa_half)
        c.rect(min(goal_x, x(5.5)), cy - ga_half, m(5.5), 2 * ga_half, **line)
        box('goal_area', goal_x, x(5.5), cy - ga_half, cy + ga_half)
        # Penalty spot and the arc (the 'D') outside the area.
        c.circle(x(11), cy, 4, fill=LINE)
        box('penalty_spot', x(11) - 12, x(11) + 12, cy - 12, cy + 12)
        half_angle = math.degrees(math.acos(5.5 / 9.15))
        start = 0 if sign == 1 else 180
        a1, a2 = math.radians(start - half_angle), math.radians(start + half_angle)
        r = m(9.15)
        c.path(f'M{x(11) + r * math.cos(a1)},{cy + r * math.sin(a1)} '
               f'A{r},{r} 0 0,1 {x(11) + r * math.cos(a2)},{cy + r * math.sin(a2)}', **line)
        chord = r * math.sin(math.radians(half_angle))
        box('penalty_arc', x(16.5), x(11) + sign * r + sign, cy - chord, cy + chord)
        # Goal, outside the goal line.
        c.rect(min(goal_x, x(-2)), cy - m(3.66), m(2), m(7.32), fill='#ecf0f1', stroke=STROKE, stroke_width=2)
        box('goal', goal_x, goal_x - sign * 24, cy - m(3.66) - 4, cy + m(3.66) + 4)
        # Goal line either side of the penalty area.
        box('goal_line', goal_x - 12, goal_x + 12, top + 30, cy - pa_half - 6)
        box('goal_line', goal_x - 12, goal_x + 12, cy + pa_half + 6, bottom - 30)

    for corner_x, corner_y, start in ((left, top, 0), (right, top, 90), (right, bottom, 180), (left, bottom, 270)):
        r = m(1)
        a1, a2 = math.radians(start), math.radians(start + 90)
        c.path(f'M{corner_x + r * math.cos(a1)},{corner_y + r * math.sin(a1)} '
               f'A{r},{r} 0 0,1 {corner_x + r * math.cos(a2)},{corner_y + r * math.sin(a2)}', **line)
        c.line(corner_x, corner_y, corner_x, corner_y - 18, stroke='#f4d03f', stroke_width=2)
        c.polygon([(corner_x, corner_y - 18), (corner_x + 10, corner_y - 14), (corner_x, corner_y - 10)],
                  fill='#f4d03f')
        c.spot('corner_arc', corner_x - 14, corner_y - 14, 28, 28)
    return [c.picture('football_pitch.svg', containers=('penalty_area', 'centre_circle'))]
