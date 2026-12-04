/* Buzzer sounds, made with Web Audio so there are no sound files to load.
   Each id matches one in buzz_rooms.py SOUNDS (test_buzzer.py checks they match).
   Phones only let a page make sound after a tap, so call BuzzerSounds.unlock() from a tap
   or key press before the first sound. */
(function () {
    'use strict';

    var ctx = null;
    var out = null;

    function context() {
        if (!ctx) {
            var AC = window.AudioContext || window.webkitAudioContext;
            if (!AC) return null;
            ctx = new AC();
            var comp = ctx.createDynamicsCompressor();
            out = ctx.createGain();
            out.gain.value = 0.7;
            out.connect(comp);
            comp.connect(ctx.destination);
        }
        return ctx;
    }

    function unlock() {
        var c = context();
        if (!c) return;
        if (c.state !== 'running' && c.resume) c.resume();
        // iOS needs something played inside the tap itself.
        var b = c.createBuffer(1, 1, 22050);
        var s = c.createBufferSource();
        s.buffer = b;
        s.connect(c.destination);
        s.start(0);
    }

    /* One oscillator: wave type, start and end pitch, when (seconds from now), how long,
       how loud, and the shape of its volume ('pluck' fades from the start, 'hold' stays). */
    function tone(t0, o) {
        var osc = ctx.createOscillator();
        var g = ctx.createGain();
        var start = t0 + (o.at || 0);
        var end = start + o.dur;
        var peak = o.gain || 0.4;
        osc.type = o.type || 'sine';
        osc.frequency.setValueAtTime(o.from, start);
        if (o.to && o.to !== o.from) {
            if (o.curve === 'linear') osc.frequency.linearRampToValueAtTime(o.to, end);
            else osc.frequency.exponentialRampToValueAtTime(o.to, end);
        }
        g.gain.setValueAtTime(0.0001, start);
        g.gain.exponentialRampToValueAtTime(peak, start + 0.01);
        if (o.shape === 'pluck') {
            g.gain.exponentialRampToValueAtTime(0.0001, end);
        } else {
            g.gain.setValueAtTime(peak, Math.max(start + 0.01, end - 0.04));
            g.gain.exponentialRampToValueAtTime(0.0001, end);
        }
        var node = osc;
        if (o.lowpass) {
            var f = ctx.createBiquadFilter();
            f.type = 'lowpass';
            f.frequency.value = o.lowpass;
            osc.connect(f);
            node = f;
        }
        if (o.wobble) {
            var lfo = ctx.createOscillator();
            var depth = ctx.createGain();
            lfo.frequency.value = o.wobble;
            depth.gain.value = o.wobbleDepth || 20;
            lfo.connect(depth);
            depth.connect(osc.frequency);
            lfo.start(start);
            lfo.stop(end);
        }
        node.connect(g);
        g.connect(out);
        osc.start(start);
        osc.stop(end + 0.05);
    }

    function repeat(times, gap, fn) {
        for (var i = 0; i < times; i++) fn(i * gap, i);
    }

    var SOUNDS = {
        klaxon: function (t) {
            repeat(4, 0.24, function (at, i) {
                tone(t, { type: 'sawtooth', from: i % 2 ? 330 : 440, dur: 0.2, at: at, gain: 0.3, lowpass: 2500 });
            });
        },
        ding: function (t) {
            tone(t, { from: 1320, dur: 1.4, shape: 'pluck', gain: 0.5 });
            tone(t, { from: 2640, dur: 0.8, shape: 'pluck', gain: 0.15 });
            tone(t, { from: 3960, dur: 0.4, shape: 'pluck', gain: 0.06 });
        },
        laser: function (t) {
            repeat(3, 0.22, function (at) {
                tone(t, { type: 'square', from: 2000, to: 180, dur: 0.2, at: at, gain: 0.2 });
            });
        },
        boing: function (t) {
            tone(t, { from: 110, to: 420, dur: 0.7, gain: 0.55, wobble: 14, wobbleDepth: 35 });
        },
        siren: function (t) {
            tone(t, { type: 'triangle', from: 650, to: 1300, dur: 0.4, curve: 'linear', gain: 0.45 });
            tone(t, { type: 'triangle', from: 1300, to: 650, dur: 0.4, at: 0.4, curve: 'linear', gain: 0.45 });
            tone(t, { type: 'triangle', from: 650, to: 1300, dur: 0.4, at: 0.8, curve: 'linear', gain: 0.45 });
        },
        chime: function (t) {
            [1047, 1319, 1568, 2093].forEach(function (f, i) {
                tone(t, { from: f, dur: 0.9, at: i * 0.11, shape: 'pluck', gain: 0.35 });
            });
        },
        honk: function (t) {
            repeat(2, 0.3, function (at) {
                tone(t, { type: 'sawtooth', from: 220, dur: 0.24, at: at, gain: 0.3, lowpass: 1200 });
                tone(t, { type: 'sawtooth', from: 233, dur: 0.24, at: at, gain: 0.3, lowpass: 1200 });
            });
        },
        blips: function (t) {
            repeat(5, 0.12, function (at) {
                tone(t, { type: 'square', from: 1050, dur: 0.07, at: at, gain: 0.2 });
            });
        },
        whoop: function (t) {
            repeat(2, 0.45, function (at) {
                tone(t, { type: 'triangle', from: 280, to: 1600, dur: 0.38, at: at, gain: 0.5 });
            });
        },
        gong: function (t) {
            [110, 164, 247, 302, 415].forEach(function (f, i) {
                tone(t, { from: f, dur: 2.2 - i * 0.3, shape: 'pluck', gain: 0.4 / (i + 1) + 0.05 });
            });
        },
        fanfare: function (t) {
            var notes = [392, 523, 659, 784];
            notes.forEach(function (f, i) {
                var last = i === notes.length - 1;
                tone(t, { type: 'sawtooth', from: f, dur: last ? 0.6 : 0.13, at: i * 0.14,
                          gain: 0.25, lowpass: 3000 });
            });
        },
        bubble: function (t) {
            [0, 0.1, 0.18, 0.3, 0.37, 0.48].forEach(function (at, i) {
                tone(t, { from: 380 + i * 60, to: 950 + i * 90, dur: 0.07, at: at, gain: 0.45 });
            });
        }
    };

    function play(id) {
        var c = context();
        var fn = SOUNDS[id];
        if (!c || !fn) return;
        if (c.state !== 'running' && c.resume) c.resume();
        fn(c.currentTime + 0.02);
    }

    window.BuzzerSounds = { unlock: unlock, play: play, ids: Object.keys(SOUNDS) };
}());
