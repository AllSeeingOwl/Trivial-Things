"""Tests for the starter pictures drawn by code (tools/pictures)."""
import csv
import os
import sys
# Only parses SVG the test itself just generated, never untrusted input,
# so Bandit's B314 (untrusted XML) does not apply here.
import xml.etree.ElementTree as ET  # nosec B405

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))

from pictures import build  # noqa: E402
from pictures.svg import Canvas, blank_name  # noqa: E402

import point_it_out_app as app_module  # noqa: E402

QUESTION_HEADER = ['Category', 'Question', 'Pictures', 'Correct Picture', 'Spot', 'Explanation', 'Set']


# --- drawing helpers -------------------------------------------------------

def test_text_is_escaped():
    c = Canvas(10, 10)
    c.text(1, 1, '<&>"')
    root = ET.fromstring(c.picture('t.svg').svg)  # nosec B314
    assert root.find('{http://www.w3.org/2000/svg}text').text == '<&>"'


def test_attribute_underscores_become_dashes():
    c = Canvas(10, 10)
    c.text(1, 1, 'A', font_size=3)
    assert 'font-size="3"' in c.picture('t.svg').svg


def test_text_font_can_be_overridden():
    c = Canvas(10, 10)
    c.text(1, 1, '0', font_family='monospace')
    svg = c.picture('t.svg').svg
    ET.fromstring(svg)  # nosec B314
    assert 'font-family="monospace"' in svg


def test_spot_in_percent():
    c = Canvas(200, 100)
    c.spot('a', 20, 10, 40, 20)
    assert c.picture('t.svg').spots['a'] == [(10.0, 10.0, 20.0, 20.0)]
    c.spot('a', 0, 0, 2, 1)
    assert c.picture('t.svg').spots['a'][1] == (0.0, 0.0, 1.0, 1.0)


def test_area_text():
    assert build.area_text([(10.0, 20.5, 5.0, 5.0), (1.25, 2.0, 3.0, 4.0)]) == '10, 20.5, 5, 5; 1.25, 2, 3, 4'


# --- building rows ---------------------------------------------------------

def two_pictures():
    one = Canvas(100, 100)
    one.spot('only_on_one', 10, 10, 10, 10)
    two = Canvas(100, 100)
    two.spot('on_two', 50, 50, 10, 10)
    return [one.picture('one.svg'), two.picture('two.svg')]


def write_questions(path, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(QUESTION_HEADER)
        w.writerows(rows)


def test_generated_rows_translate_spots(tmp_path):
    write_questions(tmp_path / 'q.csv', [
        ['Cat', 'Point to it.', 'one.svg|two.svg', '2', 'on_two', 'Because.', 'S'],
        ['Cat', 'Which one?', '', '1', '', 'That one.', 'S', ''],
    ])
    svgs, rows = build.generated_rows([('S', 'q.csv', two_pictures)], str(tmp_path))
    assert set(svgs) == {'one.svg', 'two.svg'}
    assert rows == [
        ['Cat', 'Point to it.', 'one.svg|two.svg', '2', '50, 50, 10, 10', 'Because.', 'S', ''],
        ['Cat', 'Which one?', '', '1', '', 'That one.', 'S', ''],
    ]


def test_unknown_spot_names_file_and_line(tmp_path):
    write_questions(tmp_path / 'q.csv', [
        ['Cat', 'Fine.', 'one.svg|two.svg', '1', 'only_on_one', '', 'S'],
        ['Cat', 'Typo.', '', '1', 'nope', '', 'S'],
    ])
    with pytest.raises(ValueError, match=r'q\.csv.*line 3'):
        build.generated_rows([('S', 'q.csv', two_pictures)], str(tmp_path))


def test_spot_looked_up_on_correct_picture(tmp_path):
    write_questions(tmp_path / 'q.csv', [
        ['Cat', 'Wrong picture.', 'one.svg|two.svg', '2', 'only_on_one', '', 'S'],
    ])
    with pytest.raises(ValueError, match='only_on_one'):
        build.generated_rows([('S', 'q.csv', two_pictures)], str(tmp_path))


def test_several_spots_combine_their_boxes(tmp_path):
    c = Canvas(100, 100)
    c.spot('a', 0, 0, 10, 10)
    c.spot('b', 20, 20, 10, 10)
    write_questions(tmp_path / 'q.csv', [['Cat', 'Either.', 'p.svg', '1', 'a; b', '', 'S']])
    _, rows = build.generated_rows([('S', 'q.csv', lambda: [c.picture('p.svg')])], str(tmp_path))
    assert rows[0][4] == '0, 0, 10, 10; 20, 20, 10, 10'


def test_merge_keeps_other_rows():
    header = ['Category', 'Question', 'Pictures', 'Correct Picture', 'Answer Area', 'Explanation', 'Set']
    a = ['c', 'A', 'a.svg', '1', '', '', 'X']
    b = ['c', 'B', 'b.svg', '1', '', '', 'Y']
    c = ['c', 'C', 'c.svg', '1', '', '', '']
    g = ['c', 'G', 'g.svg', '1', '', '', 'Y', '']
    merged = build.merge([header, a, b, c], [g], {'Y'})
    assert merged == [header + ['Memorise'], a + [''], c + [''], g]
    assert build.merge(merged, [g], {'Y'}) == merged


# --- the committed pictures and questions ----------------------------------

ALL_SVGS, ALL_ROWS = build.generated_rows()
ALL_PICTURES = [p for _, _, fn in build.SETS for p in fn()]


def test_committed_files_match_build():
    assert build.main(['--check']) == 0


@pytest.mark.parametrize('name', sorted(ALL_SVGS))
def test_every_svg_parses(name):
    ET.fromstring(ALL_SVGS[name])  # nosec B314


@pytest.mark.parametrize('picture', ALL_PICTURES, ids=lambda p: p.filename)
def test_boxes_fit_and_are_sensible(picture):
    for name, boxes in picture.spots.items():
        for left, top, width, height in boxes:
            assert left >= 0 and top >= 0, name
            assert left + width <= 100.01 and top + height <= 100.01, name
            assert width >= 2.5 and height >= 2.5, f'{name} is too small to point at'
            if name not in picture.containers:
                assert width * height / 100 <= 15, f'{name} covers too much of the picture'


def overlap(a, b):
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return max(w, 0) * max(h, 0)


@pytest.mark.parametrize('picture', ALL_PICTURES, ids=lambda p: p.filename)
def test_spots_do_not_overlap(picture):
    names = [n for n in picture.spots if n not in picture.containers]
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            for a in picture.spots[first]:
                for b in picture.spots[second]:
                    smaller = min(a[2] * a[3], b[2] * b[3])
                    assert overlap(a, b) < 0.1 * smaller, f'{first} overlaps {second}'


def test_generated_rows_load_in_app():
    header = ['Category', 'Question', 'Pictures', 'Correct Picture', 'Answer Area', 'Explanation', 'Set']
    set_pictures = {}
    for i, values in enumerate(ALL_ROWS):
        q = app_module.parse_row(dict(zip(header, values)), i, build.IMAGE_DIR, set_pictures)
        if q['set']:
            set_pictures.setdefault(q['set'], q['pictures'])


@pytest.mark.parametrize('set_name', [s for s, _, _ in build.SETS])
def test_each_set_has_enough_questions(set_name):
    count = sum(1 for row in ALL_ROWS if row[6] == set_name)
    assert 25 <= count <= 50


def test_existing_rows_untouched():
    owned = {s for s, _, _ in build.SETS}
    with open(build.CSV_PATH, newline='', encoding='utf-8') as f:
        rows = list(csv.reader(f))
    with open(os.path.join(HERE, 'tools', 'pictures', 'testdata', 'original_rows.csv'),
              newline='', encoding='utf-8') as f:
        original = list(csv.reader(f))
    assert [r[:7] for r in rows if r[6] not in owned] == original


def test_memorise_column():
    with open(build.CSV_PATH, newline='', encoding='utf-8') as f:
        header, *rows = list(csv.reader(f))
    assert header[-1] == 'Memorise'
    seconds = dict(build.MEMORISE, Clock=5)
    for r in rows:
        assert len(r) == len(header)
        has_area = bool(r[4].strip())
        expected = str(seconds[r[6]]) if has_area and r[6] in seconds else ''
        assert r[7] == expected, r[1]
    assert build.MEMORISE == {'Keyboard': 10, 'Periodic Table': 10, 'Keypads': 5,
                              'Darts': 5, 'Chess': 5, 'Compass': 5}


# --- blank copies for memorising -------------------------------------------

MARKED = ['periodic_table', 'keyboard', 'keypads', 'darts', 'chess', 'compass']
IMAGES = os.path.join(HERE, 'static', 'images')


def test_blank_name():
    assert blank_name('a.b.svg') == 'a.b.blank.svg'
    assert blank_name('clock.png') == 'clock.blank.png'


def test_blank_drops_text_only():
    c = Canvas(10, 10)
    c.rect(0, 0, 5, 5)
    c.text(1, 1, 'A')
    picture = c.picture('t.svg', blank=True)
    assert '<text' in picture.svg and '<text' not in picture.blank
    assert '<rect' in picture.blank
    assert c.picture('t.svg').blank is None


@pytest.mark.parametrize('module', MARKED)
def test_marked_pictures_have_blank_copies(module):
    import importlib
    for picture in importlib.import_module('pictures.' + module).pictures():
        assert picture.blank is not None and '<text' not in picture.blank
        ET.fromstring(picture.blank)  # nosec B314
        with open(os.path.join(IMAGES, blank_name(picture.filename)), encoding='utf-8') as f:
            assert f.read() == picture.blank


@pytest.mark.parametrize('module', ['music', 'cricket'])
def test_unmarked_pictures_have_no_blank(module):
    import importlib
    for picture in importlib.import_module('pictures.' + module).pictures():
        assert picture.blank is None
        assert not os.path.exists(os.path.join(IMAGES, blank_name(picture.filename)))


def test_clock_blank_copy():
    with open(os.path.join(IMAGES, 'clock.svg'), encoding='utf-8') as f:
        lines = f.read().splitlines(keepends=True)
    with open(os.path.join(IMAGES, 'clock.blank.svg'), encoding='utf-8') as f:
        blank = f.read()
    assert blank == ''.join(l for l in lines if not l.lstrip().startswith('<text'))
    assert '<text' not in blank


# --- keyboard --------------------------------------------------------------

def keyboard_spots():
    from pictures import keyboard
    (picture,) = keyboard.pictures()
    assert picture.filename == 'keyboard_uk.svg'
    return picture.spots


def centre(box):
    return (box[0] + box[2] / 2, box[1] + box[3] / 2)


def test_keyboard_uk_layout():
    spots = keyboard_spots()
    rows = ['qwertyuiop', 'asdfghjkl', 'zxcvbnm']
    for row in rows:
        xs = [centre(spots[f'key_{k}'][0])[0] for k in row]
        ys = {round(centre(spots[f'key_{k}'][0])[1], 1) for k in row}
        assert xs == sorted(xs) and len(ys) == 1, row
    # ISO: backslash between left Shift and Z, hash beside Enter, L-shaped Enter.
    assert centre(spots['key_lshift'][0])[0] < centre(spots['key_backslash'][0])[0] < centre(spots['key_z'][0])[0]
    assert centre(spots['key_hash'][0])[1] == centre(spots['key_a'][0])[1]
    assert len(spots['key_enter']) == 2
    for name in ['key_f1', 'key_f12', 'key_esc', 'key_space', 'key_altgr', 'key_up', 'key_left']:
        assert name in spots
    assert 'keyboard_uk.svg' in ALL_SVGS


# --- keypads ---------------------------------------------------------------

def test_keypads_phone_and_calculator_rows_run_opposite_ways():
    from pictures import keypads
    phone, calc = keypads.pictures()
    assert (phone.filename, calc.filename) == ('keypad_phone.svg', 'keypad_calculator.svg')
    assert centre(phone.spots['key_1'][0])[1] < centre(phone.spots['key_7'][0])[1]
    assert centre(calc.spots['key_7'][0])[1] < centre(calc.spots['key_1'][0])[1]
    for name in ['key_star', 'key_hash', 'key_0']:
        assert name in phone.spots
    for name in ['key_point', 'key_equals', 'key_plus', 'key_minus', 'key_times', 'key_divide', 'key_clear',
                 'key_percent']:
        assert name in calc.spots


# --- dinner setting ----------------------------------------------------------

def test_dinner_setting_follows_british_order():
    from pictures import dinner
    (p,) = dinner.pictures()
    assert p.filename == 'dinner_setting.svg'
    x = {name: centre(boxes[0])[0] for name, boxes in p.spots.items()}
    y = {name: centre(boxes[0])[1] for name, boxes in p.spots.items()}
    # Outside in, by course: soup, fish, main.
    assert x['fish_fork'] < x['dinner_fork'] < x['dinner_plate'] < x['dinner_knife'] < x['fish_knife'] < x['soup_spoon']
    # Pudding spoon and fork above the plate, spoon furthest from the diner.
    assert y['dessert_spoon'] < y['dessert_fork'] < y['dinner_plate']
    # Bread on the left, drinks on the right.
    assert x['side_plate'] < x['dinner_plate'] < x['water_glass']
    for glass in ['water_glass', 'red_wine_glass', 'white_wine_glass', 'champagne_glass']:
        assert y[glass] < y['dinner_plate'] and x[glass] > x['dinner_plate']
    assert set(p.containers) == {'dinner_plate', 'side_plate'}
    assert {'napkin', 'butter_knife'} <= set(p.spots)


# --- back of a PC --------------------------------------------------------------

def test_pc_back_layout():
    from pictures import pc_back
    (p,) = pc_back.pictures()
    assert p.filename == 'pc_back.svg'
    y = {name: centre(boxes[0])[1] for name, boxes in p.spots.items()}
    # Power supply at the top, motherboard ports in the middle, graphics card below.
    assert y['power_socket'] < y['ethernet'] < y['gpu_hdmi'] < y['slot_covers']
    for name in ['power_switch', 'psu_fan', 'case_fan', 'ps2', 'usb_a', 'usb_c', 'hdmi', 'displayport', 'vga',
                 'audio_green', 'audio_pink', 'audio_blue', 'audio_orange', 'audio_black', 'audio_grey',
                 'gpu_displayport']:
        assert name in p.spots
    assert len(p.spots['usb_a']) >= 2
    assert set(p.containers) == {'power_supply', 'graphics_card'}


# --- periodic table -------------------------------------------------------------

def test_periodic_table_positions():
    import importlib.util
    from pictures import periodic_table
    (p,) = periodic_table.pictures()
    assert p.filename == 'periodic_table.svg'
    spec = importlib.util.spec_from_file_location(
        'elements_dict', os.path.join(os.path.dirname(HERE), 'periodic_name', 'elements_dict.py'))
    elements = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(elements)
    assert [s for s in periodic_table.SYMBOLS] == [e['symbol'] for e in elements.ELEMENTS][:118]
    assert len([n for n in p.spots if n.startswith('el_')]) == 118
    expected = {'H': (1, 1), 'He': (18, 1), 'Li': (1, 2), 'Fe': (8, 4), 'Au': (11, 6), 'Og': (18, 7),
                'Lu': (3, 6), 'Lr': (3, 7), 'La': (4, 9), 'Ce': (5, 9), 'Yb': (17, 9), 'Ac': (4, 10),
                'No': (17, 10), 'Ba': (2, 6), 'Ra': (2, 7), 'Hf': (4, 6), 'Rf': (4, 7)}
    for symbol, place in expected.items():
        assert periodic_table.position(periodic_table.SYMBOLS.index(symbol) + 1) == place, symbol


# --- human body -------------------------------------------------------------------

def test_body_sides():
    """Seen from the front: the person's right is the viewer's left (smaller x)."""
    from pictures import human_body
    (p,) = human_body.pictures()
    assert p.filename == 'human_body.svg'
    x = {name: centre(boxes[0])[0] for name, boxes in p.spots.items()}
    y = {name: centre(boxes[0])[1] for name, boxes in p.spots.items()}
    middle = 50
    assert x['liver'] < middle < x['stomach']
    assert x['spleen'] > middle
    assert middle < x['heart'] < x['spleen']
    assert x['appendix'] < middle and y['appendix'] > y['stomach']
    assert x['gallbladder'] < middle
    assert len(p.spots['kidneys']) == 2 and len(p.spots['lungs']) >= 2
    assert y['brain'] < y['heart'] < y['stomach'] < y['bladder']
    for name in ['skull', 'jaw', 'collarbone', 'breastbone', 'upper_arm', 'elbow', 'wrist', 'thigh', 'knee',
                 'shin', 'ankle', 'pancreas', 'small_intestine', 'large_intestine', 'thyroid']:
        assert name in p.spots


# --- compass rose ----------------------------------------------------------------

def test_compass_points_go_clockwise():
    import math
    from pictures import compass
    (p,) = compass.pictures()
    assert p.filename == 'compass_rose.svg'
    names = ['n', 'nne', 'ne', 'ene', 'e', 'ese', 'se', 'sse', 's', 'ssw', 'sw', 'wsw', 'w', 'wnw', 'nw', 'nnw']
    for i, name in enumerate(names):
        cx, cy = centre(p.spots[f'dir_{name}'][0])
        # Percent units on a square picture: bearing measured clockwise from straight up.
        bearing = math.degrees(math.atan2(cx - 50, 50 - cy)) % 360
        assert abs(bearing - i * 22.5) < 1, name


# --- music -------------------------------------------------------------------------

def test_staves_order():
    from pictures import music
    staves, bar = music.pictures()
    assert (staves.filename, bar.filename) == ('music_staves.svg', 'music_bar.svg')
    y = {name: centre(boxes[0])[1] for name, boxes in staves.spots.items()}
    treble = ['treble_line_e', 'treble_space_f', 'treble_line_g', 'treble_space_a', 'treble_line_b',
              'treble_space_c', 'treble_line_d', 'treble_space_e', 'treble_line_f']
    bass = ['bass_line_g', 'bass_space_a', 'bass_line_b', 'bass_space_c', 'bass_line_d', 'bass_space_e',
            'bass_line_f', 'bass_space_g', 'bass_line_a']
    for names in (treble, bass):
        heights = [y[n] for n in names]
        assert heights == sorted(heights, reverse=True), names   # each one higher up the page
    assert y['treble_line_e'] < y['middle_c'] < y['bass_line_a']
    assert {'treble_clef', 'bass_clef'} <= set(staves.spots)
    for name in ['key_signature', 'time_signature', 'semibreve', 'minim', 'dotted_minim', 'crotchet',
                 'crotchet_rest', 'quavers', 'semiquavers', 'minim_rest', 'barline', 'final_barline']:
        assert name in bar.spots, name


def test_bars_add_up():
    from pictures import music
    assert len(music.BARS) == 4
    for bar in music.BARS:
        assert sum(note[1] for note in bar) == 4


# --- cricket ------------------------------------------------------------------------

def test_cricket_sides():
    """Right-handed batter facing up the picture: off side on the right, leg side on the left."""
    from pictures import cricket
    (p,) = cricket.pictures()
    assert p.filename == 'cricket_field.svg'
    c = {name: centre(boxes[0]) for name, boxes in p.spots.items()}
    bx, by = c['batter']
    for name in ['slips', 'gully', 'point', 'cover', 'extra_cover', 'mid_off', 'silly_mid_off', 'third_man',
                 'deep_cover', 'long_off']:
        assert c[name][0] > bx, name
    for name in ['leg_slip', 'short_leg', 'square_leg', 'midwicket', 'mid_on', 'fine_leg', 'deep_square_leg',
                 'deep_midwicket', 'long_on']:
        assert c[name][0] < bx, name
    for name in ['wicketkeeper', 'slips', 'gully', 'leg_slip', 'third_man', 'fine_leg']:
        assert c[name][1] > by, f'{name} should be behind the batter'
    for name in ['bowler', 'mid_off', 'mid_on', 'long_off', 'long_on', 'cover', 'midwicket']:
        assert c[name][1] < by, f'{name} should be in front of the batter'

    def dist(name):
        return ((c[name][0] - bx) ** 2 + (c[name][1] - by) ** 2) ** 0.5
    for close, deep in [('mid_off', 'long_off'), ('mid_on', 'long_on'), ('square_leg', 'deep_square_leg'),
                        ('cover', 'deep_cover'), ('midwicket', 'deep_midwicket'), ('slips', 'third_man')]:
        assert dist(close) < dist(deep), deep
    assert len(p.spots['slips']) == 3 and len(p.spots['umpire']) == 2


# --- football ------------------------------------------------------------------------

def test_football_scale():
    from pictures import football as f
    (p,) = f.pictures()
    assert p.filename == 'football_pitch.svg'
    width = f.MARGIN * 2 + f.LENGTH * f.SCALE

    def x_px(name, i=0):
        return centre(p.spots[name][i])[0] * width / 100

    spots_x = sorted(x_px('penalty_spot', i) for i in range(2))
    assert abs(spots_x[0] - (f.MARGIN + 11 * f.SCALE)) < 1
    assert abs(spots_x[1] - (f.MARGIN + (f.LENGTH - 11) * f.SCALE)) < 1
    circle = p.spots['centre_circle'][0]
    assert abs(circle[2] * width / 100 - 2 * 9.15 * f.SCALE) < 2
    assert abs(x_px('centre_spot') - width / 2) < 1
    for name, count in [('penalty_area', 2), ('goal_area', 2), ('penalty_arc', 2), ('corner_arc', 4), ('goal', 2),
                        ('touchline', 2), ('halfway_line', 2), ('goal_line', 4)]:
        assert len(p.spots[name]) == count, name


# --- tennis --------------------------------------------------------------------------

def test_tennis_boxes():
    """The near player (bottom) faces up; their right, the deuce court, is on the picture's right."""
    from pictures import tennis
    (p,) = tennis.pictures()
    assert p.filename == 'tennis_court.svg'
    c = {name: centre(boxes[0]) for name, boxes in p.spots.items()}
    net_y = c['net'][1]
    assert c['near_deuce_box'][0] > c['near_ad_box'][0]
    assert c['far_deuce_box'][0] < c['far_ad_box'][0]
    for name in ['near_deuce_box', 'near_ad_box']:
        assert c[name][1] > net_y
    for name in ['far_deuce_box', 'far_ad_box']:
        assert c[name][1] < net_y
    for name, count in [('tramlines', 4), ('baseline', 4), ('service_line', 4), ('the_t', 2), ('centre_mark', 2),
                        ('no_mans_land', 2), ('centre_service_line', 2), ('net_post', 2)]:
        assert len(p.spots[name]) == count, name
    assert 'umpire_chair' in p.spots


# --- snooker -------------------------------------------------------------------------

def test_snooker_spots():
    """Baulk end on the left. Seen from there, the D runs green, brown, yellow from left to right,
    which is top to bottom in the picture."""
    from pictures import snooker
    (p,) = snooker.pictures()
    assert p.filename == 'snooker_table.svg'
    c = {name: centre(boxes[0]) for name, boxes in p.spots.items()}
    assert c['green'][1] < c['brown'][1] < c['yellow'][1]
    assert abs(c['green'][0] - c['brown'][0]) < 0.5 and abs(c['yellow'][0] - c['brown'][0]) < 0.5
    assert abs(c['blue'][0] - 50) < 0.5 and abs(c['blue'][1] - 50) < 0.5
    assert c['blue'][0] < c['pink'][0] < c['reds'][0] < c['black'][0] < c['top_cushion'][0]
    assert c['baulk_cushion'][0] < c['brown'][0] < c['blue'][0]
    assert len(snooker.red_positions()) == 15
    assert len(p.spots['corner_pocket']) == 4 and len(p.spots['middle_pocket']) == 2


# --- darts ----------------------------------------------------------------------------

def test_dartboard_order():
    import math
    from pictures import darts
    (p,) = darts.pictures()
    assert p.filename == 'dartboard.svg'
    order = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]
    assert darts.ORDER == order
    for i, n in enumerate(order):
        for kind in ('number', 'treble', 'double'):
            cx, cy = centre(p.spots[f'{kind}_{n}'][0])
            bearing = math.degrees(math.atan2(cx - 50, 50 - cy)) % 360
            assert abs((bearing - i * 18 + 180) % 360 - 180) < 1, f'{kind}_{n}'
    assert len(p.spots['outer_bull']) == 4 and 'bull' in p.spots


# --- golf -------------------------------------------------------------------------------

def test_golf_layout():
    from pictures import golf
    (p,) = golf.pictures()
    assert p.filename == 'golf_hole.svg'
    c = {name: centre(boxes[0]) for name, boxes in p.spots.items()}
    assert c['tee'][1] > 80 and c['green'][1] < 25
    g_left, g_top, g_w, g_h = p.spots['green'][0]
    fx, fy = c['flag']
    assert g_left < fx < g_left + g_w and g_top < fy < g_top + g_h
    gb_x, gb_y = c['greenside_bunker']
    assert ((gb_x - c['green'][0]) ** 2 + (gb_y - c['green'][1]) ** 2) ** 0.5 < 25
    assert c['green'][1] < c['fairway_bunker'][1] < c['tee'][1]
    for name in ['fairway', 'rough', 'water', 'trees', 'out_of_bounds']:
        assert name in p.spots


# --- rugby ------------------------------------------------------------------------------

def test_rugby_scale():
    """Union pitch, try lines 100 m apart: 22s at 22 m, dashed 10 m lines at 40 m, halfway at 50 m."""
    from pictures import rugby
    (p,) = rugby.pictures()
    assert p.filename == 'rugby_pitch.svg'
    width = 2 * rugby.MARGIN + (rugby.FIELD + 2 * rugby.IN_GOAL) * rugby.SCALE

    def xs(name):
        return sorted(round(centre(b)[0], 1) for b in p.spots[name])

    def at(metres):
        return round((rugby.MARGIN + (rugby.IN_GOAL + metres) * rugby.SCALE) / width * 100, 1)

    assert set(xs('try_line')) == {at(0), at(100)}
    assert xs('twenty_two') == [at(22), at(78)]
    assert xs('ten_metre_line') == [at(40), at(60)]
    assert set(xs('halfway_line')) == {at(50)}
    assert xs('five_metre_line') == [at(5), at(95)]
    assert set(xs('goal_posts')) == {at(0), at(100)}
    assert xs('in_goal')[0] < at(0) and xs('in_goal')[1] > at(100)


# --- basketball -------------------------------------------------------------------------

def test_basketball_scale():
    """FIBA court: free-throw line 5.8 m from the baseline, three-point arc 6.75 m from the basket."""
    from pictures import basketball as b
    (p,) = b.pictures()
    assert p.filename == 'basketball_court.svg'
    width = 2 * b.MARGIN + b.LENGTH * b.SCALE

    def at(metres):
        return round((b.MARGIN + metres * b.SCALE) / width * 100, 1)

    def xs(name):
        return sorted(round(centre(box)[0], 1) for box in p.spots[name])

    assert xs('free_throw_line') == [at(5.8), at(b.LENGTH - 5.8)]
    tops = [box for box in p.spots['three_point_line'] if abs(centre(box)[1] - 50) < 0.5]
    assert sorted(round(centre(box)[0], 1) for box in tops) == [at(b.BASKET + 6.75), at(b.LENGTH - b.BASKET - 6.75)]
    assert xs('basket') == [at(b.BASKET), at(b.LENGTH - b.BASKET)]
    assert set(xs('halfway_line')) == {at(b.LENGTH / 2)}
    assert len(p.spots['three_point_line']) == 10 and len(p.spots['elbow']) == 4


# --- baseball ---------------------------------------------------------------------------

def test_baseball_diamond():
    """Seen from behind home plate: first base on the right, third on the left, second at the top.
    The mound is between home and second, and fielders stand off their bases."""
    from pictures import baseball
    (p,) = baseball.pictures()
    assert p.filename == 'baseball_diamond.svg'
    c = {name: centre(boxes[0]) for name, boxes in p.spots.items()}
    home, first, second, third = c['home_plate'], c['first_base'], c['second_base'], c['third_base']
    assert third[0] < home[0] < first[0]
    assert abs(first[1] - third[1]) < 0.5 and abs(second[0] - home[0]) < 0.5
    assert second[1] < first[1] < home[1]
    mound = c['pitchers_mound']
    assert abs(mound[0] - home[0]) < 0.5 and second[1] < mound[1] < home[1]
    assert baseball.SCORER == {1: 'pitchers_mound', 2: 'catcher', 3: 'first_baseman', 4: 'second_baseman',
                               5: 'third_baseman', 6: 'shortstop', 7: 'left_fielder', 8: 'centre_fielder',
                               9: 'right_fielder'}
    bases = [p.spots[n][0] for n in ('home_plate', 'first_base', 'second_base', 'third_base')]
    for number in range(2, 10):
        x, y = c[baseball.SCORER[number]]
        for left, top, w, h in bases:
            assert not (left <= x <= left + w and top <= y <= top + h), baseball.SCORER[number]
    assert c['third_baseman'][0] < c['shortstop'][0] < second[0] < c['second_baseman'][0] < c['first_baseman'][0]
    assert c['left_fielder'][0] < c['centre_fielder'][0] < c['right_fielder'][0]
    assert c['catcher'][1] > home[1]


# --- chess ------------------------------------------------------------------------------

def test_chessboard_start():
    """White at the bottom: a1 bottom-left and dark, h1 light ("light on the right"),
    queens on their own colour, kings on the e-file."""
    from pictures import chess
    (p,) = chess.pictures()
    assert p.filename == 'chessboard.svg'
    assert len(p.spots) == 64
    c = {name: centre(boxes[0]) for name, boxes in p.spots.items()}
    assert c['sq_a1'][0] < c['sq_h1'][0] and c['sq_a8'][1] < c['sq_a1'][1]
    assert c['sq_a1'][0] < 15 and c['sq_a1'][1] > 85
    assert chess.is_dark('a1') and not chess.is_dark('h1') and chess.is_dark('h8')
    assert chess.START['d1'] == 'Q' and not chess.is_dark('d1')
    assert chess.START['d8'] == 'q' and chess.is_dark('d8')
    assert chess.START['e1'] == 'K' and chess.START['e8'] == 'k'
    assert ''.join(chess.START[f + '1'] for f in 'abcdefgh') == 'RNBQKBNR'
    assert all(chess.START[f + '2'] == 'P' and chess.START[f + '7'] == 'p' for f in 'abcdefgh')
    assert len(chess.START) == 32
