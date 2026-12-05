"""A 16-point compass rose. Only N, E, S and W are lettered."""
import math

from .svg import Canvas, STROKE

SIZE = 600
C = SIZE / 2
NAMES = ['n', 'nne', 'ne', 'ene', 'e', 'ese', 'se', 'sse', 's', 'ssw', 'sw', 'wsw', 'w', 'wnw', 'nw', 'nnw']
# (tip radius, half-width at the base, spot centre radius, spot size) for cardinal, ordinal and 16-wind points
STYLE = {0: (225, 30, 225, 70), 1: (180, 24, 165, 56), 2: (140, 16, 118, 44)}


def _point(bearing, radius):
    rad = math.radians(bearing)
    return C + radius * math.sin(rad), C - radius * math.cos(rad)


def pictures():
    c = Canvas(SIZE, SIZE)
    c.circle(C, C, 292, fill='#fdf6e3', stroke=STROKE, stroke_width=3)
    for deg in range(0, 360, 10):
        x1, y1 = _point(deg, 292)
        x2, y2 = _point(deg, 282 if deg % 30 else 276)
        c.line(x1, y1, x2, y2, stroke=STROKE, stroke_width=2)
    c.circle(C, C, 150, fill='none', stroke='#b0a58f', stroke_width=1.5)
    # Draw the smallest points first so the bigger ones sit on top.
    for level in (2, 1, 0):
        for i, name in enumerate(NAMES):
            kind = 0 if i % 4 == 0 else (1 if i % 2 == 0 else 2)
            if kind != level:
                continue
            bearing = i * 22.5
            tip_r, half, spot_r, spot = STYLE[kind]
            tip = _point(bearing, tip_r)
            base = 36 if kind == 0 else 26
            left = _point(bearing - math.degrees(math.atan2(half, base)), math.hypot(half, base))
            right = _point(bearing + math.degrees(math.atan2(half, base)), math.hypot(half, base))
            dark, light = {0: ('#2c3e50', '#d5dbdb'), 1: ('#7b241c', '#f5b7b1'), 2: ('#1f618d', '#aed6f1')}[kind]
            # Each point is two halves, one dark and one light, like a printed compass rose.
            c.polygon([(C, C), left, tip], fill=dark, stroke=STROKE, stroke_width=1)
            c.polygon([(C, C), right, tip], fill=light, stroke=STROKE, stroke_width=1)
            sx, sy = _point(bearing, spot_r)
            c.spot(f'dir_{name}', sx - spot / 2, sy - spot / 2, spot, spot)
    c.circle(C, C, 10, fill='#fdf6e3', stroke=STROKE, stroke_width=2)
    for letter, bearing in (('N', 0), ('E', 90), ('S', 180), ('W', 270)):
        x, y = _point(bearing, 256)
        c.text(x, y + 11, letter, font_size=32, font_weight='bold', fill=STROKE, text_anchor='middle')
    return [c.picture('compass_rose.svg', blank=True)]
