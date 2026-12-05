"""A full-size snooker table from above, baulk end on the left, balls set for the start of a frame.

Balls are drawn bigger than scale so they can be pointed at.
"""
from .svg import Canvas, STROKE

W, H = 900, 500
MM = 0.22                         # pixels per millimetre
LENGTH, WIDTH = 3569, 1778
LEFT = (W - LENGTH * MM) / 2
TOP = (H - WIDTH * MM) / 2
RIGHT, BOTTOM = LEFT + LENGTH * MM, TOP + WIDTH * MM
MID_Y = (TOP + BOTTOM) / 2
BAULK_X = LEFT + 737 * MM
D_RADIUS = 292 * MM
R = 9                             # ball radius as drawn

PINK_X = (W / 2 + RIGHT) / 2
BLACK_X = RIGHT - 324 * MM


def red_positions():
    apex = PINK_X + 2 * R + 6
    step = R * 2 * 0.866
    return [(apex + row * step, MID_Y + (k - row / 2) * 2 * R) for row in range(5) for k in range(row + 1)]


def _ball(c, x, y, fill):
    c.circle(x, y, R, fill=fill, stroke='#1b2631', stroke_width=1.5)
    c.circle(x - 3, y - 3, 2.5, fill='#ffffff', opacity=0.6)


def pictures():
    c = Canvas(W, H)
    c.rect(0, 0, W, H, fill='#ffffff')
    c.rect(LEFT - 32, TOP - 32, RIGHT - LEFT + 64, BOTTOM - TOP + 64, rx=18, fill='#6e3b1f', stroke=STROKE,
           stroke_width=2)
    c.rect(LEFT - 10, TOP - 10, RIGHT - LEFT + 20, BOTTOM - TOP + 20, fill='#1e6b3a')     # cushions
    c.rect(LEFT, TOP, RIGHT - LEFT, BOTTOM - TOP, fill='#2e8b4e')
    c.spot('baulk_cushion', LEFT - 26, TOP + 30, 24, BOTTOM - TOP - 60)
    c.spot('top_cushion', RIGHT + 2, TOP + 30, 24, BOTTOM - TOP - 60)
    for x, y, name in ((LEFT, TOP, 'corner_pocket'), (RIGHT, TOP, 'corner_pocket'), (LEFT, BOTTOM, 'corner_pocket'),
                       (RIGHT, BOTTOM, 'corner_pocket'), (W / 2, TOP - 4, 'middle_pocket'),
                       (W / 2, BOTTOM + 4, 'middle_pocket')):
        c.circle(x, y, 13, fill='#111111')
        c.spot(name, x - 13, y - 13, 26, 26)
    # Baulk line and the D.
    c.line(BAULK_X, TOP, BAULK_X, BOTTOM, stroke='#e8f5e9', stroke_width=1.5)
    c.path(f'M{BAULK_X},{MID_Y - D_RADIUS} A{D_RADIUS},{D_RADIUS} 0 0,0 {BAULK_X},{MID_Y + D_RADIUS}',
           fill='none', stroke='#e8f5e9', stroke_width=1.5)
    c.spot('the_d', BAULK_X - D_RADIUS, MID_Y - D_RADIUS, D_RADIUS, 2 * D_RADIUS)
    c.spot('baulk_line', BAULK_X - 12, TOP + 16, 24, MID_Y - D_RADIUS - 14 - TOP - 16)
    c.spot('baulk_line', BAULK_X - 12, MID_Y + D_RADIUS + 14, 24, BOTTOM - 16 - MID_Y - D_RADIUS - 14)
    for x in (W / 2, PINK_X, BLACK_X):                                                   # spots under the balls
        c.circle(x, MID_Y, 2, fill='#e8f5e9')
    colours = [('green', BAULK_X, MID_Y - D_RADIUS, '#1e8449'), ('brown', BAULK_X, MID_Y, '#7b4a12'),
               ('yellow', BAULK_X, MID_Y + D_RADIUS, '#f4d03f'), ('blue', W / 2, MID_Y, '#2471a3'),
               ('pink', PINK_X, MID_Y, '#f5a3c7'), ('black', BLACK_X, MID_Y, '#17202a'),
               ('cue_ball', BAULK_X - 34, MID_Y - 22, '#fdfefe')]
    for name, x, y, fill in colours:
        _ball(c, x, y, fill)
        c.spot(name, x - 12, y - 12, 24, 24)
    reds = red_positions()
    for x, y in reds:
        _ball(c, x, y, '#c0392b')
    xs, ys = [x for x, _ in reds], [y for _, y in reds]
    c.spot('reds', min(xs) - R - 2, min(ys) - R - 2, max(xs) - min(xs) + 2 * R + 4, max(ys) - min(ys) + 2 * R + 4)
    return [c.picture('snooker_table.svg', containers=('the_d',))]
