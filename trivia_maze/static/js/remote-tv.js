// Trivia Maze: draws the TV board while it follows the quizmaster's phone (see remote-follow.js).
// ES5 with no newer browser APIs, for older smart-TV browsers (`npm run check:tv`). Team names
// are typed on the phone, so text only ever goes in through textContent. The server sends the
// answer, and the rooms nobody has reached, only once they are meant to be seen.
(function () {
    'use strict';
    if (!window.RemoteFollow) return;

    var SVG_NS = 'http://www.w3.org/2000/svg';
    var LETTERS = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H'];
    var UNIT = 100;        // one room, in SVG units
    var PAD = 10;          // room around the maze for the outer walls
    var GAP_FROM = 30;     // a door is the gap from 30 to 70 along a 100-unit wall
    var GAP_TO = 70;
    var JAMB = 9;          // the short door marks either side of the gap

    function byId(id) { return document.getElementById(id); }

    function svg(name, attrs, parent) {
        var el = document.createElementNS(SVG_NS, name);
        for (var key in attrs) {
            if (attrs.hasOwnProperty(key)) el.setAttribute(key, String(attrs[key]));
        }
        if (parent) parent.appendChild(el);
        return el;
    }

    function teamSpan(team, text) {
        var span = document.createElement('span');
        span.className = 'mz-team team-' + team.colour;
        span.textContent = text;
        return span;
    }

    function setText(el, parts) {
        el.textContent = '';
        for (var i = 0; i < parts.length; i++) {
            el.appendChild(typeof parts[i] === 'string' ? document.createTextNode(parts[i]) : parts[i]);
        }
    }

    // --- the maze ---------------------------------------------------------------------------

    // The four sides of a room: where the wall starts, which way it runs, the way out of the
    // room (the normal), and the neighbouring room (or -1 at the edge of the maze).
    function sides(size, cell) {
        var x = cell % size;
        var y = Math.floor(cell / size);
        var left = x * UNIT;
        var top = y * UNIT;
        return [
            { px: left, py: top, dx: 1, dy: 0, nx: 0, ny: -1, other: y > 0 ? cell - size : -1 },
            { px: left, py: top + UNIT, dx: 1, dy: 0, nx: 0, ny: 1, other: y < size - 1 ? cell + size : -1 },
            { px: left, py: top, dx: 0, dy: 1, nx: -1, ny: 0, other: x > 0 ? cell - 1 : -1 },
            { px: left + UNIT, py: top, dx: 0, dy: 1, nx: 1, ny: 0, other: x < size - 1 ? cell + 1 : -1 }
        ];
    }

    function point(side, along, out) {
        return {
            x: side.px + side.dx * along + side.nx * out,
            y: side.py + side.dy * along + side.ny * out
        };
    }

    function line(parent, a, b, cls) {
        return svg('line', { x1: a.x, y1: a.y, x2: b.x, y2: b.y, 'class': cls }, parent);
    }

    function doorKey(a, b) { return a < b ? a + '-' + b : b + '-' + a; }

    function drawMaze(board, state) {
        var size = state.size;
        var span = size * UNIT;
        board.textContent = '';
        board.setAttribute('viewBox', (-PAD) + ' ' + (-PAD) + ' ' + (span + 2 * PAD) + ' ' + (span + 2 * PAD));

        var shown = {};
        var doors = {};
        var i, c;
        for (i = 0; i < state.cells.length; i++) shown[state.cells[i]] = true;
        for (i = 0; i < state.doors.length; i++) doors[doorKey(state.doors[i][0], state.doors[i][1])] = true;

        var floor = svg('g', {}, board);
        var walls = svg('g', { 'class': 'mz-walls' }, board);
        var highlight = svg('g', {}, board);
        var labels = svg('g', {}, board);
        var markers = svg('g', {}, board);

        // Rooms: floor where a team has been (and the start and exit), dark tiles elsewhere.
        for (c = 0; c < size * size; c++) {
            var x = (c % size) * UNIT;
            var y = Math.floor(c / size) * UNIT;
            if (shown[c]) {
                var cls = 'mz-floor';
                if (c === state.start) cls += ' is-start';
                if (c === state.exit) cls += ' is-exit';
                svg('rect', { x: x, y: y, width: UNIT, height: UNIT, 'class': cls }, floor);
            } else {
                svg('rect', { x: x + 4, y: y + 4, width: UNIT - 8, height: UNIT - 8, rx: 10, ry: 10,
                    'class': 'mz-unknown' }, floor);
                var mark = svg('text', { x: x + UNIT / 2, y: y + UNIT / 2 + 14, 'class': 'mz-unknown-mark',
                    'text-anchor': 'middle' }, floor);
                mark.textContent = '?';
            }
        }

        // Walls of every shown room. A wall shared by two shown rooms is drawn once; a door is
        // a gap with a short mark either side, drawn into each shown room it opens onto, so a
        // door to a hidden room shows as an opening on the shown side only.
        for (c = 0; c < size * size; c++) {
            if (!shown[c]) continue;
            var list = sides(size, c);
            for (i = 0; i < list.length; i++) {
                var side = list[i];
                var other = side.other;
                if (other !== -1 && shown[other] && other < c) continue;
                if (other === -1 || !doors[doorKey(c, other)]) {
                    line(walls, point(side, 0, 0), point(side, UNIT, 0), 'mz-wall');
                    continue;
                }
                line(walls, point(side, 0, 0), point(side, GAP_FROM, 0), 'mz-wall');
                line(walls, point(side, GAP_TO, 0), point(side, UNIT, 0), 'mz-wall');
                line(walls, point(side, GAP_FROM, 0), point(side, GAP_FROM, -JAMB), 'mz-jamb');
                line(walls, point(side, GAP_TO, 0), point(side, GAP_TO, -JAMB), 'mz-jamb');
                if (shown[other]) {
                    line(walls, point(side, GAP_FROM, 0), point(side, GAP_FROM, JAMB), 'mz-jamb');
                    line(walls, point(side, GAP_TO, 0), point(side, GAP_TO, JAMB), 'mz-jamb');
                }
            }
        }

        // The door the current question is for.
        var q = state.question;
        if (q && q.door && state.phase === 'playing') {
            var from = q.door[0];
            var to = q.door[1];
            var fromSides = sides(size, from);
            for (i = 0; i < fromSides.length; i++) {
                if (fromSides[i].other !== to) continue;
                var cls2 = 'mz-door-active';
                if (q.revealed) cls2 += q.right ? ' is-right' : ' is-wrong';
                line(highlight, point(fromSides[i], GAP_FROM + 4, 0), point(fromSides[i], GAP_TO - 4, 0), cls2);
            }
        }

        // Start and exit labels.
        label(labels, size, state.start, 'Start');
        label(labels, size, state.exit, 'Exit');

        // Team markers, side by side where teams share a room.
        var byCell = {};
        var order = [];
        for (i = 0; i < state.teams.length; i++) {
            var t = state.teams[i];
            if (!byCell[t.cell]) { byCell[t.cell] = []; order.push(t.cell); }
            byCell[t.cell].push(i);
        }
        for (i = 0; i < order.length; i++) {
            drawMarkers(markers, size, order[i], byCell[order[i]], state);
        }
    }

    function label(parent, size, cell, text) {
        var x = (cell % size) * UNIT;
        var y = Math.floor(cell / size) * UNIT;
        var el = svg('text', { x: x + UNIT / 2, y: y + 40, 'class': 'mz-label', 'text-anchor': 'middle' }, parent);
        el.textContent = text;
    }

    function drawMarkers(parent, size, cell, teamIndexes, state) {
        var n = teamIndexes.length;
        var cols = Math.min(n, 4);
        var rows = Math.ceil(n / cols);
        var labelled = cell === state.start || cell === state.exit;
        var top = labelled ? 42 : 8;
        var height = UNIT - 6 - top;
        var stepX = (UNIT - 4) / cols;
        var stepY = height / rows;
        var r = Math.max(Math.min(24, stepX / 2 - 1, stepY / 2 - 1), 6);
        var left = (cell % size) * UNIT + 2;
        var y0 = Math.floor(cell / size) * UNIT + top;
        for (var k = 0; k < n; k++) {
            var idx = teamIndexes[k];
            var team = state.teams[idx];
            var row = Math.floor(k / cols);
            var inRow = row === rows - 1 ? n - row * cols : cols;
            var offset = (cols - inRow) * stepX / 2;   // centre a short last row
            var cls = 'mz-marker team-' + team.colour;
            if (state.phase === 'playing' && idx === state.turn) cls += ' is-turn';
            var cx = left + offset + stepX * (k % cols) + stepX / 2;
            var cy = y0 + stepY * row + stepY / 2;
            svg('circle', { cx: cx, cy: cy, r: r, 'class': cls }, parent);
            // The team's number, so teams aren't told apart by colour alone.
            var num = svg('text', { x: cx, y: cy + r * 0.5, 'font-size': Math.round(r * 1.45),
                'class': 'mz-marker-num', 'text-anchor': 'middle' }, parent);
            num.textContent = String(idx + 1);
        }
    }

    // --- the side panel ---------------------------------------------------------------------

    function showQuestion(state) {
        var q = state.question;
        var box = byId('mz-question');
        var list = byId('mz-choices');
        var result = byId('mz-result');
        var team = state.turn !== null && state.turn !== undefined ? state.teams[state.turn] : null;
        list.textContent = '';
        result.className = 'mz-result';

        if (!q) {
            box.hidden = true;
            if (team) result.textContent = 'Choosing a door.';
            else result.textContent = '';
            return;
        }
        box.hidden = false;
        byId('mz-question-text').textContent = q.text;

        var choices = q.choices || [];
        list.hidden = choices.length === 0;
        for (var i = 0; i < choices.length; i++) {
            var item = document.createElement('li');
            var cls = 'mz-choice';
            var mark = '';
            if (q.picked === i) cls += ' is-picked';
            if (q.revealed && choices[i] === q.answer) cls += ' is-correct';
            if (q.revealed && q.picked === i) {
                if (!q.right) cls += ' is-wrong';
                mark = q.right ? ' \u2713' : ' \u2717';
            }
            item.className = cls;
            var letter = document.createElement('span');
            letter.className = 'mz-letter';
            letter.textContent = LETTERS[i] || String(i + 1);
            item.appendChild(letter);
            var words = document.createElement('span');
            words.className = 'mz-choice-text';
            words.textContent = choices[i] + mark;
            item.appendChild(words);
            list.appendChild(item);
        }

        if (q.revealed) {
            if (q.right) {
                result.className = 'mz-result is-right';
                result.textContent = '\u2713 Correct! Through the door.';
            } else {
                result.className = 'mz-result is-wrong';
                result.textContent = '\u2717 Not this time. The answer was ' + q.answer + '.';
            }
        } else if (q.choices) {
            result.textContent = q.picked === null || q.picked === undefined
                ? 'Waiting for an answer'
                : 'Answer ' + (LETTERS[q.picked] || q.picked + 1) + ' is locked in';
        } else {
            result.textContent = 'Say your answer to the quizmaster.';
        }
    }

    function showTeams(state) {
        var list = byId('mz-teams');
        list.textContent = '';
        list.hidden = state.phase !== 'playing';
        for (var i = 0; i < state.teams.length; i++) {
            var item = document.createElement('li');
            item.className = 'team-' + state.teams[i].colour + (i === state.turn ? ' is-turn' : '');
            var dot = document.createElement('span');
            dot.className = 'mz-dot';
            dot.textContent = String(i + 1);
            item.appendChild(dot);
            item.appendChild(document.createTextNode(state.teams[i].name));
            list.appendChild(item);
        }
    }

    function showStandings(state) {
        var list = byId('mz-standings');
        list.textContent = '';
        var rows = state.standings || [];
        list.hidden = state.phase !== 'over';
        for (var i = 0; i < rows.length; i++) {
            var row = rows[i];
            var item = document.createElement('li');
            item.className = 'team-' + row.colour + (row.escaped ? ' is-winner' : '');
            var where = row.escaped ? 'escaped!'
                : row.doors_left + (row.doors_left === 1 ? ' door' : ' doors') + ' from the exit';
            setText(item, [teamSpan(row, row.place + '. ' + row.name), ' \u2014 ' + where]);
            list.appendChild(item);
        }
    }

    function render(state) {
        var view = byId('remote-view');
        var turn = byId('mz-turn');
        if (state.phase === 'setup' || !state.size) {
            view.className = 'remote-view mz-view is-setup';
            turn.textContent = 'Waiting for the quizmaster to set up the game.';
            byId('mz-board').textContent = '';
            byId('mz-question').hidden = true;
            byId('mz-result').textContent = '';
            byId('mz-teams').hidden = true;
            byId('mz-standings').hidden = true;
            return;
        }
        view.className = 'remote-view mz-view is-' + state.phase;
        drawMaze(byId('mz-board'), state);

        if (state.phase === 'over') {
            var winner = state.winner !== null && state.winner !== undefined ? state.teams[state.winner] : null;
            if (winner) setText(turn, [teamSpan(winner, winner.name), ' escaped the maze!']);
            else turn.textContent = 'Game over';
            byId('mz-question').hidden = true;
            byId('mz-result').textContent = '';
        } else {
            var team = state.teams[state.turn];
            setText(turn, ['Your turn: ', teamSpan(team, team.name)]);
            showQuestion(state);
        }
        showTeams(state);
        showStandings(state);
    }

    window.RemoteFollow.start({ render: render });
})();
