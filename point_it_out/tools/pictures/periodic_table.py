"""The periodic table: 118 elements, with the lanthanides and actinides below."""
from .svg import Canvas, STROKE

SYMBOLS = ('H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br '
           'Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er '
           'Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md '
           'No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og').split()

CELL, GAP, MARGIN, F_GAP = 52, 3, 15, 22

FAMILY_COLOURS = {
    'alkali': '#f5b7b1', 'alkaline': '#fad7a0', 'transition': '#f9e79f', 'post': '#d5dbdb',
    'metalloid': '#a9dfbf', 'nonmetal': '#aed6f1', 'noble': '#d7bde2', 'lanthanide': '#f8c9e0',
    'actinide': '#f5cba7',
}
METALLOIDS = {'B', 'Si', 'Ge', 'As', 'Sb', 'Te', 'At'}
NONMETALS = {'H', 'C', 'N', 'O', 'F', 'P', 'S', 'Cl', 'Se', 'Br', 'I'}
NOBLE = {'He', 'Ne', 'Ar', 'Kr', 'Xe', 'Rn', 'Og'}


def position(number):
    """(column 1-18, row) for an atomic number; rows 9 and 10 are the lanthanide and actinide rows."""
    if number == 1:
        return 1, 1
    if number == 2:
        return 18, 1
    for row, start in ((2, 3), (3, 11)):
        if start <= number < start + 8:
            offset = number - start
            return (offset + 1 if offset < 2 else offset + 11), row
    for row, start in ((4, 19), (5, 37)):
        if start <= number < start + 18:
            return number - start + 1, row
    for row, start in ((6, 55), (7, 87)):
        if start <= number < start + 32:
            offset = number - start
            if offset < 2:
                return offset + 1, row
            if offset < 16:
                return offset + 2, row + 3          # f-block, columns 4-17
            return offset - 13, row
    raise ValueError(number)


def family(number, symbol):
    column, row = position(number)
    if row == 9:
        return 'lanthanide'
    if row == 10:
        return 'actinide'
    if symbol in NOBLE:
        return 'noble'
    if symbol in NONMETALS:
        return 'nonmetal'
    if symbol in METALLOIDS:
        return 'metalloid'
    if column == 1:
        return 'alkali'
    if column == 2:
        return 'alkaline'
    if 3 <= column <= 12:
        return 'transition'
    return 'post'


def pictures():
    width = MARGIN * 2 + 18 * CELL + 17 * GAP
    height = MARGIN * 2 + 9 * CELL + 8 * GAP + F_GAP
    c = Canvas(width, height)
    c.rect(0, 0, width, height, fill='#ffffff')
    for number, symbol in enumerate(SYMBOLS, start=1):
        column, row = position(number)
        x = MARGIN + (column - 1) * (CELL + GAP)
        y = MARGIN + (min(row, 7) - 1) * (CELL + GAP)
        if row > 7:
            y = MARGIN + (row - 2) * (CELL + GAP) + F_GAP
        c.rect(x, y, CELL, CELL, rx=3, fill=FAMILY_COLOURS[family(number, symbol)], stroke=STROKE,
               stroke_width=1.2)
        c.text(x + 4, y + 13, str(number), font_size=10, fill=STROKE)
        c.text(x + CELL / 2, y + 38, symbol, font_size=20, font_weight='bold', fill=STROKE,
               text_anchor='middle')
        c.spot(f'el_{symbol.lower()}', x, y, CELL, CELL)
    return [c.picture('periodic_table.svg', blank=True)]
