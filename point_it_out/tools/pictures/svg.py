"""A tiny SVG drawing helper that also records named answer spots.

Each starter picture is drawn on a Canvas in its own units. Calling spot()
records where something is, so questions can name it ("key_g", "fish_knife")
instead of carrying hand-typed coordinates.
"""
from collections import namedtuple
from xml.sax.saxutils import escape, quoteattr

STROKE = '#2c3e50'

# blank: the same drawing without its text, for memorising (None if not wanted)
Picture = namedtuple('Picture', 'filename svg spots containers blank', defaults=(None,))


def blank_name(filename):
    """The blank copy's file name: periodic_table.svg -> periodic_table.blank.svg."""
    stem, dot, ext = filename.rpartition('.')
    return f'{stem}.blank.{ext}'


def _num(value):
    return f'{round(value, 2):g}' if isinstance(value, float) else str(value)


def _attrs(attrs):
    return ''.join(f' {k.rstrip("_").replace("_", "-")}={quoteattr(_num(v))}' for k, v in attrs.items())


class Canvas:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.parts = []
        self.spots = {}

    def _add(self, tag, attrs, text=None):
        if text is None:
            self.parts.append(f'<{tag}{_attrs(attrs)}/>')
        else:
            self.parts.append(f'<{tag}{_attrs(attrs)}>{escape(text)}</{tag}>')

    def rect(self, x, y, w, h, **attrs):
        self._add('rect', {'x': x, 'y': y, 'width': w, 'height': h, **attrs})

    def circle(self, cx, cy, r, **attrs):
        self._add('circle', {'cx': cx, 'cy': cy, 'r': r, **attrs})

    def ellipse(self, cx, cy, rx, ry, **attrs):
        self._add('ellipse', {'cx': cx, 'cy': cy, 'rx': rx, 'ry': ry, **attrs})

    def line(self, x1, y1, x2, y2, **attrs):
        self._add('line', {'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2, **attrs})

    def path(self, d, **attrs):
        self._add('path', {'d': d, **attrs})

    def polygon(self, points, **attrs):
        self._add('polygon', {'points': ' '.join(f'{_num(x)},{_num(y)}' for x, y in points), **attrs})

    def text(self, x, y, s, **attrs):
        self._add('text', {'x': x, 'y': y, 'font_family': 'sans-serif', **attrs}, s)

    def spot(self, name, x, y, w, h):
        box = (round(x / self.width * 100, 2), round(y / self.height * 100, 2),
               round(w / self.width * 100, 2), round(h / self.height * 100, 2))
        self.spots.setdefault(name, []).append(box)

    def _svg(self, parts):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" '
                f'width="{self.width}" height="{self.height}">\n' + '\n'.join(parts) + '\n</svg>\n')

    def picture(self, filename, containers=(), blank=False):
        """With blank=True, also make the copy without text that players answer on."""
        blank_svg = self._svg([p for p in self.parts if not p.startswith('<text')]) if blank else None
        return Picture(filename, self._svg(self.parts), {k: list(v) for k, v in self.spots.items()},
                       tuple(containers), blank_svg)
