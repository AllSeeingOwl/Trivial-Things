"""A baseball field from above, seen from behind home plate. The infield is to scale
(90 feet between bases); the outfield is squashed to fit."""
import math

from .svg import Canvas, STROKE

FT = 2.4                  # pixels per foot in the infield
W, H = 900, 640
HOME = (450, 585)
FENCE = 500               # pixels from home plate
LINE = '#ffffff'

SCORER = {1: 'pitchers_mound', 2: 'catcher', 3: 'first_baseman', 4: 'second_baseman',
          5: 'third_baseman', 6: 'shortstop', 7: 'left_fielder', 8: 'centre_fielder',
          9: 'right_fielder'}

FIELDERS = {'catcher': (450, 620), 'first_baseman': (582, 382), 'second_baseman': (522, 318),
            'shortstop': (378, 318), 'third_baseman': (318, 382), 'left_fielder': (250, 200),
            'centre_fielder': (450, 135), 'right_fielder': (650, 200)}


def pictures():
    hx, hy = HOME
    d = 90 * FT / math.sqrt(2)
    first, second, third = (hx + d, hy - d), (hx, hy - 2 * d), (hx - d, hy - d)
    mound = (hx, hy - 60.5 * FT)
    pole = FENCE / math.sqrt(2)
    c = Canvas(W, H)
    c.rect(0, 0, W, H, fill='#3d7a34')
    # Fair territory out to the fence, with a warning track just inside it.
    c.path(f'M{hx},{hy} L{hx - pole},{hy - pole} A{FENCE},{FENCE} 0 0,1 {hx + pole},{hy - pole} Z', fill='#56943f')
    c.path(f'M{hx - pole},{hy - pole} A{FENCE},{FENCE} 0 0,1 {hx + pole},{hy - pole}',
           fill='none', stroke='#b07a4f', stroke_width=18)
    c.path(f'M{hx - pole - 6},{hy - pole - 6} A{FENCE + 9},{FENCE + 9} 0 0,1 {hx + pole + 6},{hy - pole - 6}',
           fill='none', stroke='#1e3d1a', stroke_width=6)
    # Infield dirt, infield grass, and dirt circles at home and on the mound.
    r = 150 * FT
    c.path(f'M{hx},{hy} L{hx - r / math.sqrt(2)},{hy - r / math.sqrt(2)} '
           f'A{r},{r} 0 0,1 {hx + r / math.sqrt(2)},{hy - r / math.sqrt(2)} Z', fill='#c68b59')
    g = d - 26
    c.polygon([(hx, hy - 13), (hx + g, hy - 13 - g), (hx, hy - 13 - 2 * g), (hx - g, hy - 13 - g)], fill='#5d9b4b')
    c.circle(hx, hy, 34, fill='#c68b59')
    c.circle(*mound, 22, fill='#c68b59')
    c.rect(mound[0] - 7, mound[1] - 2, 14, 4, fill=LINE)                     # the pitcher's rubber
    # Foul lines out to the poles, and the poles.
    for sx in (-1, 1):
        c.line(hx, hy, hx + sx * pole, hy - pole, stroke=LINE, stroke_width=3)
        c.line(hx + sx * pole, hy - pole, hx + sx * pole, hy - pole - 26, stroke='#f1c40f', stroke_width=5)
    # Batter's boxes, catcher's box and home plate (drawn a little larger than life).
    for bx in (hx - 30, hx + 30):
        c.rect(bx - 10, hy - 17, 20, 34, fill='none', stroke=LINE, stroke_width=2)
    c.polygon([(hx - 8, hy - 8), (hx + 8, hy - 8), (hx + 8, hy + 2), (hx, hy + 9), (hx - 8, hy + 2)],
              fill=LINE, stroke=STROKE, stroke_width=1)
    for bx, by in (first, second, third):
        c.rect(bx - 7, by - 7, 14, 14, fill=LINE, stroke=STROKE, stroke_width=1, transform=f'rotate(45 {bx} {by})')
    # Dugouts and on-deck circles in foul territory.
    for sx in (-1, 1):
        c.rect(hx + sx * 230 - 50, 588, 100, 26, fill='#7f8c8d', stroke=STROKE, stroke_width=2)
        c.circle(hx + sx * 120, 590, 10, fill='#b07a4f', stroke=LINE, stroke_width=1.5)
    # Fielders: the pitcher on the mound, the rest at their usual places.
    c.circle(*mound, 8, fill='#2980b9', stroke=LINE, stroke_width=2)
    for x, y in FIELDERS.values():
        c.circle(x, y, 8, fill='#2980b9', stroke=LINE, stroke_width=2)

    def around(name, x, y, half=13):
        c.spot(name, x - half, y - half, 2 * half, 2 * half)

    around('home_plate', hx, hy - 1, 12)
    for name, (bx, by) in (('first_base', first), ('second_base', second), ('third_base', third)):
        around(name, bx, by)
    around('pitchers_mound', *mound, 18)
    for name, (x, y) in FIELDERS.items():
        around(name, x, y, 14 if name != 'catcher' else 12)
    for bx in (hx - 30, hx + 30):
        c.spot('batters_box', bx - 12, hy - 18, 24, 36)
    for sx in (-1, 1):
        for t in (0.55, 0.75, 0.9):                                          # beyond the bases
            around('foul_line', hx + sx * pole * t, hy - pole * t, 12)
        around('foul_pole', hx + sx * pole, hy - pole - 14, 13)
        c.spot('dugout', hx + sx * 230 - 52, 584, 104, 34)
        around('on_deck_circle', hx + sx * 120, 590, 13)
    for a in (-35, -12, 12, 35):
        t = math.radians(a)
        around('fence', hx + (FENCE + 4) * math.sin(t), hy - (FENCE + 4) * math.cos(t), 14)
    return [c.picture('baseball_diamond.svg')]
