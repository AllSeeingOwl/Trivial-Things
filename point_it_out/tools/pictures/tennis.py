"""A tennis court from above, net across the middle, drawn to scale.

The near player is at the bottom, facing up: their right-hand (deuce) side is
on the picture's right. The far player's deuce side is on the picture's left.
"""
from .svg import Canvas, STROKE

SCALE = 26                                   # pixels per metre
W, H = 470, 760
LENGTH, DOUBLES, SINGLES, SERVICE = 23.77, 10.97, 8.23, 6.40
LINE = '#ffffff'
B = 10                                       # half the height or width of a line's answer box


def pictures():
    c = Canvas(W, H)
    c.rect(0, 0, W, H, fill='#3f7f3f')
    left = round((W - DOUBLES * SCALE) / 2) - 12
    right = left + DOUBLES * SCALE
    alley = (DOUBLES - SINGLES) / 2 * SCALE
    s_left, s_right = left + alley, right - alley
    mid_x = (left + right) / 2
    top = (H - LENGTH * SCALE) / 2
    bottom = top + LENGTH * SCALE
    net = (top + bottom) / 2
    c.rect(left, top, right - left, bottom - top, fill='#5aa05a', stroke=LINE, stroke_width=3)
    line = {'stroke': LINE, 'stroke_width': 3}
    c.line(s_left, top, s_left, bottom, **line)
    c.line(s_right, top, s_right, bottom, **line)
    for sy in (net - SERVICE * SCALE, net + SERVICE * SCALE):
        c.line(s_left, sy, s_right, sy, **line)
    c.line(mid_x, net - SERVICE * SCALE, mid_x, net + SERVICE * SCALE, **line)
    for by, d in ((top, 1), (bottom, -1)):
        c.line(mid_x, by, mid_x, by + d * 10, **line)
    # Net, posts and the umpire's chair.
    c.line(left - 18, net, right + 18, net, stroke='#1b2631', stroke_width=5)
    c.line(left - 18, net, right + 18, net, stroke='#ecf0f1', stroke_width=1.5, stroke_dasharray='3 3')
    c.spot('net', left + 2, net - B, right - left - 4, 2 * B)
    for px in (left - 18, right + 18):
        c.circle(px, net, 6, fill='#1b2631')
        c.spot('net_post', px - 11, net - 12, 22, 24)
    c.rect(right + 36, net - 16, 26, 32, rx=3, fill='#8e5b2f', stroke=STROKE, stroke_width=2)
    c.rect(right + 41, net - 11, 16, 22, fill='#c39b6b')
    c.spot('umpire_chair', right + 34, net - 18, 30, 36)

    for half, sign in (('near', 1), ('far', -1)):
        service = net + sign * SERVICE * SCALE
        base = bottom if sign == 1 else top

        def box(name, x1, x2, y1, y2):
            c.spot(name, x1, min(y1, y2), x2 - x1, abs(y2 - y1))

        # Service boxes: the deuce box is on the right of the player at this end.
        box_left = (s_left + 2, mid_x - B - 2)
        box_right = (mid_x + B + 2, s_right - 2)
        deuce, ad = (box_right, box_left) if half == 'near' else (box_left, box_right)
        box(f'{half}_deuce_box', *deuce, net + sign * (B + 2), service - sign * (B + 2))
        box(f'{half}_ad_box', *ad, net + sign * (B + 2), service - sign * (B + 2))
        box('centre_service_line', mid_x - B, mid_x + B, net + sign * (B + 2), service - sign * (B + 4))
        box('the_t', mid_x - B, mid_x + B, service - B - 2, service + B + 2)
        box('service_line', s_left + 2, mid_x - B - 2, service - B, service + B)
        box('service_line', mid_x + B + 2, s_right - 2, service - B, service + B)
        box('no_mans_land', s_left + 2, s_right - 2, service + sign * (B + 2), base - sign * (B + 4))
        box('baseline', left, mid_x - B - 2, base - B, base + B)
        box('baseline', mid_x + B + 2, right, base - B, base + B)
        box('centre_mark', mid_x - B, mid_x + B, base - B - 3, base + B + 3)
        box('tramlines', left + 1, s_left - 1, net + sign * (B + 2), base - sign * (B + 2))
        box('tramlines', s_right + 1, right - 1, net + sign * (B + 2), base - sign * (B + 2))
    return [c.picture('tennis_court.svg')]
