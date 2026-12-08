// Trivia Maze: the quizmaster's phone remote (/host). Uses remote-host.js.
// Phones run current browsers, so this is modern JS (not held to the smart-TV baseline).
// Team names are typed by people, so every bit of text goes in through textContent.
(function () {
    'use strict';
    const $ = (id) => document.getElementById(id);
    const SVG_NS = 'http://www.w3.org/2000/svg';
    const LETTERS = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H'];
    const MIN_TEAMS = 2;
    const MAX_TEAMS = 8;
    const NAME_LENGTH = 24;
    const DIRECTION_ORDER = ['north', 'west', 'east', 'south'];
    const RUN_OUT = /questions have run out\. Switch to (.+) to keep going\.$/;

    let state = null;
    let switchTo = null;          // bank key offered after a run-out error
    let currentBank = null;       // bank in play, as far as this phone knows (null after a reload)
    let clockBase = null;         // { remaining, at, paused } from the last state
    let ticker = null;

    // --- small helpers ------------------------------------------------------------------

    function el(tag, cls, text) {
        const node = document.createElement(tag);
        if (cls) node.className = cls;
        if (text !== undefined) node.textContent = text;
        return node;
    }

    function teamSpan(team, text) {
        return el('span', `mz-team team-${team.colour}`, text);
    }

    function svg(name, attrs, parent) {
        const node = document.createElementNS(SVG_NS, name);
        for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
        if (parent) parent.appendChild(node);
        return node;
    }

    function checked(name) {
        const input = document.querySelector(`input[name="${name}"]:checked`);
        return input ? input.value : null;
    }

    function showPanel(phase) {
        $('mz-setup').hidden = phase !== 'setup';
        $('mz-play').hidden = phase !== 'playing';
        $('mz-over').hidden = phase !== 'over';
    }

    // --- setup --------------------------------------------------------------------------

    function addTeamRow(name) {
        const list = $('mz-team-list');
        if (list.children.length >= MAX_TEAMS) return;
        const row = el('li', 'mz-team-row');
        const input = el('input');
        input.type = 'text';
        input.maxLength = NAME_LENGTH;
        input.autocomplete = 'off';
        input.className = 'mz-team-name';
        input.value = name || '';
        const remove = el('button', 'qn-reset mz-remove', '✕');
        remove.type = 'button';
        row.append(input, remove);
        list.appendChild(row);
        renumberTeams();
    }

    function renumberTeams() {
        const rows = [...$('mz-team-list').children];
        rows.forEach((row, i) => {
            const input = row.querySelector('input');
            input.setAttribute('aria-label', `Team ${i + 1} name`);
            input.placeholder = `Team ${i + 1}`;
            const remove = row.querySelector('button');
            remove.setAttribute('aria-label', `Remove team ${i + 1}`);
            remove.disabled = rows.length <= MIN_TEAMS;
        });
        $('mz-add-team').disabled = rows.length >= MAX_TEAMS;
    }

    function teamNames() {
        // An empty box plays under its placeholder ("Team 3"), so a quick start needs no typing.
        return [...$('mz-team-list').querySelectorAll('input')]
            .map((input) => input.value.trim() || input.placeholder);
    }

    function renderBanks(s) {
        const box = $('mz-bank-options');
        const current = checked('mz-bank') || 'mcq';
        const keys = Object.keys(s.banks);
        // Rebuild only when the bank list or counts change, so a tap isn't lost mid-render.
        const sig = keys.map((k) => `${k}:${s.banks[k].left}`).join('|');
        if (box.dataset.sig !== sig) {
            box.textContent = '';
            keys.forEach((key) => {
                const label = el('label', 'mz-radio');
                const input = el('input');
                input.type = 'radio';
                input.name = 'mz-bank';
                input.value = key;
                input.checked = key === current;
                label.append(input, ` ${s.banks[key].label} (${s.banks[key].left})`);
                box.appendChild(label);
            });
            if (!checked('mz-bank') && keys.length) box.querySelector('input').checked = true;
            box.dataset.sig = sig;
        }
        updateBankWarning();
    }

    function updateBankWarning() {
        const warn = $('mz-bank-warning');
        const s = state;
        const bank = checked('mz-bank');
        if (!s || !s.banks || !bank || !s.banks[bank]) { warn.hidden = true; return; }
        const needed = s.needed[checked('mz-minutes') || '15'];
        const info = s.banks[bank];
        const otherKey = Object.keys(s.banks).find((k) => k !== bank);
        if (info.left >= needed || !otherKey) { warn.hidden = true; return; }
        warn.textContent = `This game needs about ${needed} questions and ${info.label} has ${info.left}. `
            + `You could use ${s.banks[otherKey].label} instead, or start anyway.`;
        warn.hidden = false;
    }

    // --- the map ------------------------------------------------------------------------

    const UNIT = 100;
    const PAD = 8;

    function drawMap(board, s) {
        const size = s.size;
        const span = size * UNIT;
        board.textContent = '';
        board.setAttribute('viewBox', `${-PAD} ${-PAD} ${span + 2 * PAD} ${span + 2 * PAD}`);
        const doors = new Set(s.doors.map(([a, b]) => (a < b ? `${a}-${b}` : `${b}-${a}`)));
        const open = (a, b) => doors.has(a < b ? `${a}-${b}` : `${b}-${a}`);

        const floor = svg('g', {}, board);
        const walls = svg('g', { class: 'mz-walls' }, board);
        const marks = svg('g', {}, board);

        for (let c = 0; c < size * size; c++) {
            const x = (c % size) * UNIT;
            const y = Math.floor(c / size) * UNIT;
            let cls = 'mz-floor';
            if (c === s.start) cls += ' is-start';
            if (c === s.exit) cls += ' is-exit';
            svg('rect', { x, y, width: UNIT, height: UNIT, class: cls }, floor);
        }
        // Each room draws its top and left walls; the maze edge closes the bottom and right.
        for (let c = 0; c < size * size; c++) {
            const col = c % size;
            const row = Math.floor(c / size);
            const x = col * UNIT;
            const y = row * UNIT;
            if (row === 0 || !open(c, c - size)) svg('line', { x1: x, y1: y, x2: x + UNIT, y2: y, class: 'mz-wall' }, walls);
            if (col === 0 || !open(c, c - 1)) svg('line', { x1: x, y1: y, x2: x, y2: y + UNIT, class: 'mz-wall' }, walls);
        }
        svg('line', { x1: span, y1: 0, x2: span, y2: span, class: 'mz-wall' }, walls);
        svg('line', { x1: 0, y1: span, x2: span, y2: span, class: 'mz-wall' }, walls);

        // The door the open question is for.
        const q = s.question;
        if (q && q.door && s.phase === 'playing') {
            const [from, to] = q.door;
            const cx = (cell) => (cell % size) * UNIT + UNIT / 2;
            const cy = (cell) => Math.floor(cell / size) * UNIT + UNIT / 2;
            let cls = 'mz-door-active';
            if (q.revealed) cls += q.right ? ' is-right' : ' is-wrong';
            svg('line', { x1: cx(from), y1: cy(from), x2: cx(to), y2: cy(to), class: cls }, marks);
        }

        label(marks, size, s.start, 'Start');
        label(marks, size, s.exit, 'Exit');

        const byCell = new Map();
        s.teams.forEach((t, i) => {
            if (!byCell.has(t.cell)) byCell.set(t.cell, []);
            byCell.get(t.cell).push(i);
        });
        for (const [cell, idxs] of byCell) {
            const n = idxs.length;
            const cols = Math.min(n, 3);
            const rows = Math.ceil(n / cols);
            const step = (UNIT - 8) / Math.max(cols, rows);
            const r = Math.max(Math.min(30, step / 2 - 2), 10);
            const left = (cell % size) * UNIT + UNIT / 2 - (cols * step) / 2;
            const top = Math.floor(cell / size) * UNIT + UNIT / 2 - (rows * step) / 2;
            idxs.forEach((idx, k) => {
                const t = s.teams[idx];
                const mx = left + step * (k % cols) + step / 2;
                const my = top + step * Math.floor(k / cols) + step / 2;
                let cls = `mz-marker team-${t.colour}`;
                if (s.phase === 'playing' && idx === s.turn) cls += ' is-turn';
                svg('circle', { cx: mx, cy: my, r, class: cls }, marks);
                const num = svg('text', { x: mx, y: my + r * 0.5, 'font-size': Math.round(r * 1.4),
                    class: 'mz-marker-num', 'text-anchor': 'middle' }, marks);
                num.textContent = String(idx + 1);
            });
        }
    }

    function label(parent, size, cell, text) {
        const node = svg('text', { x: (cell % size) * UNIT + UNIT / 2, y: Math.floor(cell / size) * UNIT + 22,
            class: 'mz-label', 'text-anchor': 'middle' }, parent);
        node.textContent = text;
    }

    // --- the clock ----------------------------------------------------------------------

    function fmt(seconds) {
        const s = Math.max(0, Math.ceil(seconds));
        return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
    }

    function tick() {
        if (!clockBase) return;
        let left = clockBase.remaining;
        if (!clockBase.paused) left -= (Date.now() - clockBase.at) / 1000;
        $('mz-clock').textContent = fmt(left);
        const up = clockBase.timeUp || left <= 0;
        $('mz-timeup').hidden = !up;
        $('mz-end-btn').classList.toggle('is-emphasis', up);
        $('mz-clock').classList.toggle('is-up', up);
    }

    function renderClock(s) {
        const c = s.clock;
        // The clock only counts while a game is under way; once it's over it is ignored.
        if (!c || s.phase !== 'playing') {
            clockBase = null;
            if (ticker) { clearInterval(ticker); ticker = null; }
            return;
        }
        clockBase = { remaining: c.remaining, at: Date.now(), paused: c.paused, timeUp: c.time_up };
        $('mz-pause-btn').textContent = c.paused ? 'Resume' : 'Pause';
        $('mz-pause-btn').classList.toggle('qn-go', c.paused);
        $('mz-pause-btn').classList.toggle('qn-skip', !c.paused);
        $('mz-clock').classList.toggle('is-paused', c.paused);
        tick();
        if (!ticker) ticker = setInterval(tick, 250);
    }

    // --- playing ------------------------------------------------------------------------

    function renderPlay(s) {
        const team = s.teams[s.turn];
        const turn = $('mz-turn');
        turn.textContent = '';
        turn.append('Turn: ', teamSpan(team, `${s.turn + 1}. ${team.name}`));
        drawMap($('mz-map'), s);

        // Doors.
        const doors = $('mz-doors');
        doors.textContent = '';
        const options = [...s.options].sort(
            (a, b) => DIRECTION_ORDER.indexOf(a.direction) - DIRECTION_ORDER.indexOf(b.direction));
        options.forEach((o) => {
            const b = el('button', `qn-go mz-door mz-door-${o.direction}`, `Go ${o.direction}`);
            b.type = 'button';
            b.dataset.to = String(o.to);
            doors.appendChild(b);
        });
        $('mz-doors-card').hidden = options.length === 0;

        // The question.
        const q = s.question;
        $('mz-q-card').hidden = !q;
        if (q) renderQuestion(q);

        // Run-out: offer the other bank until it's taken up or a question opens.
        if (q || switchTo === currentBank) switchTo = null;
        $('mz-switch-card').hidden = !switchTo;
        if (switchTo && s.banks[switchTo]) $('mz-switch-btn').textContent = `Switch to ${s.banks[switchTo].label}`;

        $('mz-undo-btn').disabled = !s.can_undo;
    }

    function renderQuestion(q) {
        $('mz-q-text').textContent = q.text;
        $('mz-q-answer').textContent = q.answer;
        const mcq = Array.isArray(q.choices);
        $('mz-choices-label').hidden = !mcq;
        $('mz-choices').hidden = !mcq;
        $('mz-judge').hidden = mcq;

        const box = $('mz-choices');
        box.textContent = '';
        if (mcq) {
            q.choices.forEach((choice, i) => {
                const ok = i === q.correct;
                const b = el('button', 'mz-choice', `${LETTERS[i] || i + 1}. ${choice}${ok ? ' ✓' : ''}`);
                b.type = 'button';
                if (i === q.picked) b.classList.add('is-picked');
                if (ok) b.classList.add('is-correct');
                b.disabled = q.revealed;
                b.dataset.choice = String(i);
                b.setAttribute('aria-pressed', i === q.picked ? 'true' : 'false');
                b.setAttribute('aria-label', `${LETTERS[i] || i + 1}, ${choice}${ok ? ', the right answer' : ''}`);
                box.appendChild(b);
            });
        } else {
            for (const [id, val] of [['mz-right-btn', true], ['mz-wrong-btn', false]]) {
                const b = $(id);
                b.setAttribute('aria-pressed', q.judged === val ? 'true' : 'false');
                b.classList.toggle('is-on', q.judged === val);
                b.disabled = q.revealed;
            }
        }

        const marked = mcq ? q.picked !== null && q.picked !== undefined : q.judged !== null && q.judged !== undefined;
        let tv;
        if (q.revealed) {
            tv = q.right ? 'The TV shows: correct! The team moves through the door.'
                : 'The TV shows: not this time, with the answer.';
        } else if (mcq) {
            tv = marked ? `The TV shows answer ${LETTERS[q.picked]} locked in. The right answer is hidden.`
                : 'The TV shows the question and choices. Tap the team’s answer, then show it.';
        } else {
            tv = marked ? `Marked ${q.judged ? 'right' : 'wrong'}. The TV still hides the answer.`
                : 'The TV shows the question. Mark the answer right or wrong, then show it.';
        }
        $('mz-tv-state').textContent = tv;

        const reveal = $('mz-reveal-btn');
        reveal.hidden = q.revealed;
        reveal.disabled = !marked;
        $('mz-next-btn').hidden = !q.revealed;
    }

    // --- over ---------------------------------------------------------------------------

    function renderOver(s) {
        const winner = s.winner !== null && s.winner !== undefined ? s.teams[s.winner] : null;
        const line = $('mz-winner');
        line.textContent = '';
        if (winner) line.append(teamSpan(winner, winner.name), ' escaped the maze!');
        else line.textContent = 'Nobody reached the exit. Closest to it:';
        const list = $('mz-standings');
        list.textContent = '';
        (s.standings || []).forEach((row) => {
            const item = el('li', `team-${row.colour}${row.escaped ? ' is-winner' : ''}`);
            const where = row.escaped ? 'escaped!'
                : `${row.doors_left} ${row.doors_left === 1 ? 'door' : 'doors'} from the exit`;
            item.append(teamSpan(row, `${row.place}. ${row.name}`), ` — ${where}`);
            list.appendChild(item);
        });
        $('mz-over-undo-btn').hidden = !s.can_undo;
    }

    // --- render -------------------------------------------------------------------------

    function render(s) {
        state = s;
        showPanel(s.phase);
        renderClock(s);
        if (s.phase === 'setup') {
            switchTo = null;
            if (!$('mz-team-list').children.length) { addTeamRow(); addTeamRow(); }
            renderBanks(s);
        } else if (s.phase === 'playing') {
            renderPlay(s);
        } else {
            switchTo = null;
            renderOver(s);
        }
    }

    // --- events -------------------------------------------------------------------------

    // One action at a time: while one waits for its answer, further taps are ignored (so a
    // double tap can't send a second action or flip an mcq pick back) and the buttons dim.
    let busy = false;

    async function send(action, data) {
        if (busy) return null;
        busy = true;
        $('host-live').classList.add('is-busy');
        $('host-live').setAttribute('aria-busy', 'true');
        let result = null;
        try {
            result = await RemoteHost.act(action, data);
        } finally {
            busy = false;
            $('host-live').classList.remove('is-busy');
            $('host-live').removeAttribute('aria-busy');
        }
        if (result !== null) {
            // host_view doesn't name the bank in play, so it is tracked from what this phone sent.
            if (action === 'start' || action === 'switch_bank') currentBank = data.bank;
            else if (action === 'new_game') currentBank = null;
            // Any action that goes through takes the run-out offer away; a door tap brings it back.
            if (switchTo) { switchTo = null; render(result); }
        } else {
            const msg = $('host-message').textContent;
            const m = RUN_OUT.exec(msg);
            if (m && state) {
                switchTo = Object.keys(state.banks).find((k) => state.banks[k].label === m[1]) || null;
                if (switchTo) {
                    render(state);
                    $('mz-switch-card').scrollIntoView({ block: 'nearest', behavior: 'smooth' });
                }
            } else if (msg) {
                $('host-message').scrollIntoView({ block: 'nearest', behavior: 'smooth' });
            }
        }
        return result;
    }

    $('mz-add-team').addEventListener('click', () => {
        addTeamRow();
        const inputs = $('mz-team-list').querySelectorAll('input');
        inputs[inputs.length - 1].focus();
    });
    $('mz-team-list').addEventListener('click', (e) => {
        const b = e.target.closest('.mz-remove');
        if (!b || $('mz-team-list').children.length <= MIN_TEAMS) return;
        b.closest('li').remove();
        renumberTeams();
    });
    $('mz-setup').addEventListener('change', (e) => {
        if (e.target.name === 'mz-minutes' || e.target.name === 'mz-bank') updateBankWarning();
    });
    $('mz-start-btn').addEventListener('click', () => send('start', {
        teams: teamNames(),
        minutes: parseInt(checked('mz-minutes') || '15', 10),
        bank: checked('mz-bank') || 'mcq',
    }));

    $('mz-doors').addEventListener('click', (e) => {
        const b = e.target.closest('.mz-door');
        if (b) send('choose_door', { to: parseInt(b.dataset.to, 10) });
    });
    $('mz-choices').addEventListener('click', (e) => {
        const b = e.target.closest('.mz-choice');
        if (!b || !state || !state.question) return;
        const choice = parseInt(b.dataset.choice, 10);
        send('pick', { choice: state.question.picked === choice ? null : choice });
    });
    $('mz-right-btn').addEventListener('click', () => send('judge', { right: true }));
    $('mz-wrong-btn').addEventListener('click', () => send('judge', { right: false }));
    $('mz-reveal-btn').addEventListener('click', () => send('reveal'));
    $('mz-next-btn').addEventListener('click', () => send('next_turn'));
    $('mz-switch-btn').addEventListener('click', async () => {
        if (!switchTo) return;
        const bank = switchTo;
        await send('switch_bank', { bank });
    });
    $('mz-pause-btn').addEventListener('click', () => {
        if (state && state.clock) send(state.clock.paused ? 'resume' : 'pause');
    });
    $('mz-undo-btn').addEventListener('click', () => send('undo'));
    $('mz-over-undo-btn').addEventListener('click', () => send('undo'));
    $('mz-end-btn').addEventListener('click', () => {
        if (confirm('End the game now? The TV shows the standings.')) send('end_game');
    });
    $('mz-new-btn').addEventListener('click', () => {
        if (confirm('Start a new game? These standings will be cleared.')) send('new_game');
    });

    RemoteHost.init({ render });
})();
