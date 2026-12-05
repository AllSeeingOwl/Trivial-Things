"""Two music pictures: a grand staff, and four bars of music in 4/4.

The clefs are drawn as paths rather than font characters, because many TVs
have no music font.
"""
from .svg import Canvas, STROKE

GAP = 24          # distance between stave lines
INK = STROKE

# Each bar: (kind, beats, position, x). Position counts stave steps up from the
# bottom line of the treble stave (0 = E line, 1 = F space, 2 = G line ...).
BARS = [
    [('semibreve', 4, 2, 255)],
    [('minim', 2, 4, 372), ('crotchet', 1, 3, 432), ('crotchet_rest', 1, 4, 482)],
    [('dotted_minim', 3, 5, 556), ('quaver', 0.5, 2, 630), ('quaver', 0.5, 3, 664)],
    [('semiquaver', 0.25, 2, 726), ('semiquaver', 0.25, 3, 748), ('semiquaver', 0.25, 4, 770),
     ('semiquaver', 0.25, 5, 792), ('minim_rest', 2, 4, 830), ('crotchet', 1, 2, 866)],
]


def _treble_clef(c, x, top):
    """A treble clef whose curl circles the G line; top is the stave's top line."""
    g = top + 3 * GAP
    c.path(f'M{x - 4},{g + 52} C{x - 14},{g + 64} {x + 12},{g + 70} {x + 12},{g + 48} '
           f'L{x + 2},{top - 22} C{x},{top - 38} {x + 22},{top - 40} {x + 18},{top - 16} '
           f'C{x + 14},{top + 8} {x - 20},{top + 28} {x - 20},{g - 4} '
           f'C{x - 20},{g + 22} {x + 22},{g + 24} {x + 22},{g - 2} '
           f'C{x + 22},{g - 22} {x - 4},{g - 22} {x - 4},{g - 4} C{x - 4},{g + 6} {x + 6},{g + 8} {x + 10},{g + 4}',
           fill='none', stroke=INK, stroke_width=5, stroke_linecap='round', stroke_linejoin='round')
    c.circle(x - 5, g + 52, 6, fill=INK)


def _bass_clef(c, x, top):
    """A bass clef whose dots sit either side of the F line (second from the top)."""
    f = top + GAP
    c.circle(x, f, 7, fill=INK)
    c.path(f'M{x - 4},{f} C{x - 6},{f - 22} {x + 36},{f - 26} {x + 38},{f + 4} '
           f'C{x + 40},{f + 34} {x + 10},{f + 62} {x - 12},{f + 74}',
           fill='none', stroke=INK, stroke_width=5, stroke_linecap='round')
    c.circle(x + 52, f - 11, 4.5, fill=INK)
    c.circle(x + 52, f + 11, 4.5, fill=INK)


def _stave(c, x1, x2, top):
    for i in range(5):
        c.line(x1, top + i * GAP, x2, top + i * GAP, stroke=INK, stroke_width=2)


def _head(c, x, y, filled):
    c.ellipse(x, y, 13, 9.5, transform=f'rotate(-20 {x} {y})', fill=INK if filled else '#ffffff',
              stroke=INK, stroke_width=2.5)


def staves():
    c = Canvas(700, 400)
    c.rect(0, 0, 700, 400, fill='#ffffff')
    treble_top, bass_top = 60, 204
    _stave(c, 30, 680, treble_top)
    _stave(c, 30, 680, bass_top)
    c.line(30, treble_top, 30, bass_top + 4 * GAP, stroke=INK, stroke_width=3)
    c.line(680, treble_top, 680, bass_top + 4 * GAP, stroke=INK, stroke_width=3)
    c.path(f'M24,{treble_top} Q8,{treble_top + 60} 18,{(treble_top + bass_top + 4 * GAP) / 2} '
           f'Q8,{bass_top + 4 * GAP - 60} 24,{bass_top + 4 * GAP}', fill='none', stroke=INK, stroke_width=4)
    _treble_clef(c, 70, treble_top)
    c.spot('treble_clef', 44, treble_top - 46, 52, 4 * GAP + 92)
    _bass_clef(c, 58, bass_top)
    c.spot('bass_clef', 44, bass_top - 8, 74, 4 * GAP - 4)
    # Lines and spaces, from the clefs to the end of the stave.
    for staff, top, lines, spaces in (('treble', treble_top, 'egbdf', 'face'),
                                      ('bass', bass_top, 'gbdfa', 'aceg')):
        bottom = top + 4 * GAP
        for i, letter in enumerate(lines):
            y = bottom - i * GAP
            c.spot(f'{staff}_line_{letter}', 160, y - GAP / 4, 500, GAP / 2)
        for i, letter in enumerate(spaces):
            y = bottom - i * GAP - GAP / 2
            c.spot(f'{staff}_space_{letter}', 160, y - GAP / 4, 500, GAP / 2)
    # Middle C on its own ledger line between the staves.
    middle = treble_top + 5 * GAP
    c.line(368, middle, 412, middle, stroke=INK, stroke_width=2)
    _head(c, 390, middle, filled=False)
    c.spot('middle_c', 366, middle - 13, 48, 26)
    return c.picture('music_staves.svg')


def bar():
    c = Canvas(920, 250)
    c.rect(0, 0, 920, 250, fill='#ffffff')
    top = 70
    bottom = top + 4 * GAP
    _stave(c, 10, 900, top)
    _treble_clef(c, 46, top)

    def y_of(step):
        return bottom - step * GAP / 2

    # Key signature: one sharp, on the top line (F).
    sx, sy = 104, top
    for dx in (-4, 4):
        c.line(sx + dx, sy - 16, sx + dx, sy + 16, stroke=INK, stroke_width=2)
    for dy in (-5, 5):
        c.line(sx - 10, sy + dy + 3, sx + 10, sy + dy - 3, stroke=INK, stroke_width=4)
    c.spot('key_signature', 90, top - 22, 28, 44)
    # Time signature 4/4.
    for y in (top + GAP * 2 - 4, bottom - 4):
        c.text(146, y, '4', font_size=50, font_weight='bold', fill=INK, text_anchor='middle')
    c.spot('time_signature', 128, top - 2, 36, 4 * GAP + 4)

    quavers, semiquavers = [], []
    for notes in BARS:
        for kind, _beats, step, x in notes:
            y = y_of(step)
            if kind == 'crotchet_rest':
                c.path(f'M{x - 6},{y - 26} l12,14 l-10,12 l12,14 q-14,-6 -10,10',
                       fill='none', stroke=INK, stroke_width=5, stroke_linejoin='round')
                c.spot('crotchet_rest', x - 14, y - 30, 28, 60)
                continue
            if kind == 'minim_rest':
                c.rect(x - 12, y - 10, 24, 10, fill=INK)
                c.line(x - 18, y, x + 18, y, stroke=INK, stroke_width=2)
                c.spot('minim_rest', x - 20, y - 22, 40, 34)
                continue
            _head(c, x, y, filled=kind in ('crotchet', 'quaver', 'semiquaver'))
            stem_down = step >= 5 and kind not in ('quaver', 'semiquaver')
            if kind != 'semibreve':
                if stem_down:
                    c.line(x - 12, y, x - 12, y + 66, stroke=INK, stroke_width=2.5)
                else:
                    c.line(x + 12, y, x + 12, y - 66, stroke=INK, stroke_width=2.5)
            if kind == 'dotted_minim':
                c.circle(x + 20, y - 4, 4, fill=INK)
            if kind == 'quaver':
                quavers.append((x, y))
            elif kind == 'semiquaver':
                semiquavers.append((x, y))
            elif kind == 'dotted_minim':
                c.spot(kind, x - 18, y - 16, 46, 84)
            else:
                spot_top = y - 74 if kind != 'semibreve' else y - 16
                c.spot(kind, x - 16, spot_top, 32, y + 14 - spot_top)
    for group, beams, name in ((quavers, 1, 'quavers'), (semiquavers, 2, 'semiquavers')):
        (x1, y1), (x2, y2) = group[0], group[-1]
        for b in range(beams):
            c.polygon([(x1 + 11, y1 - 66 + b * 10), (x2 + 13.5, y2 - 66 + b * 10),
                       (x2 + 13.5, y2 - 60 + b * 10), (x1 + 11, y1 - 60 + b * 10)], fill=INK)
        c.spot(name, x1 - 14, min(y1, y2) - 72, x2 - x1 + 28, max(y1, y2) - min(y1, y2) + 86)
    for x in (330, 520, 700):
        c.line(x, top, x, bottom, stroke=INK, stroke_width=2)
        c.spot('barline', x - 12, top - 4, 24, 4 * GAP + 8)
    c.line(888, top, 888, bottom, stroke=INK, stroke_width=2)
    c.rect(894, top, 6, 4 * GAP, fill=INK)
    c.spot('final_barline', 882, top - 4, 24, 4 * GAP + 8)
    return c.picture('music_bar.svg')


def pictures():
    return [staves(), bar()]
