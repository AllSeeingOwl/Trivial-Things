"""A phone keypad and a calculator keypad, drawn at the same size."""
from .svg import Canvas, STROKE

W, H = 300, 480
KEY = '#fbfbf8'
DARK = '#dfe4ea'


def _key(c, name, x, y, w, h, label, sub=None, fill=KEY, size=24):
    c.rect(x, y, w, h, rx=10, fill=fill, stroke=STROKE, stroke_width=2)
    if sub is None:
        c.text(x + w / 2, y + h / 2 + size * 0.36, label, font_size=size, font_weight='bold', fill=STROKE,
               text_anchor='middle')
    else:
        c.text(x + w / 2, y + h / 2 + 2, label, font_size=size, font_weight='bold', fill=STROKE,
               text_anchor='middle')
        c.text(x + w / 2, y + h - 7, sub, font_size=11, fill=STROKE, text_anchor='middle', letter_spacing=1)
    c.spot(name, x, y, w, h)


def phone():
    c = Canvas(W, H)
    c.rect(4, 4, W - 8, H - 8, rx=36, fill='#bcc5cf', stroke=STROKE, stroke_width=4)
    c.rect(118, 20, 64, 6, rx=3, fill=STROKE)                       # earpiece
    c.rect(30, 38, 240, 120, rx=8, fill='#e8f1e4', stroke=STROKE, stroke_width=3)  # screen
    # Call and end-call keys.
    _key(c, 'call_key', 30, 172, 100, 40, '', fill='#cfe8cf')
    c.path('M68,196 q12,-14 24,0 l-5,4 q-7,-6 -14,0 z', fill='#2e7d32')
    _key(c, 'end_key', 170, 172, 100, 40, '', fill='#f3d0d0')
    c.path('M208,190 q12,14 24,0 l-5,-4 q-7,6 -14,0 z', fill='#c62828')
    letters = {'2': 'ABC', '3': 'DEF', '4': 'GHI', '5': 'JKL', '6': 'MNO', '7': 'PQRS', '8': 'TUV',
               '9': 'WXYZ', '0': '+'}
    layout = ['123', '456', '789', '*0#']
    names = {'*': 'key_star', '#': 'key_hash'}
    for r, row in enumerate(layout):
        for col, label in enumerate(row):
            x, y = 30 + col * 84, 226 + r * 60
            _key(c, names.get(label, f'key_{label}'), x, y, 72, 50, label, letters.get(label))
    # The raised dot on 5, so the keys can be found by touch.
    c.circle(30 + 84 + 58, 226 + 60 + 14, 3.5, fill=STROKE)
    return c.picture('keypad_phone.svg', blank=True)


def calculator():
    c = Canvas(W, H)
    c.rect(4, 4, W - 8, H - 8, rx=22, fill='#5d6d7e', stroke=STROKE, stroke_width=4)
    c.rect(170, 22, 100, 26, fill='#5b4636', stroke=STROKE, stroke_width=2)  # solar panel
    for i in range(1, 4):
        c.line(170 + i * 25, 22, 170 + i * 25, 48, stroke='#8d7563', stroke_width=1.5)
    c.spot('solar_panel', 170, 22, 100, 26)
    c.rect(30, 60, 240, 70, rx=6, fill='#cfd8c4', stroke=STROKE, stroke_width=3)  # display
    c.text(256, 112, '0.', font_size=40, fill=STROKE, text_anchor='end', font_family='monospace')
    c.spot('display', 30, 60, 240, 70)
    grid = [
        [('key_clear', 'C'), ('key_percent', '%'), ('key_divide', '÷'), ('key_times', '×')],
        [('key_7', '7'), ('key_8', '8'), ('key_9', '9'), ('key_minus', '−')],
        [('key_4', '4'), ('key_5', '5'), ('key_6', '6'), ('key_plus', '+')],
        [('key_1', '1'), ('key_2', '2'), ('key_3', '3'), ('key_equals', '=')],
        [('key_0', '0'), None, ('key_point', '.'), None],
    ]
    step_x, step_y, kw, kh = 62, 64, 54, 54
    for r, row in enumerate(grid):
        for col, item in enumerate(row):
            if item is None:
                continue
            name, label = item
            x, y = 26 + col * step_x, 150 + r * step_y
            w = kw + step_x if name == 'key_0' else kw
            h = kh + step_y if name == 'key_equals' else kh
            fill = '#f0b27a' if col == 3 or name in ('key_clear', 'key_divide') else ('#d5dbdb' if r == 0 else KEY)
            _key(c, name, x, y, w, h, label, fill=fill, size=26)
    return c.picture('keypad_calculator.svg', blank=True)


def pictures():
    return [phone(), calculator()]
