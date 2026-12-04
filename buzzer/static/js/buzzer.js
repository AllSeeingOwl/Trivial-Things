/* Buzzer page: join or host a game, then follow it live through Server-Sent Events.
   Players get one big button. The server decides who was first; only that phone plays its
   sound. The host sees who buzzed, who was close behind, and resets the buzzers. */
(function () {
    'use strict';

    var SESSION_KEY = 'buzzer-session';
    var sounds = JSON.parse(document.body.getAttribute('data-sounds'));
    var soundById = {};
    sounds.forEach(function (s) { soundById[s.id] = s; });

    var $ = function (id) { return document.getElementById(id); };
    var session = null;  // {code, role: 'host'|'player', token, playerId}
    var me = null;       // {id, name, sound}
    var state = null;
    var events = null;
    var celebratedTurn = 0;
    var pendingTurn = 0;

    // --- small helpers -----------------------------------------------------------------

    function show(view) {
        ['home-view', 'player-view', 'host-view'].forEach(function (id) {
            $(id).hidden = id !== view;
        });
        document.body.classList.toggle('playing', view === 'player-view');
    }

    function say(id, text) { $(id).textContent = text || ''; }

    function save() {
        try {
            if (session) localStorage.setItem(SESSION_KEY, JSON.stringify(session));
            else localStorage.removeItem(SESSION_KEY);
        } catch (e) { /* private mode: the game still works until the page is closed */ }
    }

    function load() {
        try { return JSON.parse(localStorage.getItem(SESSION_KEY) || 'null'); } catch (e) { return null; }
    }

    function api(path, data) {
        return fetch('/api/rooms' + path, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data || {}),
            cache: 'no-store'
        }).then(function (r) {
            return r.json().catch(function () { return {}; }).then(function (body) {
                if (!r.ok) {
                    var err = new Error(body.error || 'Something went wrong. Try again.');
                    err.status = r.status;
                    throw err;
                }
                return body;
            });
        }, function () {
            throw new Error("Can't reach the buzzer server. Check your connection.");
        });
    }

    function playerById(id) {
        if (!state) return null;
        for (var i = 0; i < state.players.length; i++) {
            if (state.players[i].id === id) return state.players[i];
        }
        return null;
    }

    function colourOf(p) { return (p && soundById[p.sound]) ? soundById[p.sound].colour : '#aab3c7'; }

    function seconds(s) { return '+' + s.toFixed(2) + ' s'; }

    // --- following the room ------------------------------------------------------------

    function follow() {
        if (events) events.close();
        events = new EventSource('/api/rooms/' + session.code + '/events');
        events.onmessage = function (e) {
            $('connection').hidden = true;
            render(JSON.parse(e.data));
        };
        events.onerror = function () {
            $('connection').hidden = false;
            if (events.readyState === EventSource.CLOSED) {
                // The server refused the stream: the game may have ended. Check, then retry.
                setTimeout(function () { if (session) resume(); }, 2000);
            }
        };
    }

    function stop(message) {
        if (events) events.close();
        events = null;
        session = null;
        me = null;
        state = null;
        save();
        $('connection').hidden = true;
        show('home-view');
        say('page-message', message);
    }

    function render(next) {
        if (next.ended) {
            stop('The game has ended.');
            return;
        }
        state = next;
        if (session.role === 'host') renderHost();
        else renderPlayer();
    }

    // --- player ------------------------------------------------------------------------

    function renderPlayer() {
        var mine = playerById(me.id);
        if (!mine) {
            stop('The host took you out of the game. Join again with the code if that was a mistake.');
            return;
        }
        me = mine;
        say('player-name', me.name);
        say('player-code', session.code);
        document.body.style.setProperty('--mine', colourOf(me));

        var button = $('buzz');
        var winner = playerById(state.winner);
        var isOut = state.out.indexOf(me.id) !== -1;
        var status;
        button.classList.remove('won', 'lost', 'closed', 'pressed');
        if (state.winner === me.id) {
            button.classList.add('won');
            status = 'You buzzed first!';
            celebrate(state.turn);
        } else if (isOut) {
            button.classList.add('closed');
            status = winner ? "You're out for this question. " + winner.name + ' is answering.'
                            : "You're out for this question.";
        } else if (winner) {
            button.classList.add('lost');
            var late = state.late.filter(function (l) { return l.id === me.id; })[0];
            status = winner.name + ' buzzed first' + (late ? ' (you were ' + late.behind.toFixed(2) + ' s behind)' : '') + '.';
        } else if (!state.open) {
            button.classList.add('closed');
            status = 'Buzzers locked. Wait for the host.';
        } else {
            status = state.out.length ? 'Buzzers open again! Your chance.' : 'Buzzers open!';
            if (pendingTurn === state.turn) button.classList.add('pressed');
        }
        button.setAttribute('aria-disabled', state.open && !isOut ? 'false' : 'true');
        say('buzz-status', status);
        renderSoundList();
    }

    function renderSoundList() {
        var taken = {};
        state.players.forEach(function (p) { if (p.id !== me.id) taken[p.sound] = p.name; });
        var list = $('sound-list');
        list.textContent = '';
        sounds.forEach(function (s) {
            var b = document.createElement('button');
            b.type = 'button';
            b.className = 'sound-choice';
            b.setAttribute('role', 'radio');
            b.setAttribute('aria-checked', s.id === me.sound ? 'true' : 'false');
            b.style.setProperty('--swatch', s.colour);
            b.textContent = s.name;
            if (taken[s.id]) {
                b.disabled = true;
                b.title = taken[s.id] + ' has this one';
                b.setAttribute('aria-label', s.name + ', taken by ' + taken[s.id]);
            }
            b.addEventListener('click', function () { pickSound(s.id); });
            list.appendChild(b);
        });
    }

    function pickSound(id) {
        BuzzerSounds.unlock();
        BuzzerSounds.play(id);
        if (id === me.sound) return;
        say('sound-message', '');
        api('/' + session.code + '/sound', { token: session.token, sound: id }).then(function (r) {
            render(r.state);
        }, function (e) { say('sound-message', e.message); });
    }

    function celebrate(turn) {
        if (celebratedTurn === turn) return;
        celebratedTurn = turn;
        BuzzerSounds.play(me.sound);
        if (navigator.vibrate) navigator.vibrate([120, 60, 120]);
        var flash = $('flash');
        flash.hidden = false;
        flash.classList.remove('on');
        void flash.offsetWidth;  // restart the animation
        flash.classList.add('on');
        setTimeout(function () { flash.hidden = true; }, 1300);
    }

    function buzz() {
        BuzzerSounds.unlock();  // the press itself lets the phone play the sound when we win
        if (!state || !state.open || state.winner || pendingTurn === state.turn) return;
        if (state.out.indexOf(me.id) !== -1) return;
        var turn = state.turn;
        pendingTurn = turn;
        $('buzz').classList.add('pressed');
        api('/' + session.code + '/buzz', { token: session.token }).then(function (r) {
            if (r.result === 'won') celebrate(turn);
            render(r.state);
        }, function (e) {
            pendingTurn = 0;
            say('buzz-status', e.message);
            if (e.status === 404) stop(e.message);
        });
    }

    // Buzz on touch-down, not on release: every millisecond counts. Keyboards and screen
    // readers send a click without a pointerdown, so a click buzzes too (the turn guard
    // stops a double buzz).
    $('buzz').addEventListener('pointerdown', function (e) {
        if (e.button === 0) { e.preventDefault(); buzz(); }
    });
    $('buzz').addEventListener('click', buzz);
    $('buzz').addEventListener('contextmenu', function (e) { e.preventDefault(); });
    document.addEventListener('keydown', function (e) {
        if (session && session.role === 'player' && e.key === ' ' && e.target === document.body) {
            e.preventDefault();
            buzz();
        }
    });

    $('test-sound').addEventListener('click', function () {
        BuzzerSounds.unlock();
        BuzzerSounds.play(me.sound);
    });

    $('leave').addEventListener('click', function () {
        if (!confirm('Leave the game?')) return;
        api('/' + session.code + '/leave', { token: session.token }).then(null, function () {});
        stop('');
    });

    // --- host --------------------------------------------------------------------------

    function renderHost() {
        say('host-code', session.code);
        var link = location.origin + '/?code=' + session.code;
        $('join-link').href = link;
        $('join-link').textContent = link.replace(/^https?:\/\//, '');

        var winner = playerById(state.winner);
        var result = $('result');
        result.classList.toggle('has-winner', !!winner);
        result.style.setProperty('--winner', colourOf(winner));
        var everyoneOut = state.players.length > 0 && state.out.length >= state.players.length;
        if (winner) {
            say('result-main', winner.name + ' buzzed first');
        } else if (everyoneOut) {
            say('result-main', 'No one left. Nobody got it.');
        } else if (state.open) {
            say('result-main', !state.players.length ? 'Waiting for players'
                : state.out.length ? 'Buzzers open again' : 'Buzzers open');
        } else {
            say('result-main', 'Buzzers locked');
        }
        var outNames = state.out.map(function (id) { var p = playerById(id); return p ? p.name : ''; })
            .filter(Boolean);
        say('out-line', outNames.length ? 'Out this question: ' + outNames.join(', ') : '');
        var lateList = $('late-list');
        lateList.textContent = '';
        state.late.forEach(function (l) {
            var p = playerById(l.id);
            if (!p) return;
            var li = document.createElement('li');
            li.textContent = p.name + ' ' + seconds(l.behind);
            lateList.appendChild(li);
        });

        $('lock').disabled = !state.open;
        $('wrong').hidden = !winner;
        $('reset').classList.toggle('right', !!winner);
        say('reset', winner || everyoneOut ? (winner ? 'Right, next question' : 'Next question')
                                           : 'Reset buzzers');

        var list = $('players');
        list.textContent = '';
        state.players.forEach(function (p) {
            var li = document.createElement('li');
            li.className = 'player' + (p.id === state.winner ? ' winner' : '')
                + (state.out.indexOf(p.id) !== -1 ? ' out' : '');
            li.style.setProperty('--swatch', colourOf(p));
            var name = document.createElement('span');
            name.className = 'player-name';
            name.textContent = p.name;
            var sound = document.createElement('span');
            sound.className = 'player-sound';
            sound.textContent = soundById[p.sound] ? soundById[p.sound].name : '';
            var remove = document.createElement('button');
            remove.type = 'button';
            remove.className = 'qn-reset remove';
            remove.textContent = 'Remove';
            remove.setAttribute('aria-label', 'Remove ' + p.name);
            remove.addEventListener('click', function () {
                if (!confirm('Remove ' + p.name + ' from the game?')) return;
                hostAction('remove', { player: p.id });
            });
            li.appendChild(name);
            li.appendChild(sound);
            li.appendChild(remove);
            list.appendChild(li);
        });
        say('player-count', state.players.length ? '(' + state.players.length + ')' : '');
        $('no-players').hidden = state.players.length > 0;
    }

    function hostAction(action, extra) {
        var data = extra || {};
        data.host_token = session.token;
        say('host-message', '');
        return api('/' + session.code + '/' + action, data).then(function (r) {
            render(r.state);
        }, function (e) {
            if (e.status === 404) stop(e.message);
            else say('host-message', e.message);
        });
    }

    $('reset').addEventListener('click', function () { hostAction('reset'); });
    $('lock').addEventListener('click', function () { hostAction('lock'); });
    $('wrong').addEventListener('click', function () { hostAction('reopen'); });
    $('end-game').addEventListener('click', function () {
        if (!confirm('End the game for everyone?')) return;
        hostAction('end').then(function () { stop('You ended the game.'); });
    });

    $('host-start').addEventListener('click', function () {
        say('page-message', '');
        $('host-start').disabled = true;
        api('').then(function (r) {
            session = { code: r.code, role: 'host', token: r.host_token };
            save();
            show('host-view');
            render(r.state);
            follow();
        }, function (e) {
            say('page-message', e.message);
        }).then(function () { $('host-start').disabled = false; });
    });

    // --- joining -----------------------------------------------------------------------

    $('join-form').addEventListener('submit', function (e) {
        e.preventDefault();
        BuzzerSounds.unlock();  // this tap is what lets the phone play the buzzer later
        var code = $('join-code').value.replace(/\s+/g, '').toUpperCase();
        var name = $('join-name').value.trim();
        say('join-message', '');
        say('page-message', '');
        try { localStorage.setItem('buzzer-name', name); } catch (err) { /* fine */ }
        api('/' + code + '/join', { name: name }).then(function (r) {
            session = { code: code, role: 'player', token: r.player.token, playerId: r.player.id };
            me = { id: r.player.id, name: r.player.name, sound: r.player.sound };
            save();
            show('player-view');
            render(r.state);
            follow();
        }, function (err) { say('join-message', err.message); });
    });

    function resume() {
        return api('/' + session.code + '/resume', { token: session.token }).then(function (r) {
            session.role = r.role;
            if (r.role === 'player') me = r.player;
            show(r.role === 'host' ? 'host-view' : 'player-view');
            render(r.state);
            follow();
        }, function (e) {
            if (e.status === 404) stop(e.message);
            else setTimeout(function () { if (session) resume(); }, 3000);
        });
    }

    // --- start -------------------------------------------------------------------------

    var params = new URLSearchParams(location.search);
    if (params.get('code')) $('join-code').value = params.get('code').toUpperCase();
    try { $('join-name').value = localStorage.getItem('buzzer-name') || ''; } catch (e) { /* fine */ }
    if (params.get('code')) $('join-name').focus();

    session = load();
    if (session && (!params.get('code') || params.get('code').toUpperCase() === session.code)) {
        resume();
    } else {
        session = null;
        save();
        show('home-view');
    }
}());
