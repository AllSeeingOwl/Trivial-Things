"""A rugby union pitch from above, drawn to scale: 100 m between the try lines,
10 m in-goal areas and 70 m wide."""
from .svg import Canvas, STROKE

FIELD, IN_GOAL, WIDTH = 100, 10, 70
SCALE = 6                 # pixels per metre
MARGIN = 30
LINE = '#ffffff'


def pictures():
    w = MARGIN * 2 + (FIELD + 2 * IN_GOAL) * SCALE
    h = MARGIN * 2 + WIDTH * SCALE
    top, bottom = MARGIN, MARGIN + WIDTH * SCALE
    cy = h / 2
    c = Canvas(w, h)
    c.rect(0, 0, w, h, fill='#4e8a3e')

    def x(metres):        # metres from the left try line
        return MARGIN + (IN_GOAL + metres) * SCALE

    def y(metres):        # metres from the top touchline
        return top + metres * SCALE

    for i in range(10):                                   # mown stripes
        c.rect(x(i * 10), top, 10 * SCALE, WIDTH * SCALE, fill='#5d9b4b' if i % 2 else '#56943f')
    for ig in (x(-IN_GOAL), x(FIELD)):                    # in-goal areas, a darker green
        c.rect(ig, top, IN_GOAL * SCALE, WIDTH * SCALE, fill='#3f7a33')

    solid = {'stroke': LINE, 'stroke_width': 3}
    dashed = {'stroke': LINE, 'stroke_width': 2, 'stroke_dasharray': '10,8'}
    c.rect(x(-IN_GOAL), top, (FIELD + 2 * IN_GOAL) * SCALE, WIDTH * SCALE, fill='none', **solid)
    for m in (0, 22, 50, 78, 100):
        c.line(x(m), top, x(m), bottom, **solid)
    for m in (5, 40, 60, 95):
        c.line(x(m), top, x(m), bottom, **dashed)
    for d in (5, 15, WIDTH - 15, WIDTH - 5):              # dashed lines 5 m and 15 m in from touch
        c.line(x(0), y(d), x(FIELD), y(d), **dashed)
    c.line(x(50), cy - 8, x(50), cy + 8, stroke=LINE, stroke_width=8)   # centre mark

    def spot(name, x1, y1, x2, y2):
        c.spot(name, x1, y1, x2 - x1, y2 - y1)

    near_top, near_bottom = top + 14, bottom - 14
    for m in (0, 100):
        # H-shaped posts on the try line: two padded uprights 5.6 m apart and the crossbar.
        half = 2.8 * SCALE
        c.line(x(m), cy - half, x(m), cy + half, stroke='#ecf0f1', stroke_width=5)
        for post_y in (cy - half, cy + half):
            c.circle(x(m), post_y, 6, fill='#c0392b', stroke=STROKE, stroke_width=1.5)
        spot('goal_posts', x(m) - 12, cy - half - 10, x(m) + 12, cy + half + 10)
        spot('try_line', x(m) - 12, near_top, x(m) + 12, cy - half - 14)
        spot('try_line', x(m) - 12, cy + half + 14, x(m) + 12, near_bottom)
    for m in (22, 78):
        spot('twenty_two', x(m) - 12, near_top, x(m) + 12, near_bottom)
    for m in (40, 60):
        spot('ten_metre_line', x(m) - 12, near_top, x(m) + 12, near_bottom)
    for m in (5, 95):
        spot('five_metre_line', x(m) - 10, near_top, x(m) + 10, near_bottom)
    spot('halfway_line', x(50) - 12, near_top, x(50) + 12, near_bottom)
    for dead, inner, outer in ((x(-IN_GOAL), x(-IN_GOAL) + 12, x(0) - 14), (x(FIELD + IN_GOAL), x(FIELD) + 14, x(FIELD + IN_GOAL) - 12)):
        spot('dead_ball_line', dead - 11, near_top, dead + 11, near_bottom)
        spot('in_goal', min(inner, outer), near_top, max(inner, outer), near_bottom)
    for d in (0, WIDTH):
        spot('touchline', x(5) + 12, y(d) - 10, x(95) - 12, y(d) + 10)
    for d in (15, WIDTH - 15):
        for a, b in ((22, 40), (60, 78)):
            spot('fifteen_metre_line', x(a) + 14, y(d) - 10, x(b) - 14, y(d) + 10)
    return [c.picture('rugby_pitch.svg')]
