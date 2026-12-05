# Point It Out: more starter pictures (batch 1, everyday objects)

## Why

Point It Out ships with 6 sets of hand-drawn starter pictures (about 210
questions). The aim is to make the public app much fuller for other people: a
large selection of copyright-free pictures, each with a full set of questions.
The whole programme is roughly 20 pictures and 500+ questions, done in batches,
each batch playable on its own. This document covers how all batches are built
and the contents of batch 1.

## Goals

- Every new picture is drawn from scratch for this app (no downloaded images), so
  it is safe to share publicly.
- Each picture gets about 25-30 questions in the existing style: a mix of plain
  "point to X" and lateral-thinking questions, each with a short explanation.
- Answer areas are exact and checked by tests, not eyeballed.
- UK conventions throughout: UK keyboard layout, British spelling, British
  table setting.

## Non-goals

- No changes to the game, scoring, editor or CSV format.
- No new runtime dependencies; generators use the Python standard library only.
- Existing starter pictures and their questions are not redrawn or rewritten.

## Anti-goals

- Anything that copies a real product, brand, logo or named venue (no
  manufacturer markings on the PC, no branded keyboard, no named stadium later).
- Pictures with labels that give the answer away (the dinner setting and PC ports
  are unlabelled; the keyboard and keypads show their legends, because that is
  what those objects look like).
- Questions whose "fact" is wrong or disputed; when in doubt, leave it out.

## Approaches considered

1. **Generator script per picture that also records answer areas (chosen).** Each
   picture is drawn by Python code that also names every spot ("key_G",
   "fish_knife") with its exact box. Questions refer to spots by name. Slower to
   set up, but reliable across hundreds of questions and testable.
2. Hand-drawn SVGs with boxes marked in the question maker: how the current sets
   were made. Fast per picture, but boxes drift and can't be checked.
3. Public-domain images: faster for complex subjects, but licences vary, styles
   clash, and one mistake matters in a public app.

The user picked option 1 and asked to start with everyday objects.

## How it works

- `point_it_out/tools/pictures/` holds one module per picture. Each exposes a
  function returning `(svg_text, spots)`, where `spots` maps a spot name to one or
  more boxes in percent of the picture (`left, top, width, height`), the same
  units the CSV uses. Several boxes are allowed (e.g. both Shift keys).
- Questions for each picture live beside it in
  `point_it_out/tools/pictures/questions/<set>.csv`, with the usual columns
  except that **Spot** (one or more spot names separated by `;`) replaces Answer
  Area. For multi-picture sets, Pictures and Correct Picture work as today.
- `point_it_out/tools/pictures/build.py` writes the SVGs into
  `point_it_out/static/images/` and writes the generated sets' rows into
  `Point It Out.csv`, translating spot names to boxes. It replaces the rows of the
  sets it owns and leaves every other row exactly as it was (existing rows must
  stay byte-identical). Running it twice changes nothing.
- The generated SVGs and CSV rows are committed, so the app needs nothing new to
  run.

### Tests (added to the existing suite)

- Every spot a question names exists in that picture's spots.
- Every box fits inside the picture and is no larger than needed (a sanity limit
  stops "whole picture" boxes sneaking in by mistake).
- The committed SVGs and CSV rows match what `build.py` produces now (no drift).
- Every generated row loads through the app's own `parse_row`.
- Existing rows of `Point It Out.csv` are unchanged.

## Visual style

Matches the current starter pictures: flat shapes, plain fills, dark slate
strokes (`#2c3e50`), no gradients. Text inside an SVG uses a generic sans-serif
font (pictures are shown as images, so the page's web font doesn't apply).
Pictures must stay readable on a TV across a room: keys and ports drawn large,
sizes chosen so that a correct target is at least about 4% of the picture wide.

## Batch 1: everyday objects

| Set | Picture(s) | Notes |
| --- | --- | --- |
| Keyboard | `keyboard_uk.svg` | UK ISO layout: function row, number row (£ on 3, " on 2), letters, L-shaped Enter, # key, \ beside left Shift, modifiers, space bar, arrow keys. No numeric keypad (keeps keys big enough). |
| Keypads | `keypad_phone.svg`, `keypad_calculator.svg` | Phone (1-2-3 at top, * 0 #) and calculator (7-8-9 at top, operators, =, .). Shown side by side; questions use either picture. |
| Dinner Table | `dinner_setting.svg` | Formal British place setting seen from above: plate, napkin, forks left (outside in by course), knives and soup spoon right with blades facing in, dessert spoon and fork above the plate, bread plate and butter knife top left, glasses top right (water, red, white, champagne). Unlabelled. |
| Back of a PC | `pc_back.svg` | Generic desktop tower from behind, no brand: power socket and switch, power-supply fan, case fan, USB-A, USB-C, HDMI, DisplayPort, VGA, Ethernet, PS/2, colour-coded audio jacks, graphics card outputs, expansion slot covers. Unlabelled. |

About 25-30 questions per set (around 110 in the batch). Example kinds:
"Point to the key you'd press with Shift to type @", "Which letter on the
bottom row is next to the M?", "On which picture is 7 at the top left?", "Which
fork do you use first?", "Where would you plug in a wired internet cable?".

## Later batches (agreed order, each gets its own short design update)

2. Science: periodic table, human body, compass rose, music stave.
3. Sport: cricket field with fielding positions, football pitch, tennis court,
   snooker table, dartboard, golf hole.
4. The rest: rugby pitch, basketball court, baseball diamond, chessboard.

## Builder's calls (made by Claude, open to change)

- No numeric keypad on the keyboard; the phone/calculator set covers keypads.
- Keyboard and keypads carry their legends; dinner setting and PC are unlabelled.
- Clicking a neighbouring key earns the existing "near" half points; that is
  accepted, as it already is for the piano.
- Glasses in the place setting: four (water, red wine, white wine, champagne).

## Batch 2: science (design update)

Built the same way as batch 1 (generator, named spots, ~25-30 questions a set).

| Set | Picture(s) | Notes |
| --- | --- | --- |
| Periodic Table | `periodic_table.svg` | All 118 elements in the standard 18-column layout, with the lanthanides and actinides in two rows below. Each cell shows its symbol and atomic number, coloured by family (as real wall charts are). Spots `el_<symbol>` (e.g. `el_fe`). |
| Human Body | `human_body.svg` | Front view of a figure, simplified organs drawn inside (brain, lungs, heart, liver, gallbladder, stomach, spleen, pancreas, kidneys, large and small intestine, appendix, bladder) plus named places on the outline for bones (skull, jaw, collarbone, breastbone, upper arm, elbow, wrist, thigh, knee, shin, ankle). Unlabelled. Seen from the front, so the person's left is the viewer's right; questions that depend on it say so. |
| Compass | `compass_rose.svg` | A 16-point compass rose. Only N, E, S and W are lettered; the other 12 points are unlabelled. Spots `dir_<point>` (e.g. `dir_nne`). |
| Music | `music_staves.svg`, `music_bar.svg` | Two pictures: a grand staff (treble and bass clefs, middle C on its ledger line) with a spot for every line and space; and four bars in 4/4 with a key signature of one sharp, showing a semibreve, minim, dotted minim, crotchets, quavers, semiquavers and rests. British note names in questions (crotchet, not quarter note), with American names in explanations where helpful. |

Calls for batch 2 (Claude's, open to change): clefs are drawn as paths, not
font characters, because music fonts are missing on many TVs; the body is a
plain diagram, not anatomically exact, and questions only ask where things
roughly are.

## Batch 3: sport (design update)

Same approach as batches 1 and 2. Generic grounds only: no stadium, club, sponsor or brand.

| Set | Picture | Notes |
| --- | --- | --- |
| Cricket | `cricket_field.svg` | Field from above with the pitch, 30-yard circle and boundary. Fielders as plain dots for a right-handed batter (the picture says so in one corner, which gives nothing away). Spots for about 20 fielding positions plus batter, wicketkeeper, bowler, umpires and pitch. The batter faces up the picture, so the off side is on the right. |
| Football | `football_pitch.svg` | Full pitch to scale with every marking: halfway line, centre circle and spot, penalty and goal areas, penalty spots and arcs, corner arcs, goals, touchlines and goal lines. |
| Tennis | `tennis_court.svg` | Full court from above with the net across the middle: baselines, centre marks, service lines, the T, centre service lines, the four service boxes, tramlines, no man's land and the umpire's chair. |
| Snooker | `snooker_table.svg` | Full-size table from above, baulk end on the left: all 22 balls on their spots, the baulk line, the D and the six pockets. |
| Darts | `dartboard.svg` | Standard number order (20 at the top). Doubles and trebles are drawn a little wider than real ones so they can be pointed at; each treble and double has a spot, as do the numbers, the bull and the outer bull. |
| Golf | `golf_hole.svg` | A generic par-4 dogleg from above: tee, fairway, rough, fairway and greenside bunkers, a water hazard, trees, out-of-bounds posts, the green and the flag. |

Calls for batch 3 (Claude's, open to change): fielding positions are for a
right-handed batter; scoring rings on the dartboard are widened for
pointing; the golf hole is invented, not a real course.

## Batch 4: the rest (design update)

| Set | Picture | Notes |
| --- | --- | --- |
| Rugby | `rugby_pitch.svg` | A rugby union pitch to scale: try lines, 22-metre lines, 10-metre lines, halfway line, in-goal areas, dead-ball lines, touchlines and H-shaped posts. |
| Basketball | `basketball_court.svg` | A FIBA court to scale: baskets, keys, free-throw lines and circles, three-point arcs and corners, no-charge semicircles, centre circle, halfway line, baselines and sidelines. |
| Baseball | `baseball_diamond.svg` | A diamond from above: home plate, the three bases, pitcher's mound, batter's boxes, foul lines and poles, dugouts, the fence, and all nine fielders as dots (so their scorer's numbers can be asked). British spelling (centre field). |
| Chess | `chessboard.svg` | The starting position with a-h and 1-8 labels; pieces drawn as simple shapes, not font characters. Every square is a spot (`sq_e4`), so pieces are pointed at by their square. |

## Pop-culture questions (design update)

Each drawn picture also gets 4-8 questions that sound out of place until you spot the film, TV,
music or game reference (for example, Breaking Bad's Br and Ba on the periodic table, or the Konami
Code on the keyboard). They are mixed into the picture's existing set under its usual category, so
the twist isn't given away. A set may now hold up to 40 questions.
