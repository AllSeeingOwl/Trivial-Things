"""A cricket field from above, set for a right-handed batter facing up the picture.

The batter's right (the off side) is on the right of the picture.
"""
from .svg import Canvas, STROKE

W, H = 700, 760
DOT = 11

# Position name: centre(s) on the canvas.
FIELDERS = {
    'wicketkeeper': [(350, 515)],
    'slips': [(392, 524), (427, 521), (462, 514)],
    'gully': [(505, 495)],
    'leg_slip': [(300, 525)],
    'short_leg': [(300, 462)],
    'silly_mid_off': [(397, 418)],
    'point': [(560, 468)],
    'cover': [(545, 345)],
    'extra_cover': [(470, 285)],
    'mid_off': [(420, 215)],
    'mid_on': [(280, 215)],
    'midwicket': [(160, 345)],
    'square_leg': [(140, 468)],
    'long_off': [(440, 62)],
    'long_on': [(260, 62)],
    'deep_cover': [(640, 270)],
    'deep_midwicket': [(60, 270)],
    'deep_square_leg': [(45, 480)],
    'third_man': [(480, 700)],
    'fine_leg': [(220, 700)],
}


def _person(c, x, y, fill):
    c.circle(x, y, DOT, fill=fill, stroke=STROKE, stroke_width=2.5)


def pictures():
    c = Canvas(W, H)
    c.rect(0, 0, W, H, fill='#dfe9d8')
    c.ellipse(350, 380, 330, 360, fill='#7cb26a', stroke='#ffffff', stroke_width=5)     # boundary rope
    c.ellipse(350, 370, 205, 215, fill='none', stroke='#ffffff', stroke_width=2, stroke_dasharray='8 8')
    # The pitch, creases and stumps.
    c.rect(336, 250, 28, 235, fill='#e3cf9b', stroke='#b59b5a', stroke_width=1.5)
    c.spot('pitch', 336, 250, 28, 235)
    for y in (262, 473):
        c.line(330, y, 370, y, stroke='#ffffff', stroke_width=2)
        c.rect(346, y - 2, 8, 4, fill='#6e4b2a')
    _person(c, 350, 465, '#f4d03f')                    # striker
    c.line(354, 470, 366, 478, stroke='#8b5a2b', stroke_width=5, stroke_linecap='round')   # bat, off side
    c.spot('batter', 335, 445, 30, 40)
    _person(c, 372, 262, '#f4d03f')                    # non-striker
    _person(c, 350, 232, '#ffffff')                    # bowler
    c.spot('bowler', 335, 217, 30, 30)
    for x, y in ((350, 200), (200, 468)):              # umpires
        _person(c, x, y, '#34495e')
        c.spot('umpire', x - 15, y - 15, 30, 30)
    for name, places in FIELDERS.items():
        for x, y in places:
            _person(c, x, y, '#ffffff')
            c.spot(name, x - 15, y - 15, 30, 30)
    c.text(12, H - 12, 'Right-handed batter', font_size=15, fill=STROKE)
    return [c.picture('cricket_field.svg', containers=('pitch',))]
