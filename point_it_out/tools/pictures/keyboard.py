"""A UK (ISO) keyboard without a numeric keypad."""
from .svg import Canvas, STROKE

U = 50          # one key width, in canvas units
GAP = 3         # space drawn between neighbouring keys
LEFT, TOP = 15, 15

KEY_FILL = '#fbfbf8'
MOD_FILL = '#dfe4ea'


def _rows():
    """Each row: list of (spot id, width in keys, legends, is_modifier) or a float gap."""
    f_row = [('esc', 1, ['Esc'], True), 1.0]
    for block in ((1, 2, 3, 4), (5, 6, 7, 8), (9, 10, 11, 12)):
        f_row += [(f'f{n}', 1, [f'F{n}'], True) for n in block] + [0.5]
    f_row.pop()

    def symbols(pairs):
        return [(name, 1, [top, bottom], False) for name, top, bottom in pairs]

    number_row = symbols([('backtick', '¬', '`')]) + symbols(
        [(str(d), s, str(d)) for d, s in zip('1234567890', '!"£$%^&*()')]
    ) + symbols([('minus', '_', '-'), ('equals', '+', '=')]) + [('backspace', 2, ['Backspace'], True)]

    def letters(text):
        return [(c, 1, [c.upper()], False) for c in text]

    top_row = [('tab', 1.5, ['Tab'], True)] + letters('qwertyuiop') + symbols(
        [('lbracket', '{', '['), ('rbracket', '}', ']')])
    home_row = [('caps', 1.75, ['Caps Lock'], True)] + letters('asdfghjkl') + symbols(
        [('semicolon', ':', ';'), ('quote', '@', "'"), ('hash', '~', '#')])
    bottom_row = [('lshift', 1.25, ['Shift'], True)] + symbols([('backslash', '|', '\\')]) + letters(
        'zxcvbnm') + symbols([('comma', '<', ','), ('period', '>', '.'), ('slash', '?', '/')]) + [
        ('rshift', 2.75, ['Shift'], True)]
    space_row = [('lctrl', 1.25, ['Ctrl'], True), ('win', 1.25, ['Win'], True), ('lalt', 1.25, ['Alt'], True),
                 ('space', 6.25, [], False), ('altgr', 1.25, ['Alt Gr'], True), ('rwin', 1.25, ['Win'], True),
                 ('menu', 1.25, ['Menu'], True), ('rctrl', 1.25, ['Ctrl'], True)]
    return [f_row, number_row, top_row, home_row, bottom_row, space_row]


def _key(c, name, x, y, w, h, legends, modifier):
    c.rect(x + GAP / 2, y + GAP / 2, w - GAP, h - GAP, rx=5, fill=MOD_FILL if modifier else KEY_FILL,
           stroke=STROKE, stroke_width=1.5)
    if len(legends) == 2:
        c.text(x + 10, y + 21, legends[0], font_size=15, fill=STROKE)
        c.text(x + 10, y + h - 10, legends[1], font_size=15, fill=STROKE)
    elif legends:
        size = 20 if len(legends[0]) == 1 else 12
        c.text(x + 9, y + (h + size) / 2 - 3, legends[0], font_size=size, fill=STROKE,
               font_weight='bold' if size == 20 else 'normal')
    c.spot(f'key_{name}', x + GAP / 2, y + GAP / 2, w - GAP, h - GAP)


def pictures():
    rows = _rows()
    width = LEFT * 2 + U * 18.5
    height = TOP * 2 + U * 6.25
    c = Canvas(int(width), int(height))
    c.rect(2, 2, width - 4, height - 4, rx=14, fill='#bcc5cf', stroke=STROKE, stroke_width=3)
    y = TOP
    for r, row in enumerate(rows):
        x = LEFT
        for item in row:
            if isinstance(item, float):
                x += item * U
                continue
            name, w, legends, modifier = item
            _key(c, name, x, y, w * U, U, legends, modifier)
            x += w * U
        if r == 2:
            # Upper part of the L-shaped Enter key, to the right of the ] key.
            enter_x = x
        y += U * (1.25 if r == 0 else 1)
        if r == 3:
            home_y = y - U
    # Enter: upper part on the Q row, lower part on the A row, drawn as one L.
    top_y = TOP + U * 2.25
    right = LEFT + U * 15 - GAP / 2
    lower_x = LEFT + U * 13.75 + GAP / 2
    upper_x = enter_x + GAP / 2
    c.polygon([(upper_x, top_y + GAP / 2), (right, top_y + GAP / 2), (right, top_y + 2 * U - GAP / 2),
               (lower_x, top_y + 2 * U - GAP / 2), (lower_x, top_y + U - GAP / 2),
               (upper_x, top_y + U - GAP / 2)], fill=MOD_FILL, stroke=STROKE, stroke_width=1.5)
    c.text(upper_x + 18, top_y + 33, 'Enter', font_size=12, fill=STROKE)
    c.path(f'M{right - 14},{top_y + 48} v14 h-22 m6,-6 l-6,6 l6,6', fill='none', stroke=STROKE, stroke_width=2)
    c.spot('key_enter', upper_x, top_y + GAP / 2, right - upper_x, U - GAP)
    c.spot('key_enter', lower_x, top_y + U + GAP / 2, right - lower_x, U - GAP)
    # Touch-typing bumps on F and J.
    for letter in 'fj':
        bx = LEFT + U * (1.75 + 'asdfghjkl'.index(letter)) + U / 2
        c.line(bx - 5, home_y + U - 8, bx + 5, home_y + U - 8, stroke=STROKE, stroke_width=3,
               stroke_linecap='round')
    # Arrow keys in an inverted T to the right of the main block.
    ax = LEFT + U * 15.5
    row4 = TOP + U * 5.25
    arrows = [('up', ax + U, row4 - U, 'M0,-8 L8,6 L-8,6 Z'), ('left', ax, row4, 'M-8,0 L6,-8 L6,8 Z'),
              ('down', ax + U, row4, 'M0,8 L8,-6 L-8,-6 Z'), ('right', ax + 2 * U, row4, 'M8,0 L-6,-8 L-6,8 Z')]
    for name, x, y, shape in arrows:
        _key(c, name, x, y, U, U, [], True)
        c.path(shape, transform=f'translate({x + U / 2},{y + U / 2})', fill=STROKE)
    return [c.picture('keyboard_uk.svg', blank=True)]
