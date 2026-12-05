"""Build the starter pictures drawn by code, and their questions.

Writes each picture's SVG into static/images and puts each generated set's
questions into Point It Out.csv, turning spot names into answer areas. Rows of
other sets, and rows with no set, are left exactly as they are.

    python3 tools/pictures/build.py           # write the files
    python3 tools/pictures/build.py --check   # report anything out of date
"""
import csv
import io
import os
import sys

if __package__ in (None, ''):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = 'pictures'

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(os.path.dirname(HERE))
QUESTIONS_DIR = os.path.join(HERE, 'questions')
IMAGE_DIR = os.path.join(APP_DIR, 'static', 'images')
CSV_PATH = os.path.join(APP_DIR, 'Point It Out.csv')

# (set name, questions file, function returning the set's pictures in order)
from .svg import blank_name  # noqa: E402
from . import dinner, keyboard, keypads, pc_back, periodic_table, human_body, compass, music, cricket, football, tennis, snooker, darts, golf, rugby, basketball, baseball, chess  # noqa: E402

SETS = [
    ('Keyboard', 'keyboard.csv', keyboard.pictures),
    ('Keypads', 'keypads.csv', keypads.pictures),
    ('Dinner Table', 'dinner.csv', dinner.pictures),
    ('Back of a PC', 'pc_back.csv', pc_back.pictures),
    ('Periodic Table', 'periodic_table.csv', periodic_table.pictures),
    ('Human Body', 'human_body.csv', human_body.pictures),
    ('Compass', 'compass.csv', compass.pictures),
    ('Music', 'music.csv', music.pictures),
    ('Cricket', 'cricket.csv', cricket.pictures),
    ('Football', 'football.csv', football.pictures),
    ('Tennis', 'tennis.csv', tennis.pictures),
    ('Snooker', 'snooker.csv', snooker.pictures),
    ('Darts', 'darts.csv', darts.pictures),
    ('Golf', 'golf.csv', golf.pictures),
    ('Rugby', 'rugby.csv', rugby.pictures),
    ('Basketball', 'basketball.csv', basketball.pictures),
    ('Baseball', 'baseball.csv', baseball.pictures),
    ('Chess', 'chess.csv', chess.pictures),
]

# Seconds to show each set's labelled picture before its question (the Memorise column).
MEMORISE = {'Keyboard': 10, 'Periodic Table': 10, 'Keypads': 5, 'Darts': 5, 'Chess': 5, 'Compass': 5}


def area_text(boxes):
    return '; '.join(', '.join(f'{v:g}' for v in box) for box in boxes)


def generated_rows(sets=None, questions_dir=QUESTIONS_DIR):
    """Return ({filename: svg}, [csv rows]) for the generated sets."""
    sets = SETS if sets is None else sets
    svgs, rows = {}, []
    for set_name, questions_file, make_pictures in sets:
        pictures = make_pictures()
        by_name = {p.filename: p for p in pictures}
        for p in pictures:
            svgs[p.filename] = p.svg
            if p.blank is not None:
                svgs[blank_name(p.filename)] = p.blank
        path = os.path.join(questions_dir, questions_file)
        with open(path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            current = None
            for line, row in enumerate(reader, start=2):
                where = f'{questions_file} line {line}'
                listed = [n.strip() for n in (row['Pictures'] or '').split('|') if n.strip()]
                if listed:
                    missing = [n for n in listed if n not in by_name]
                    if missing:
                        raise ValueError(f'{where}: unknown picture {missing[0]!r}')
                    current = listed
                if not current:
                    raise ValueError(f'{where}: no pictures')
                if (row['Set'] or '').strip() != set_name:
                    raise ValueError(f'{where}: Set must be {set_name!r}')
                correct = int((row['Correct Picture'] or '1').strip() or '1')
                if not 1 <= correct <= len(current):
                    raise ValueError(f'{where}: correct picture {correct} is out of range')
                picture = by_name[current[correct - 1]]
                boxes = []
                for spot in (s.strip() for s in (row['Spot'] or '').split(';')):
                    if not spot:
                        continue
                    if spot not in picture.spots:
                        raise ValueError(f'{where}: no spot {spot!r} on {picture.filename}')
                    boxes.extend(picture.spots[spot])
                memorise = str(MEMORISE[set_name]) if boxes and set_name in MEMORISE else ''
                rows.append([row['Category'], row['Question'], row['Pictures'], row['Correct Picture'],
                             area_text(boxes), row['Explanation'], row['Set'], memorise])
    return svgs, rows


def merge(existing, generated, owned):
    header, body = existing[0], existing[1:]
    if 'Memorise' not in header:
        header = header + ['Memorise']
    set_column = header.index('Set')
    kept = [r + [''] * (len(header) - len(r)) for r in body
            if len(r) <= set_column or r[set_column] not in owned]
    return [header] + kept + generated


def _csv_text(rows):
    out = io.StringIO()
    csv.writer(out, lineterminator='\n').writerows(rows)
    return out.getvalue()


def _read(path):
    try:
        with open(path, newline='', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return None


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    check = '--check' in argv
    svgs, rows = generated_rows()
    existing = list(csv.reader(io.StringIO(_read(CSV_PATH))))
    wanted = {os.path.join(IMAGE_DIR, name): text for name, text in svgs.items()}
    wanted[CSV_PATH] = _csv_text(merge(existing, rows, {s for s, _, _ in SETS}))
    stale = [path for path, text in wanted.items() if _read(path) != text]
    if check:
        for path in stale:
            print(f'out of date: {os.path.relpath(path, APP_DIR)}')
        return 1 if stale else 0
    for path in stale:
        with open(path, 'w', newline='', encoding='utf-8') as f:
            f.write(wanted[path])
        print(f'wrote {os.path.relpath(path, APP_DIR)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
