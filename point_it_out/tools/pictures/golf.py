"""An invented par-4 golf hole from above, bending to the left (a dogleg)."""
from .svg import Canvas, STROKE

W, H = 520, 820
ROUGH = '#5f8f3e'
FAIRWAY = '#8cc56a'
GREEN = '#a8dc7f'
SAND = '#f0dca0'
WATER = '#5dade2'


def _tree(c, x, y, r=22):
    c.circle(x, y, r, fill='#2e5e2a', stroke='#1d3d1a', stroke_width=2)
    c.circle(x - r * 0.3, y - r * 0.3, r * 0.45, fill='#3f7a36')


def pictures():
    c = Canvas(W, H)
    c.rect(0, 0, W, H, fill=ROUGH)
    for x, y in ((40, 300), (30, 620), (250, 790), (470, 200), (90, 60)):     # rough texture
        c.circle(x, y, 3, fill='#517d33')
    # Fairway: up from the tee, then left towards the green.
    c.path('M262,725 C262,560 268,430 270,380 C272,330 250,300 200,290 C160,282 140,250 140,215 '
           'L240,205 C250,240 275,250 320,262 C380,280 395,330 396,400 C397,470 398,600 398,725 Z',
           fill=FAIRWAY, stroke='#7ab35a', stroke_width=2)
    c.spot('fairway', 272, 400, 116, 315)
    c.spot('fairway', 160, 225, 150, 50)
    # Tee box with two tee markers.
    c.rect(296, 740, 68, 44, rx=6, fill=FAIRWAY, stroke='#7ab35a', stroke_width=2)
    for tx in (312, 348):
        c.circle(tx, 752, 5, fill='#ffffff', stroke=STROKE, stroke_width=1.5)
    c.spot('tee', 294, 738, 72, 48)
    # Green, its bunker, the flag and the pond.
    c.ellipse(178, 140, 66, 48, fill='#93cf68')
    c.ellipse(178, 140, 58, 42, fill=GREEN, stroke='#7ab35a', stroke_width=2)
    c.spot('green', 112, 92, 132, 96)
    c.circle(182, 148, 4, fill='#1b2631')
    c.line(182, 148, 182, 104, stroke='#ecf0f1', stroke_width=3)
    c.polygon([(182, 104), (206, 111), (182, 118)], fill='#e74c3c')
    c.spot('flag', 168, 100, 42, 54)
    c.path('M70,120 Q60,150 78,178 Q98,186 104,160 Q106,126 70,120 Z', fill=SAND, stroke='#c9b27a', stroke_width=2)
    c.spot('greenside_bunker', 58, 116, 50, 72)
    c.ellipse(330, 150, 56, 40, fill=WATER, stroke='#2e86c1', stroke_width=2)
    for wx, wy in ((310, 140), (340, 160)):
        c.path(f'M{wx - 10},{wy} q5,-4 10,0 q5,4 10,0', fill='none', stroke='#d6eaf8', stroke_width=2)
    for sx, sy in ((272, 138), (388, 150), (330, 192)):                       # red stakes
        c.rect(sx - 2, sy - 7, 4, 14, fill='#e74c3c')
    c.spot('water', 268, 104, 124, 92)
    # Fairway bunker on the outside of the bend.
    c.path('M410,345 Q402,372 420,392 Q448,400 456,372 Q458,344 432,338 Q416,336 410,345 Z', fill=SAND,
           stroke='#c9b27a', stroke_width=2)
    c.spot('fairway_bunker', 400, 332, 62, 66)
    # Trees guarding the inside corner of the dogleg, and down the right.
    for tx, ty in ((96, 400), (130, 450), (84, 498), (122, 545)):
        _tree(c, tx, ty)
        c.spot('trees', tx - 22, ty - 22, 44, 44)
    for tx, ty in ((452, 610), (448, 670)):
        _tree(c, tx, ty)
        c.spot('trees', tx - 22, ty - 22, 44, 44)
    # Rough either side of the fairway.
    c.spot('rough', 160, 590, 96, 130)
    c.spot('rough', 404, 420, 66, 160)
    # White out-of-bounds posts down the right-hand edge.
    for py in range(260, 790, 48):
        c.rect(500, py, 5, 18, fill='#ffffff', stroke=STROKE, stroke_width=1)
    c.spot('out_of_bounds', 488, 252, 28, 546)
    return [c.picture('golf_hole.svg', containers=('green',))]
