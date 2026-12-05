"""A simple front-view body diagram with the main organs drawn inside.

Seen from the front, so the person's right is on the viewer's left.
Not anatomically exact: everything is placed roughly where it belongs.
"""
from .svg import Canvas, STROKE

W, H = 440, 860
SKIN = '#f6dcc8'
BONE = '#fbf8ef'


def _outline(c):
    for x in (82, 322):                                        # arms
        c.rect(x, 158, 36, 282, rx=18, fill=SKIN, stroke=STROKE, stroke_width=2.5)
        c.ellipse(x + 18, 478, 20, 30, fill=SKIN, stroke=STROKE, stroke_width=2.5)
    for x in (146, 226):                                       # legs
        c.rect(x, 490, 68, 330, rx=26, fill=SKIN, stroke=STROKE, stroke_width=2.5)
    c.ellipse(178, 834, 38, 15, fill=SKIN, stroke=STROKE, stroke_width=2.5)
    c.ellipse(262, 834, 38, 15, fill=SKIN, stroke=STROKE, stroke_width=2.5)
    c.path('M108,180 Q108,146 144,146 L296,146 Q332,146 332,180 L312,330 Q302,420 306,470 L302,524 '
           'L138,524 L134,470 Q138,420 128,330 Z', fill=SKIN, stroke=STROKE, stroke_width=2.5)
    c.rect(198, 112, 44, 40, fill=SKIN)
    c.line(198, 112, 198, 146, stroke=STROKE, stroke_width=2.5)
    c.line(242, 112, 242, 146, stroke=STROKE, stroke_width=2.5)
    c.circle(220, 72, 50, fill=SKIN, stroke=STROKE, stroke_width=2.5)


def _organs(c):
    # Head: brain inside the skull, jaw below.
    c.spot('skull', 170, 22, 100, 100)
    c.ellipse(220, 62, 38, 27, fill='#f4b6c2', stroke=STROKE, stroke_width=2)
    c.path('M190,58 q10,-14 20,0 q10,14 20,0 q10,-14 20,0 M196,74 q12,-10 24,0 q12,10 24,0',
           fill='none', stroke='#c27a8a', stroke_width=2)
    c.spot('brain', 182, 35, 76, 54)
    c.path('M194,100 Q220,130 246,100', fill='none', stroke=STROKE, stroke_width=3)
    c.spot('jaw', 190, 98, 60, 24)
    # Neck: thyroid.
    c.path('M209,134 q-6,8 2,14 q9,-2 9,-8 q0,6 9,8 q8,-6 2,-14 q-11,4 -22,0 Z', fill='#c0392b',
           stroke=STROKE, stroke_width=1.5)
    c.spot('thyroid', 204, 130, 32, 22)
    # Collarbones and breastbone.
    for x1, x2 in ((134, 204), (236, 306)):
        c.line(x1, 162, x2, 158, stroke=BONE, stroke_width=8, stroke_linecap='round')
        c.line(x1, 162, x2, 158, stroke=STROKE, stroke_width=1, stroke_linecap='round')
    c.spot('collarbone', 130, 150, 78, 22)
    c.spot('collarbone', 232, 150, 78, 22)
    # Lungs, with a notch on the person's left for the heart.
    c.path('M204,178 L204,318 Q170,326 142,316 Q136,250 160,186 Q182,170 204,178 Z', fill='#f1948a',
           stroke=STROKE, stroke_width=2)
    c.path('M236,178 Q258,170 280,186 Q304,250 300,316 Q284,322 270,318 L270,246 Q250,240 236,244 Z',
           fill='#f1948a', stroke=STROKE, stroke_width=2)
    c.spot('lungs', 140, 175, 66, 145)
    c.spot('lungs', 236, 175, 66, 69)
    c.spot('lungs', 270, 246, 32, 74)
    c.rect(212, 176, 16, 66, rx=5, fill=BONE, stroke=STROKE, stroke_width=1.5)
    c.spot('breastbone', 210, 175, 22, 69)
    c.path('M238,256 q-14,-14 -24,4 q-6,20 30,52 q28,-26 24,-48 q-8,-18 -30,-8 Z', fill='#c0392b',
           stroke=STROKE, stroke_width=2)
    c.spot('heart', 210, 248, 58, 68)
    # Upper abdomen.
    c.path('M140,330 Q180,318 226,330 Q228,350 210,362 Q170,376 142,368 Z', fill='#873e23',
           stroke=STROKE, stroke_width=2)
    c.spot('liver', 138, 322, 90, 52)
    c.ellipse(187, 385, 10, 9, fill='#27ae60', stroke=STROKE, stroke_width=1.5)
    c.spot('gallbladder', 175, 374, 24, 23)
    c.path('M244,326 Q284,318 284,346 Q284,372 254,370 Q238,368 236,352 Q246,348 244,326 Z', fill='#f5b7b1',
           stroke=STROKE, stroke_width=2)
    c.spot('stomach', 232, 320, 56, 52)
    c.ellipse(302, 340, 8, 22, fill='#7d3c98', stroke=STROKE, stroke_width=1.5)
    c.spot('spleen', 292, 316, 20, 48)
    c.path('M204,398 Q232,386 260,394 Q262,404 248,404 Q226,404 206,408 Z', fill='#f7dc6f',
           stroke=STROKE, stroke_width=1.5)
    c.spot('pancreas', 200, 388, 64, 22)
    for kx, ky in ((157, 395), (279, 389)):
        c.path(f'M{kx},{ky - 15} q12,0 12,15 q0,15 -12,15 q-10,0 -10,-8 q4,-7 0,-14 q0,-8 10,-8 Z',
               fill='#922b21', stroke=STROKE, stroke_width=1.5)
    c.spot('kidneys', 145, 378, 26, 34)
    c.spot('kidneys', 266, 372, 26, 34)
    # Lower abdomen: large intestine framing the small intestine, appendix, bladder.
    c.path('M160,500 V424 H280 V500', fill='none', stroke='#ca9a5b', stroke_width=18, stroke_linejoin='round')
    c.path('M160,500 V424 H280 V500', fill='none', stroke=STROKE, stroke_width=1, stroke_linejoin='round')
    c.spot('large_intestine', 150, 414, 140, 22)
    c.spot('large_intestine', 148, 438, 24, 66)
    c.spot('large_intestine', 268, 438, 24, 66)
    c.rect(180, 442, 80, 56, rx=14, fill='#f5cba7', stroke=STROKE, stroke_width=1.5)
    c.path('M188,456 q12,-10 24,0 q12,10 24,0 q8,-6 16,0 M188,472 q12,10 24,0 q12,-10 24,0 q8,6 16,0 '
           'M188,488 q12,-10 24,0 q12,10 24,0', fill='none', stroke='#c47a52', stroke_width=2)
    c.spot('small_intestine', 176, 438, 88, 64)
    c.path('M160,506 q-4,10 2,20', fill='none', stroke='#ca9a5b', stroke_width=6, stroke_linecap='round')
    c.spot('appendix', 150, 505, 22, 24)
    c.ellipse(220, 516, 16, 11, fill='#f9e79f', stroke=STROKE, stroke_width=1.5)
    c.spot('bladder', 200, 504, 40, 24)


def _bones(c):
    for arm_x in (82, 322):
        c.spot('upper_arm', arm_x, 175, 36, 112)
        c.spot('elbow', arm_x, 290, 36, 30)
        c.spot('wrist', arm_x + 1, 428, 34, 24)
    for leg_x in (146, 226):
        c.spot('thigh', leg_x + 2, 530, 64, 106)
        c.spot('knee', leg_x + 6, 640, 56, 36)
        c.spot('shin', leg_x + 10, 680, 48, 104)
        c.spot('ankle', leg_x + 12, 790, 44, 26)
    for x in (172, 252):                                       # kneecaps
        c.ellipse(x + 8, 658, 14, 12, fill='none', stroke='#c8a58c', stroke_width=2)


def pictures():
    c = Canvas(W, H)
    _outline(c)
    _organs(c)
    _bones(c)
    return [c.picture('human_body.svg', containers=('skull',))]
