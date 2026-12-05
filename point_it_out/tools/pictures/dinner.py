"""A formal British place setting, seen from above, with the glasses drawn side-on."""
from .svg import Canvas, STROKE

W, H = 800, 520
METAL = '#d5dbdb'
CHINA = '#ffffff'
GLASS = '#eaf4fb'


def _fork(c, x, top, length, head_w):
    """A fork pointing up, centred on x."""
    head_h = length * 0.3
    c.rect(x - 4, top + head_h, 8, length - head_h, rx=4, fill=METAL, stroke=STROKE, stroke_width=1.5)
    c.path(f'M{x - head_w / 2},{top} v{head_h * 0.75} q0,{head_h * 0.25} {head_w / 2},{head_h * 0.25} '
           f'q{head_w / 2},0 {head_w / 2},{-head_h * 0.25} v{-head_h * 0.75}',
           fill=METAL, stroke=STROKE, stroke_width=1.5)
    for i in range(1, 4):
        tx = x - head_w / 2 + i * head_w / 4
        c.line(tx, top, tx, top + head_h * 0.55, stroke=STROKE, stroke_width=1.5)


def _knife(c, x, top, length, blade_w, fish=False):
    """A knife pointing up with its cutting edge towards the plate (on the left)."""
    blade_h = length * (0.45 if fish else 0.5)
    c.rect(x - 4, top + blade_h, 9, length - blade_h, rx=4, fill=METAL, stroke=STROKE, stroke_width=1.5)
    if fish:
        # A broad, flat blade with a pointed tip and a notch on the back.
        c.path(f'M{x + 5},{top + blade_h} V{top + 22} l-6,-8 l6,-14 '
               f'Q{x - blade_w + 4},{top + 6} {x - blade_w + 4},{top + 30} V{top + blade_h} Z',
               fill=METAL, stroke=STROKE, stroke_width=1.5)
    else:
        c.path(f'M{x + 5},{top + blade_h} V{top} Q{x - blade_w + 5},{top + 10} {x - blade_w + 5},{top + 40} '
               f'V{top + blade_h} Z', fill=METAL, stroke=STROKE, stroke_width=1.5)


def _spoon(c, x, top, length, bowl_w):
    bowl_h = bowl_w * 1.4
    c.ellipse(x, top + bowl_h / 2, bowl_w / 2, bowl_h / 2, fill=METAL, stroke=STROKE, stroke_width=1.5)
    c.rect(x - 4, top + bowl_h - 2, 8, length - bowl_h + 2, rx=4, fill=METAL, stroke=STROKE, stroke_width=1.5)


def _glass(c, x, base_y, bowl_w, bowl_h, stem_h, flute=False):
    """A stemmed glass seen from the side, standing on base_y."""
    c.ellipse(x, base_y - 3, bowl_w * 0.42, 4, fill=GLASS, stroke=STROKE, stroke_width=1.5)
    c.rect(x - 2, base_y - stem_h, 4, stem_h - 3, fill=GLASS, stroke=STROKE, stroke_width=1.5)
    top = base_y - stem_h - bowl_h
    if flute:
        c.path(f'M{x - bowl_w / 2},{top} L{x - bowl_w / 2 + 3},{top + bowl_h - 10} Q{x},{top + bowl_h + 4} '
               f'{x + bowl_w / 2 - 3},{top + bowl_h - 10} L{x + bowl_w / 2},{top} Z',
               fill=GLASS, stroke=STROKE, stroke_width=2)
    else:
        c.path(f'M{x - bowl_w * 0.36},{top} C{x - bowl_w * 0.62},{top + bowl_h * 0.55} {x - bowl_w * 0.4},'
               f'{top + bowl_h} {x},{top + bowl_h} C{x + bowl_w * 0.4},{top + bowl_h} {x + bowl_w * 0.62},'
               f'{top + bowl_h * 0.55} {x + bowl_w * 0.36},{top} Z', fill=GLASS, stroke=STROKE, stroke_width=2)
    return top


def pictures():
    c = Canvas(W, H)
    c.rect(0, 0, W, H, fill='#f6efe3')                                    # tablecloth
    c.line(0, H - 18, W, H - 18, stroke='#d8cbb5', stroke_width=3)         # table edge

    # Dinner plate with a folded napkin on it.
    c.circle(400, 345, 100, fill=CHINA, stroke=STROKE, stroke_width=3)
    c.circle(400, 345, 72, fill='none', stroke='#b3c0cc', stroke_width=2)
    c.spot('dinner_plate', 300, 245, 200, 200)
    c.polygon([(352, 320), (448, 320), (448, 378), (352, 378)], fill='#9fb8d6', stroke=STROKE, stroke_width=2)
    c.line(352, 349, 448, 349, stroke=STROKE, stroke_width=1, stroke_dasharray='4 3')
    c.spot('napkin', 352, 320, 96, 58)

    bottom = 450
    _fork(c, 232, 280, bottom - 280, 26)                                  # fish fork (outside)
    c.spot('fish_fork', 217, 280, 30, bottom - 280)
    _fork(c, 270, 255, bottom - 255, 28)                                  # dinner fork
    c.spot('dinner_fork', 254, 255, 32, bottom - 255)
    _knife(c, 530, 255, bottom - 255, 18)                                 # dinner knife
    c.spot('dinner_knife', 516, 255, 26, bottom - 255)
    _knife(c, 570, 275, bottom - 275, 24, fish=True)                      # fish knife
    c.spot('fish_knife', 551, 275, 28, bottom - 275)
    _spoon(c, 614, 280, bottom - 280, 30)                                 # soup spoon (outside)
    c.spot('soup_spoon', 598, 280, 32, bottom - 280)

    # Pudding spoon (handle to the right) above pudding fork (handle to the left).
    c.ellipse(334, 201, 17, 10, fill=METAL, stroke=STROKE, stroke_width=1.5)
    c.rect(348, 197, 132, 8, rx=4, fill=METAL, stroke=STROKE, stroke_width=1.5)
    c.spot('dessert_spoon', 314, 188, 170, 26)
    c.rect(320, 223, 120, 8, rx=4, fill=METAL, stroke=STROKE, stroke_width=1.5)
    c.path('M480,216 h-30 q-10,0 -10,11 q0,11 10,11 h30', fill=METAL, stroke=STROKE, stroke_width=1.5)
    for ty in (221.5, 227, 232.5):
        c.line(462, ty, 480, ty, stroke=STROKE, stroke_width=1.5)
    c.spot('dessert_fork', 316, 216, 168, 24)

    # Side plate for bread, with the butter knife across it.
    c.circle(150, 165, 58, fill=CHINA, stroke=STROKE, stroke_width=3)
    c.circle(150, 165, 40, fill='none', stroke='#b3c0cc', stroke_width=2)
    c.spot('side_plate', 92, 107, 116, 116)
    c.rect(176, 115, 8, 60, rx=4, fill=METAL, stroke=STROKE, stroke_width=1.5)
    c.path('M175,175 V212 Q180,222 186,212 V175 Z', fill=METAL, stroke=STROKE, stroke_width=1.5)
    c.spot('butter_knife', 169, 113, 22, 104)

    # Glasses, side-on, above the knives: water, red wine, white wine, champagne.
    base = 225
    top = _glass(c, 548, base, 64, 70, 34)
    c.spot('water_glass', 516, top - 2, 64, base - top + 2)
    top = _glass(c, 622, base, 62, 66, 50)
    c.spot('red_wine_glass', 591, top - 2, 62, base - top + 2)
    top = _glass(c, 690, base, 42, 56, 62)
    c.spot('white_wine_glass', 668, top - 2, 44, base - top + 2)
    top = _glass(c, 748, base, 28, 92, 46, flute=True)
    c.spot('champagne_glass', 732, top - 2, 32, base - top + 2)
    return [c.picture('dinner_setting.svg', containers=('dinner_plate', 'side_plate'))]
