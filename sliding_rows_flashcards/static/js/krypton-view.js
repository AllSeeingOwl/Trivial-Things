// The Krypton round as the room sees it: clock, score, last answer and question, then the
// questions played. Used by the TV (remote-tv.js), the board (krypton-board.js) and, for the
// clock only, the phone (host-app.js). ES5 for older smart-TV browsers.
(function () {
    'use strict';

    var ticking = null;

    function el(tag, cls, text) {
        var node = document.createElement(tag);
        if (cls) node.className = cls;
        if (text !== undefined && text !== null) node.textContent = text;
        return node;
    }

    // Text sent as [before, link, after]: the link is lit up.
    function linked(tag, cls, parts) {
        var node = el(tag, cls);
        node.appendChild(document.createTextNode(parts[0]));
        if (parts[1]) node.appendChild(el('mark', 'k-link', parts[1]));
        node.appendChild(document.createTextNode(parts[2]));
        return node;
    }

    function clockText(seconds) {
        var s = Math.ceil(seconds);
        return Math.floor(s / 60) + ':' + (s % 60 < 10 ? '0' : '') + (s % 60);
    }

    // Counts down in node from the time left the server sent. Only one clock runs per page.
    function clock(node, k) {
        if (ticking) clearInterval(ticking);
        ticking = null;
        if (k.phase !== 'playing') return;
        var deadline = Date.now() + k.remaining * 1000;
        function draw() {
            var left = k.paused ? k.remaining : Math.max(0, (deadline - Date.now()) / 1000);
            node.textContent = left > 0 ? clockText(left) : "Time's up";
            node.className = 'k-clock' + (left <= 10 ? ' is-low' : '');
            if (left <= 0 && ticking) {
                clearInterval(ticking);
                ticking = null;
            }
        }
        draw();
        if (!k.paused && k.remaining > 0) ticking = setInterval(draw, 200);
    }

    function verdict(right) {
        return el('span', right ? 'k-verdict qn-correct' : 'k-verdict qn-wrong', right ? '✓ Right' : '✗ Missed');
    }

    function drawPlaying(root, k) {
        var bar = el('div', 'k-bar');
        var time = el('span', 'k-clock');
        time.setAttribute('role', 'timer');
        bar.appendChild(el('span', 'k-score', 'Right: ' + k.score));
        bar.appendChild(time);
        root.appendChild(bar);

        var last = el('p', 'k-last');
        if (k.last) {
            last.appendChild(el('span', 'k-label', 'Last answer '));
            last.appendChild(linked('strong', 'k-last-answer', k.last.answer));
            last.appendChild(verdict(k.last.right));
        }
        root.appendChild(last);
        root.appendChild(k.question ? linked('p', 'k-question', k.question) : el('p', 'k-question k-paused', 'Paused'));
        clock(time, k);
    }

    function drawDone(root, k) {
        clock(null, k);
        root.appendChild(el('p', 'k-final', k.score + ' right'));
        root.appendChild(el('p', 'k-sub', 'out of ' + k.answered + (k.answered === 1 ? ' question' : ' questions')));
        // Long rounds go in two columns so they fit one TV screen.
        var columns = k.played.length > 10 ? 2 : 1;
        var each = Math.ceil(k.played.length / columns);
        var wrap = el('div', 'k-played' + (columns === 2 ? ' is-two' : ''));
        for (var c = 0; c < columns; c++) {
            var list = el('ol', 'k-column');
            list.start = c * each + 1;
            for (var i = c * each; i < Math.min(k.played.length, (c + 1) * each); i++) {
                var row = k.played[i];
                var item = el('li', 'k-row ' + (row.right ? 'is-right' : 'is-missed'));
                item.style.animationDelay = (i * 0.12) + 's';
                item.appendChild(el('span', 'k-num', String(i + 1)));
                item.appendChild(linked('span', 'k-row-q', row.question));
                var answer = linked('strong', 'k-row-a', row.answer);
                item.appendChild(answer);
                item.appendChild(el('span', row.right ? 'k-tick qn-correct' : 'k-tick qn-wrong', row.right ? '✓' : '✗'));
                list.appendChild(item);
            }
            wrap.appendChild(list);
        }
        root.appendChild(wrap);
    }

    window.KryptonView = {
        clock: clock,
        render: function (root, k) {
            root.textContent = '';
            if (k.phase === 'playing') {
                drawPlaying(root, k);
            } else if (k.phase === 'done') {
                drawDone(root, k);
            } else {
                clock(null, k);
                root.appendChild(el('p', 'k-title', 'Krypton round'));
                root.appendChild(el('p', 'k-sub', 'Each answer is hidden in the next question: all of it, one word, or something that sounds like it.'));
                root.appendChild(el('p', 'k-sub', 'Sets remaining: ' + k.stats.remaining + '/' + k.stats.total));
            }
        }
    };
})();
