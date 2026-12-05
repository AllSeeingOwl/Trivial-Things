"""A basketball court from above, drawn to scale with FIBA markings (28 m by 15 m)."""
import math

from .svg import Canvas, STROKE

LENGTH, WIDTH = 28, 15
SCALE = 28                # pixels per metre
MARGIN = 30
BASKET = 1.575            # centre of the ring, from the baseline
LINE = '#ffffff'


def pictures():
    w = MARGIN * 2 + LENGTH * SCALE
    h = MARGIN * 2 + WIDTH * SCALE
    top, bottom = MARGIN, MARGIN + WIDTH * SCALE
    cx, cy = w / 2, h / 2
    c = Canvas(w, h)
    c.rect(0, 0, w, h, fill='#2c3e50')
    c.rect(MARGIN, top, LENGTH * SCALE, WIDTH * SCALE, fill='#d9a066')
    for i in range(1, 15):                                   # floorboards
        c.line(MARGIN, top + i * 28, MARGIN + LENGTH * SCALE, top + i * 28, stroke='#cf9459', stroke_width=1)

    def m(v):
        return v * SCALE

    line = {'fill': 'none', 'stroke': LINE, 'stroke_width': 3}
    c.rect(MARGIN, top, LENGTH * SCALE, WIDTH * SCALE, **line)
    c.line(cx, top, cx, bottom, stroke=LINE, stroke_width=3)
    c.circle(cx, cy, m(1.8), fill='#c0392b', stroke=LINE, stroke_width=3)

    def spot(name, x1, y1, x2, y2):
        c.spot(name, min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1))

    def around(name, x, y, half=12):
        spot(name, x - half, y - half, x + half, y + half)

    spot('centre_circle', cx - m(1.8), cy - m(1.8), cx + m(1.8), cy + m(1.8))
    spot('halfway_line', cx - 11, top + 14, cx + 11, cy - m(1.8) - 6)
    spot('halfway_line', cx - 11, cy + m(1.8) + 6, cx + 11, bottom - 14)
    for y in (top, bottom):
        spot('sideline', MARGIN + 100, y - 10, MARGIN + LENGTH * SCALE - 100, y + 10)

    for base, sign in ((MARGIN, 1), (MARGIN + LENGTH * SCALE, -1)):
        def x(metres):
            return base + sign * m(metres)

        bx = x(BASKET)
        # The key (restricted area), free-throw line and circle.
        key_half = m(4.9) / 2
        c.rect(min(base, x(5.8)), cy - key_half, m(5.8), 2 * key_half, fill='#b5523b', stroke=LINE, stroke_width=3)
        spot('key', base, cy - key_half, x(5.8), cy + key_half)
        r = m(1.8)
        c.path(f'M{x(5.8)},{cy - r} A{r},{r} 0 0,{1 if sign == 1 else 0} {x(5.8)},{cy + r}', **line)
        c.path(f'M{x(5.8)},{cy - r} A{r},{r} 0 0,{0 if sign == 1 else 1} {x(5.8)},{cy + r}',
               **dict(line, stroke_dasharray='8,8'))
        spot('free_throw_line', x(5.8) - 11, cy - key_half + 14, x(5.8) + 11, cy + key_half - 14)
        spot('free_throw_circle', x(5.8) + sign * 14, cy - r + 6, x(5.8) + sign * (r + 2), cy + r - 6)
        for ey in (cy - key_half, cy + key_half):
            around('elbow', x(5.8), ey)
        # Three-point line: corners 0.9 m in from the sidelines, then an arc 6.75 m from the basket.
        R, corner = m(6.75), m(6.6)
        meet = bx + sign * math.sqrt(R * R - corner * corner)
        c.path(f'M{base},{cy - corner} L{meet},{cy - corner} '
               f'A{R},{R} 0 0,{1 if sign == 1 else 0} {meet},{cy + corner} L{base},{cy + corner}', **line)
        around('three_point_line', bx + sign * R, cy, 11)
        for a in (45, -45):
            around('three_point_line', bx + sign * R * math.cos(math.radians(a)), cy - R * math.sin(math.radians(a)), 11)
        for ly in (cy - corner, cy + corner):
            spot('three_point_line', base + sign * 4, ly - 10, meet, ly + 10)
        # No-charge semicircle, backboard and ring.
        nc = m(1.25)
        c.path(f'M{bx},{cy - nc} A{nc},{nc} 0 0,{1 if sign == 1 else 0} {bx},{cy + nc}', **line)
        spot('no_charge_semicircle', bx + sign * (nc - 12), cy - 26, bx + sign * (nc + 10), cy + 26)
        c.line(x(1.2), cy - m(0.9), x(1.2), cy + m(0.9), stroke=STROKE, stroke_width=5)
        c.line(x(1.2), cy, bx - sign * m(0.225), cy, stroke='#e67e22', stroke_width=3)
        c.circle(bx, cy, m(0.225), fill='none', stroke='#e67e22', stroke_width=3)
        spot('basket', x(BASKET) - 18, cy - 18, x(BASKET) + 18, cy + 18)
        # Baseline, away from the key and the corner three-point lines.
        for y1, y2 in ((cy - corner + 14, cy - key_half - 14), (cy + key_half + 14, cy + corner - 14)):
            spot('baseline', base - 11, y1, base + 11, y2)
    return [c.picture('basketball_court.svg', containers=('key',))]
