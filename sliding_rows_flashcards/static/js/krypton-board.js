// The Krypton round on a board with no phone (/krypton). It starts a room of its own when the
// first round starts and plays as that room's host, so the server keeps the clock and score.
(function () {
    const $ = (id) => document.getElementById(id);
    const STORE = 'krypton-board';
    let session = null; // { code, token }
    let current = null; // the last state from the server
    let busy = false;

    function save(s) {
        session = s;
        try {
            if (s) sessionStorage.setItem(STORE, JSON.stringify(s));
            else sessionStorage.removeItem(STORE);
        } catch (e) { /* private mode: a reload starts afresh */ }
    }

    async function request(path, body) {
        let res;
        try {
            res = await fetch(path, {
                method: body ? 'POST' : 'GET',
                cache: 'no-store',
                headers: Object.assign({ 'Content-Type': 'application/json' }, session ? { 'X-Host-Token': session.token } : {}),
                body: body ? JSON.stringify(body) : undefined
            });
        } catch (e) {
            throw new Error("Couldn't reach the server. Try again.");
        }
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
            if (res.status === 404 || res.status === 403) save(null);
            throw new Error(data.error || `Something went wrong (${res.status}).`);
        }
        return data;
    }

    async function connect() {
        const room = await request('/api/rooms', {});
        save({ code: room.code, token: room.token });
        return request(`/api/rooms/${session.code}/actions`, { action: 'mode', mode: 'krypton' });
    }

    async function act(action, data) {
        if (busy) return;
        busy = true;
        $('k-message').textContent = '';
        try {
            if (!session) await connect();
            const state = await request(`/api/rooms/${session.code}/actions`, Object.assign({ action }, data));
            render(state.krypton);
        } catch (err) {
            $('k-message').textContent = err.message;
            if (!session) render(null);
        } finally {
            busy = false;
        }
    }

    function render(k) {
        const phase = k ? k.phase : 'ready';
        const changed = !current || current.phase !== phase;
        current = k || { phase };
        if (k) KryptonView.render($('k-view'), k);
        else $('k-view').textContent = 'Each answer is hidden in the next question: all of it, one word, or something that sounds like it.';
        $('k-setup').hidden = phase !== 'ready';
        $('k-play').hidden = phase !== 'playing';
        $('k-after').hidden = phase !== 'done';
        if (phase === 'playing') {
            $('k-answer').textContent = '';
            $('k-show-btn').disabled = k.paused;
            $('k-right-btn').disabled = k.paused;
            $('k-wrong-btn').disabled = k.paused;
            $('k-undo-btn').disabled = !k.answered;
            $('k-pause-btn').textContent = k.paused ? 'Resume' : 'Pause';
            if (changed) $('k-right-btn').focus();
        } else if (phase === 'done' && changed) {
            $('k-new-btn').focus();
        }
    }

    const mark = (right) => act('k_mark', { index: current.answered, right });
    $('k-start-btn').addEventListener('click', () => {
        act('k_start', { seconds: Number(document.querySelector('input[name="k-seconds"]:checked').value) });
    });
    $('k-right-btn').addEventListener('click', () => mark(true));
    $('k-wrong-btn').addEventListener('click', () => mark(false));
    $('k-show-btn').addEventListener('click', () => { $('k-answer').textContent = current.host.answer; });
    $('k-pause-btn').addEventListener('click', () => act(current.paused ? 'k_resume' : 'k_pause'));
    $('k-undo-btn').addEventListener('click', () => act('k_undo'));
    $('k-undo-end-btn').addEventListener('click', () => act('k_undo'));
    $('k-end-btn').addEventListener('click', () => act('k_end'));
    $('k-new-btn').addEventListener('click', () => act('k_new'));
    $('k-reset-btn').addEventListener('click', () => {
        if (confirm('Reset all Krypton sets? Sets already played can come up again.')) act('k_reset');
    });

    try { session = JSON.parse(sessionStorage.getItem(STORE)); } catch (e) { session = null; }
    render(null);
    if (session) {
        request(`/api/rooms/${session.code}/host`).then((state) => render(state.krypton)).catch(() => {});
    }
})();
