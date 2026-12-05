"""A chessboard in the starting position, White at the bottom. Every square is a spot
(sq_a1 to sq_h8), so pieces are pointed at by the square they stand on."""
from .svg import Canvas, STROKE

FILES = 'abcdefgh'
MARGIN, CELL = 40, 66
LIGHT, DARK = '#f0d9b5', '#b58863'
START = {}
for _i, _f in enumerate(FILES):
    START[f'{_f}1'], START[f'{_f}8'] = 'RNBQKBNR'[_i], 'rnbqkbnr'[_i]
    START[f'{_f}2'], START[f'{_f}7'] = 'P', 'p'


def is_dark(square):
    return (FILES.index(square[0]) + int(square[1]) - 1) % 2 == 0


def _circle(cx, cy, r):
    return f'M{cx - r},{cy} a{r},{r} 0 1,0 {2 * r},0 a{r},{r} 0 1,0 {-2 * r},0 Z'


# Each piece is drawn in a 100-unit box and scaled to fit a square.
_BASE = 'M22,88 L78,88 L74,78 L26,78 Z'
SHAPES = {
    'p': [_BASE, 'M36,78 L64,78 L58,52 L42,52 Z', _circle(50, 40, 13)],
    'r': [_BASE, 'M32,78 L68,78 L65,40 L35,40 Z',
          'M28,40 L72,40 L72,20 L63,20 L63,28 L55,28 L55,20 L45,20 L45,28 L37,28 L37,20 L28,20 Z'],
    'n': [_BASE, 'M30,78 L72,78 C74,52 66,28 50,18 L46,8 L40,20 C30,28 22,42 20,54 L28,60 L44,50 '
                 'C40,62 32,68 30,78 Z'],
    'b': [_BASE, 'M38,78 L62,78 L57,62 L43,62 Z', 'M50,22 C66,34 66,54 57,62 L43,62 C34,54 34,34 50,22 Z',
          _circle(50, 16, 6)],
    'q': [_BASE, 'M30,78 L70,78 L78,30 L64,52 L58,24 L50,50 L42,24 L36,52 L22,30 Z',
          _circle(22, 28, 5), _circle(42, 22, 5), _circle(58, 22, 5), _circle(78, 28, 5)],
    'k': [_BASE, 'M32,78 L68,78 L74,46 C74,32 26,32 26,46 Z',
          'M46,6 L54,6 L54,14 L62,14 L62,22 L54,22 L54,32 L46,32 L46,22 L38,22 L38,14 L46,14 Z'],
}


def square_xy(square):
    return MARGIN + FILES.index(square[0]) * CELL, MARGIN + (8 - int(square[1])) * CELL


def pictures():
    size = MARGIN * 2 + 8 * CELL
    c = Canvas(size, size)
    c.rect(0, 0, size, size, fill='#5b3a29')
    for f in FILES:
        for r in range(1, 9):
            sq = f'{f}{r}'
            x, y = square_xy(sq)
            c.rect(x, y, CELL, CELL, fill=DARK if is_dark(sq) else LIGHT)
            c.spot(f'sq_{sq}', x, y, CELL, CELL)
    c.rect(MARGIN, MARGIN, 8 * CELL, 8 * CELL, fill='none', stroke=STROKE, stroke_width=2)
    label = {'fill': '#f0d9b5', 'font_size': 20, 'font_weight': 'bold', 'text_anchor': 'middle'}
    for i, f in enumerate(FILES):
        x = MARGIN + i * CELL + CELL / 2
        c.text(x, MARGIN - 13, f, **label)
        c.text(x, size - 13, f, **label)
    for r in range(1, 9):
        y = MARGIN + (8 - r) * CELL + CELL / 2 + 7
        c.text(MARGIN / 2, y, str(r), **label)
        c.text(size - MARGIN / 2, y, str(r), **label)
    for sq, piece in START.items():
        x, y = square_xy(sq)
        white = piece.isupper()
        style = {'fill': '#fbfaf3' if white else '#2b2b2b', 'stroke': '#111111' if white else '#d0d0d0',
                 'stroke_width': 3, 'stroke_linejoin': 'round',
                 'transform': f'translate({x + 3},{y + 3}) scale({(CELL - 6) / 100})'}
        for d in SHAPES[piece.lower()]:
            c.path(d, **style)
        if piece.lower() == 'n':
            c.circle(x + 3 + 0.6 * 40, y + 3 + 0.6 * 30, 2.5, fill='#111111' if white else '#d0d0d0')
    return [c.picture('chessboard.svg', blank=True)]
