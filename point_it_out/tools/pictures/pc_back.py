"""The back of a generic desktop tower: power supply, motherboard ports, fan, graphics card."""
import math

from .svg import Canvas, STROKE

W, H = 420, 800
CASE = '#aab4be'
PANEL = '#7f8c99'
SOCKET = '#1f2a36'


def _fan(c, cx, cy, r):
    c.circle(cx, cy, r, fill='#5d6d7e', stroke=STROKE, stroke_width=3)
    for k in range(1, 5):
        c.circle(cx, cy, r * k / 5, fill='none', stroke='#c9d1d9', stroke_width=2)
    for a in range(0, 360, 45):
        rad = math.radians(a)
        c.line(cx, cy, cx + r * math.cos(rad), cy + r * math.sin(rad), stroke='#c9d1d9', stroke_width=2)
    c.circle(cx, cy, r * 0.18, fill=STROKE)


def _usb_a(c, x, y):
    c.rect(x, y, 40, 20, rx=2, fill='#ecf0f1', stroke=STROKE, stroke_width=2)
    c.rect(x + 5, y + 4, 30, 6, fill='#2e86de')
    c.spot('usb_a', x, y, 40, 20)


def _hdmi(c, name, x, y, fill=SOCKET):
    c.path(f'M{x},{y} h50 v12 l-6,8 h-38 l-6,-8 Z', fill=fill, stroke='#ecf0f1', stroke_width=2)
    c.spot(name, x, y, 50, 20)


def _displayport(c, name, x, y):
    c.path(f'M{x},{y} h46 v22 h-38 l-8,-8 Z', fill=SOCKET, stroke='#ecf0f1', stroke_width=2)
    c.spot(name, x, y, 46, 22)


def pictures():
    c = Canvas(W, H)
    c.rect(8, 8, W - 16, H - 16, rx=10, fill=CASE, stroke=STROKE, stroke_width=4)

    # Power supply.
    c.rect(26, 26, 368, 134, rx=4, fill=PANEL, stroke=STROKE, stroke_width=3)
    c.spot('power_supply', 26, 26, 368, 134)
    c.path('M52,64 h60 v46 h-48 l-12,-12 Z', fill=SOCKET, stroke='#ecf0f1', stroke_width=2)
    for px in (66, 82, 98):
        c.rect(px - 3, 80 if px != 82 else 72, 6, 14, fill='#d5dbdb')
    c.spot('power_socket', 52, 64, 60, 46)
    c.rect(128, 66, 30, 42, rx=4, fill=SOCKET, stroke='#ecf0f1', stroke_width=2)
    c.line(143, 72, 143, 84, stroke='#ecf0f1', stroke_width=3)
    c.circle(143, 97, 6, fill='none', stroke='#ecf0f1', stroke_width=2.5)
    c.spot('power_switch', 128, 66, 30, 42)
    _fan(c, 300, 93, 56)
    c.spot('psu_fan', 244, 37, 112, 112)

    # Motherboard ports, top to bottom.
    c.rect(30, 180, 110, 452, rx=3, fill='#c7ced6', stroke=STROKE, stroke_width=2)
    c.circle(85, 202, 14, fill='#7d3c98', stroke=STROKE, stroke_width=2)
    c.path('M85,188 a14,14 0 0,1 0,28 Z', fill='#27ae60')
    for hx, hy in ((80, 198), (90, 198), (85, 208)):
        c.circle(hx, hy, 2, fill=SOCKET)
    c.spot('ps2', 71, 188, 28, 28)
    _usb_a(c, 65, 228)
    _usb_a(c, 65, 254)
    c.path('M58,290 h54 l-6,26 h-42 Z', fill='#2e5cb8', stroke=STROKE, stroke_width=2)
    for row, (x0, n) in enumerate(((64, 5), (68, 5), (66, 5))):
        for k in range(n):
            c.circle(x0 + 8 + k * 8, 296 + row * 7, 1.6, fill='#ecf0f1')
    c.spot('vga', 58, 290, 54, 26)
    _hdmi(c, 'hdmi', 60, 332)
    _displayport(c, 'displayport', 62, 366)
    c.rect(67, 402, 36, 20, rx=10, fill=SOCKET, stroke='#ecf0f1', stroke_width=2)
    c.rect(75, 410, 20, 4, rx=2, fill='#d5dbdb')
    c.spot('usb_c', 67, 402, 36, 20)
    _usb_a(c, 65, 438)
    _usb_a(c, 65, 464)
    c.rect(68, 500, 34, 30, fill=SOCKET, stroke='#ecf0f1', stroke_width=2)
    c.rect(78, 524, 14, 6, fill='#c7ced6')
    c.rect(76, 504, 18, 4, fill='#f1c40f')
    c.spot('ethernet', 68, 500, 34, 30)
    jacks = [('audio_blue', '#2e86de'), ('audio_orange', '#e67e22'), ('audio_green', '#27ae60'),
             ('audio_black', '#1b1b1b'), ('audio_pink', '#ec7fb2'), ('audio_grey', '#95a5a6')]
    for i, (name, colour) in enumerate(jacks):
        jx, jy = 68 + (i % 2) * 34, 556 + (i // 2) * 26
        c.circle(jx, jy, 11, fill=colour, stroke=STROKE, stroke_width=2)
        c.circle(jx, jy, 4, fill=SOCKET)
        c.spot(name, jx - 11, jy - 11, 22, 22)

    # Exhaust fan beside the ports.
    c.rect(172, 186, 200, 200, rx=6, fill='#95a5a6', stroke=STROKE, stroke_width=2)
    _fan(c, 272, 286, 92)
    c.spot('case_fan', 180, 194, 184, 184)

    # Expansion slots: a graphics card, then blank covers.
    c.rect(26, 652, 368, 58, rx=3, fill='#566573', stroke=STROKE, stroke_width=2)
    c.spot('graphics_card', 26, 652, 368, 58)
    _hdmi(c, 'gpu_hdmi', 44, 670, fill=SOCKET)
    _displayport(c, 'gpu_displayport', 112, 669)
    _displayport(c, 'gpu_displayport', 176, 669)
    for vx in range(250, 380, 14):
        c.rect(vx, 664, 8, 34, rx=3, fill=SOCKET)
    for k in range(2):
        sy = 718 + k * 34
        c.rect(26, sy, 368, 28, rx=3, fill='#bfc9d1', stroke=STROKE, stroke_width=2)
        for vx in range(60, 370, 22):
            c.rect(vx, sy + 10, 14, 8, rx=3, fill='#8d99a6')
    c.spot('slot_covers', 26, 718, 368, 62)
    return [c.picture('pc_back.svg', containers=('power_supply', 'graphics_card'))]
