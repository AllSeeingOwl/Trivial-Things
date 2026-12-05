"""A dartboard with the standard number order. The treble and double rings are
drawn wider than on a real board so they can be pointed at."""
import math

from .svg import Canvas, STROKE

SIZE = 640
C = SIZE / 2
ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]
BULL, OUTER_BULL = 14, 34
TREBLE_IN, TREBLE_OUT = 140, 164
DOUBLE_IN, DOUBLE_OUT = 232, 256
NUMBER_R, EDGE = 280, 306
BLACK, CREAM, RED, GREEN = '#1b1b1b', '#f3e6c4', '#c0392b', '#1e8449'


def _point(bearing, r):
    rad = math.radians(bearing)
    return C + r * math.sin(rad), C - r * math.cos(rad)


def _wedge(c, bearing, r1, r2, fill):
    a1, a2 = bearing - 9, bearing + 9
    p1, p2, p3, p4 = _point(a1, r1), _point(a1, r2), _point(a2, r2), _point(a2, r1)
    c.path(f'M{p1[0]:.2f},{p1[1]:.2f} L{p2[0]:.2f},{p2[1]:.2f} A{r2},{r2} 0 0,1 {p3[0]:.2f},{p3[1]:.2f} '
           f'L{p4[0]:.2f},{p4[1]:.2f} A{r1},{r1} 0 0,0 {p1[0]:.2f},{p1[1]:.2f} Z',
           fill=fill, stroke='#b8b8b8', stroke_width=1)


def pictures():
    c = Canvas(SIZE, SIZE)
    c.rect(0, 0, SIZE, SIZE, fill='#ffffff')
    c.circle(C, C, EDGE, fill=BLACK, stroke=STROKE, stroke_width=3)
    for i, n in enumerate(ORDER):
        bearing = i * 18
        single, ring = (BLACK, RED) if i % 2 == 0 else (CREAM, GREEN)
        _wedge(c, bearing, OUTER_BULL, TREBLE_IN, single)
        _wedge(c, bearing, TREBLE_IN, TREBLE_OUT, ring)
        _wedge(c, bearing, TREBLE_OUT, DOUBLE_IN, single)
        _wedge(c, bearing, DOUBLE_IN, DOUBLE_OUT, ring)
        x, y = _point(bearing, NUMBER_R)
        c.text(x, y + 9, str(n), font_size=26, font_weight='bold', fill='#ffffff', text_anchor='middle')
        c.spot(f'number_{n}', x - 17, y - 17, 34, 34)
        # Three small boxes along each treble and double, so the whole curved cell counts.
        for name, radius, spread in ((f'treble_{n}', (TREBLE_IN + TREBLE_OUT) / 2, 5),
                                     (f'double_{n}', (DOUBLE_IN + DOUBLE_OUT) / 2, 5.5)):
            for offset in (0, -spread, spread):
                x, y = _point(bearing + offset, radius)
                c.spot(name, x - 9, y - 9, 18, 18)
    c.circle(C, C, OUTER_BULL, fill=GREEN, stroke='#b8b8b8', stroke_width=1)
    c.circle(C, C, BULL, fill=RED, stroke='#b8b8b8', stroke_width=1)
    c.spot('bull', C - BULL, C - BULL, 2 * BULL, 2 * BULL)
    mid = (BULL + OUTER_BULL) / 2
    for bearing in (0, 90, 180, 270):
        x, y = _point(bearing, mid)
        c.spot('outer_bull', x - 8.5, y - 8.5, 17, 17)
    return [c.picture('dartboard.svg', blank=True)]
