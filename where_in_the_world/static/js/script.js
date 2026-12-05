document.addEventListener('DOMContentLoaded', () => {
    // --- Elements ---
    const screens = {
        start: document.getElementById('start-screen'),
        game: document.getElementById('game-screen'),
        end: document.getElementById('end-screen')
    };

    const ui = {
        startBtn: document.getElementById('start-btn'),
        roundSelect: document.getElementById('round-select'),
        regionSelect: document.getElementById('region-select'),
        currentPlace: document.getElementById('current-place'),
        currentPrompt: document.getElementById('current-prompt'),
        locationInput: document.getElementById('location-input'),
        searchBtn: document.getElementById('search-btn'),
        submitGuessBtn: document.getElementById('submit-guess-btn'),
        roundCounter: document.getElementById('round-counter'),
        scoreCounter: document.getElementById('score-counter'),
        resultTitle: document.getElementById('result-title'),
        resultDistance: document.getElementById('result-distance'),
        resultPoints: document.getElementById('result-points'),
        nextRoundBtn: document.getElementById('next-round-btn'),
        mapArea: document.getElementById('map-area'),
        reveal: document.getElementById('reveal'),
        guessInputRow: document.getElementById('guess-input-row'),
        guessControls: document.getElementById('guess-controls'),
        answerName: document.getElementById('answer-name'),
        answerAddress: document.getElementById('answer-address'),
        answerCoords: document.getElementById('answer-coords'),
        answerW3wLabel: document.getElementById('answer-w3w-label'),
        answerW3w: document.getElementById('answer-w3w'),
        answerOsmLink: document.getElementById('answer-osm-link'),
        zoomAnswerBtn: document.getElementById('zoom-answer-btn'),
        finalScore: document.getElementById('final-score'),
        playAgainBtn: document.getElementById('play-again-btn')
    };

    // --- State ---
    let state = {
        questions: [],
        currentQuestionIndex: 0,
        score: 0,
        totalRounds: 5,
        map: null,
        guessMarker: null,
        targetMarker: null,
        polyline: null,
        currentGuessLat: null,
        currentGuessLng: null,
        region: null, // The chosen map area: { id, name, bounds, limits, countryCodes }
        searchCache: new Map(), // ⚡ Bolt Optimization: Cache external rate-limited API calls
        addressCache: new Map(),
        answer: null, // { lat, lng } of the answer being shown
        countdownTimer: null
    };

    // --- Map Initialization ---
    function initMap() {
        if (!state.map) {
            state.map = L.map('map').setView([20, 0], 2);
            // We use standard OSM tiles. When offline, this will naturally fail,
            // but the map functionality (clicking to place markers) will still work on the gray background.
            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                maxZoom: 19,
                attribution: '© OpenStreetMap contributors'
            }).addTo(state.map);

            state.map.on('click', function(e) {
                if (state.answer) return; // The answer is showing; guessing is over.
                placeGuessMarker(e.latlng.lat, e.latlng.lng);
            });
        }
    }

    // --- Map Area (region) ---
    function readRegion() {
        const opt = ui.regionSelect && ui.regionSelect.selectedOptions[0];
        if (!opt) return { id: 'world', name: 'The Whole World', bounds: null, limits: null, countryCodes: '' };
        const parseBox = (text) => (text ? L.latLngBounds(JSON.parse(text)) : null);
        return {
            id: opt.value,
            name: opt.textContent.replace(/\s*\(.*\)\s*$/, '').trim(),
            bounds: parseBox(opt.dataset.bounds),
            limits: parseBox(opt.dataset.limits),
            countryCodes: opt.dataset.countryCodes || ''
        };
    }

    // Keep the map on the chosen area: you can't pan or zoom far away from it.
    function applyRegionLimits() {
        const region = state.region;
        state.map.setMinZoom(0);
        state.map.setMaxBounds(null);
        if (!region || !region.limits) return;
        const padded = region.limits.pad(0.15);
        state.map.setMaxBounds(padded);
        state.map.options.maxBoundsViscosity = 0.8;
        // One zoom level of slack so the whole area always fits on screen.
        state.map.setMinZoom(Math.max(0, state.map.getBoundsZoom(padded) - 1));
    }

    function resetMapView() {
        if (state.region && state.region.bounds) {
            state.map.fitBounds(state.region.bounds);
        } else {
            state.map.setView([20, 0], 2);
        }
    }

    // --- Inline Feedback Helper ---
    function showFeedback(msg, type = 'error') {
        const fb = document.getElementById('search-feedback');
        if (!fb) return;
        if (!msg) {
            fb.textContent = '';
            fb.className = 'feedback-msg';
        } else {
            fb.textContent = msg;
            fb.className = `feedback-msg ${type}`;
        }
    }

    // --- Parsing and Input Handling ---
    function parseDMS(input) {
        // Simple regex for degrees, minutes, seconds (rudimentary)
        const regex = /(\d+)[°\s](\d+)['\s]?(\d+(?:\.\d+)?)?["\s]?([NSEW])/ig;
        let match;
        let coords = { lat: null, lng: null };

        while ((match = regex.exec(input)) !== null) {
            let deg = parseFloat(match[1]);
            let min = parseFloat(match[2]) / 60;
            let sec = match[3] ? parseFloat(match[3]) / 3600 : 0;
            let dir = match[4].toUpperCase();

            let val = deg + min + sec;
            if (dir === 'S' || dir === 'W') {
                val = -val;
            }

            if (dir === 'N' || dir === 'S') {
                coords.lat = val;
            } else {
                coords.lng = val;
            }
        }

        if (coords.lat !== null && coords.lng !== null) {
            return [coords.lat, coords.lng];
        }
        return null;
    }

    function notFoundMessage() {
        const region = state.region;
        if (region && region.bounds) {
            return `Could not find that in ${region.name}. Try a different format or name.`;
        }
        return 'Could not find location. Try a different format or name.';
    }

    async function handleSearch() {
        const query = ui.locationInput.value.trim();
        if (!query) return;

        showFeedback(null);
        ui.searchBtn.disabled = true;
        ui.searchBtn.setAttribute('aria-busy', 'true');
        ui.searchBtn.textContent = 'Searching...';

        try {
            // 1. Check if it's decimal lat,lng
            const decMatch = query.match(/(-?\d+\.\d+),\s*(-?\d+\.\d+)/);
            if (decMatch) {
                placeGuessMarker(parseFloat(decMatch[1]), parseFloat(decMatch[2]), true);
                return;
            }

            // 2. Check if it's Plus Code
            if (OpenLocationCode && OpenLocationCode.isValid(query) && OpenLocationCode.isFull(query)) {
                const codeArea = OpenLocationCode.decode(query);
                placeGuessMarker(codeArea.latitudeCenter, codeArea.longitudeCenter, true);
                return;
            }

            // 3. Check if it's Geohash (simple alpha-numeric check, usually 1-12 chars)
            if (/^[0123456789bcdefghjkmnpqrstuvwxyz]{4,12}$/.test(query)) {
                if (window.geohash) {
                    const decoded = geohash.decode(query.toLowerCase());
                    placeGuessMarker(decoded.latitude, decoded.longitude, true);
                    return;
                }
            }

            // 4. Try DMS parsing
            const dmsCoords = parseDMS(query);
            if (dmsCoords) {
                placeGuessMarker(dmsCoords[0], dmsCoords[1], true);
                return;
            }

            // 5. Fallback to Nominatim API (Place name search)
            if (!navigator.onLine) {
                showFeedback('You appear to be offline. Place name search requires an internet connection.', 'error');
                return;
            }

            // ⚡ Bolt Optimization: Caching External API Responses
            // Check cache before fetching to prevent rate limiting and reduce UI latency on repeated queries.
            const region = state.region;
            const cacheKey = `${region ? region.id : 'world'}|${query}`;
            if (state.searchCache.has(cacheKey)) {
                const cachedData = state.searchCache.get(cacheKey);
                if (cachedData) {
                    placeGuessMarker(cachedData.lat, cachedData.lon, true);
                } else {
                    showFeedback(notFoundMessage(), 'error');
                }
                return;
            }

            try {
                // Only look for places inside the chosen map area.
                let url = `https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(query)}&format=json&limit=1`;
                if (region && region.countryCodes) {
                    url += `&countrycodes=${encodeURIComponent(region.countryCodes)}`;
                } else if (region && region.limits) {
                    const b = region.limits;
                    url += `&viewbox=${b.getWest()},${b.getNorth()},${b.getEast()},${b.getSouth()}&bounded=1`;
                }
                const response = await fetch(url);
                const data = await response.json();

                if (data && data.length > 0) {
                    const lat = parseFloat(data[0].lat);
                    const lon = parseFloat(data[0].lon);
                    state.searchCache.set(cacheKey, { lat, lon });
                    placeGuessMarker(lat, lon, true);
                } else {
                    state.searchCache.set(cacheKey, null);
                    showFeedback(notFoundMessage(), 'error');
                }
            } catch (fetchError) {
                console.error('Fetch error:', fetchError);
                showFeedback('Could not connect to the search service. Please try again.', 'error');
            }
        } catch (error) {
            console.error('Search error:', error);
            showFeedback('An error occurred while searching. Please try again.', 'error');
        } finally {
            ui.searchBtn.disabled = false;
            ui.searchBtn.setAttribute('aria-busy', 'false');
            ui.searchBtn.textContent = 'Locate';
        }
    }

    function placeGuessMarker(lat, lng, panTo = false) {
        showFeedback(null);
        state.currentGuessLat = lat;
        state.currentGuessLng = lng;

        if (state.guessMarker) {
            state.guessMarker.setLatLng([lat, lng]);
        } else {
            // Use default blue marker for guess
            state.guessMarker = L.marker([lat, lng]).addTo(state.map);
        }

        if (panTo) {
            state.map.setView([lat, lng], 10);
        }

        ui.submitGuessBtn.disabled = false;
    }

    // --- Revealing the answer ---
    // How long the answer stays up before "Next Round" can be pressed, so
    // everyone in the room has time to read it. It then stays until pressed.
    const REVEAL_SECONDS = 10;

    function nextButtonLabel() {
        return state.currentQuestionIndex + 1 >= state.totalRounds ? 'See Final Score' : 'Next Round';
    }

    function startNextCountdown() {
        clearInterval(state.countdownTimer);
        let remaining = REVEAL_SECONDS;
        const label = nextButtonLabel();
        ui.nextRoundBtn.disabled = true;
        ui.nextRoundBtn.textContent = `${label} (${remaining})`;
        ui.nextRoundBtn.setAttribute('aria-label', `${label}, available in ${REVEAL_SECONDS} seconds`);
        state.countdownTimer = setInterval(() => {
            remaining -= 1;
            if (remaining > 0) {
                ui.nextRoundBtn.textContent = `${label} (${remaining})`;
                return;
            }
            clearInterval(state.countdownTimer);
            state.countdownTimer = null;
            ui.nextRoundBtn.disabled = false;
            ui.nextRoundBtn.textContent = label;
            ui.nextRoundBtn.removeAttribute('aria-label');
        }, 1000);
    }

    function formatDecimal(lat, lng) {
        return `${lat.toFixed(6)}, ${lng.toFixed(6)}`;
    }

    // Look up the street address of the answer (needs an internet connection).
    async function lookupAddress(lat, lng) {
        const key = `${lat},${lng}`;
        if (state.addressCache.has(key)) return state.addressCache.get(key);
        if (!navigator.onLine) return null;
        try {
            const response = await fetch(`https://nominatim.openstreetmap.org/reverse?lat=${lat}&lon=${lng}&format=json&zoom=18&addressdetails=1`);
            const data = await response.json();
            const address = (data && data.display_name) || null;
            state.addressCache.set(key, address);
            return address;
        } catch (error) {
            console.error('Address lookup error:', error);
            return null;
        }
    }

    function answerPopup(data) {
        const el = document.createElement('div');
        const name = document.createElement('strong');
        name.textContent = data.prompt || 'The answer';
        el.appendChild(name);
        if (data.place) {
            el.appendChild(document.createElement('br'));
            el.appendChild(document.createTextNode(data.place));
        }
        return el;
    }

    function showReveal(data) {
        const lat = data.target_lat;
        const lng = data.target_lng;
        state.answer = { lat, lng };

        ui.answerName.textContent = data.prompt || '';
        ui.answerCoords.textContent = data.dms
            ? `${formatDecimal(lat, lng)} (${data.dms})`
            : formatDecimal(lat, lng);

        const hasW3w = Boolean(data.what3words);
        ui.answerW3wLabel.hidden = !hasW3w;
        ui.answerW3w.hidden = !hasW3w;
        ui.answerW3w.textContent = '';
        if (hasW3w) {
            const link = document.createElement('a');
            link.href = `https://what3words.com/${encodeURIComponent(data.what3words)}`;
            link.target = '_blank';
            link.rel = 'noopener noreferrer';
            link.textContent = `///${data.what3words}`;
            ui.answerW3w.appendChild(link);
        }
        ui.answerOsmLink.href = `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lng}#map=17/${lat}/${lng}`;

        ui.answerAddress.textContent = 'Looking up the address…';
        const round = state.currentQuestionIndex;
        lookupAddress(lat, lng).then((address) => {
            if (state.currentQuestionIndex !== round) return; // Moved on already.
            ui.answerAddress.textContent = address || 'Not available (needs an internet connection).';
        });

        ui.guessInputRow.hidden = true;
        ui.guessControls.hidden = true;
        ui.mapArea.classList.add('revealing');
        ui.reveal.hidden = false;
        startNextCountdown();

        // The map changed size when the answer panel appeared.
        state.map.invalidateSize();
        state.map.fitBounds(L.latLngBounds(
            [state.currentGuessLat, state.currentGuessLng], [lat, lng]
        ), { padding: [50, 50], maxZoom: 15 });

        const heading = ui.resultTitle;
        heading.setAttribute('tabindex', '-1');
        heading.focus({ preventScroll: true });
        ui.reveal.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    function hideReveal() {
        clearInterval(state.countdownTimer);
        state.countdownTimer = null;
        state.answer = null;
        ui.reveal.hidden = true;
        ui.mapArea.classList.remove('revealing');
        ui.guessInputRow.hidden = false;
        ui.guessControls.hidden = false;
    }

    function zoomToAnswer() {
        if (!state.answer) return;
        state.map.setView([state.answer.lat, state.answer.lng], 16);
        if (state.targetMarker) state.targetMarker.openPopup();
    }

    // --- Game Flow ---
    function showScreen(screenId) {
        Object.values(screens).forEach(s => s.classList.remove('active'));
        const newScreen = screens[screenId];
        newScreen.classList.add('active');

        // Palette: Manage focus for screen reader announcements in SPAs
        const heading = newScreen.querySelector('h1, h2, h3');
        if (heading) {
            heading.setAttribute('tabindex', '-1');
            heading.focus();
        }

        if (screenId === 'game') {
            // Need to invalidate size when map container becomes visible
            setTimeout(() => {
                if(state.map) state.map.invalidateSize();
            }, 10);
        }
    }

    function updateStats() {
        ui.roundCounter.textContent = `Round ${Math.min(state.currentQuestionIndex + 1, state.totalRounds)} / ${state.totalRounds}`;
        ui.scoreCounter.textContent = `Score: ${state.score}`;
    }

    async function startGame() {
        state.totalRounds = parseInt(ui.roundSelect.value);
        state.region = readRegion();
        state.score = 0;
        state.currentQuestionIndex = 0;

        ui.startBtn.disabled = true;
        ui.startBtn.setAttribute('aria-busy', 'true');
        ui.startBtn.textContent = 'Loading...';

        try {
            const response = await fetch(`/api/questions?count=${state.totalRounds}&region=${encodeURIComponent(state.region.id)}`);
            state.questions = await response.json();

            if (!Array.isArray(state.questions) || state.questions.length === 0) {
                showFeedback("Error: No questions loaded from server.", 'error');
                ui.startBtn.disabled = false;
                ui.startBtn.setAttribute('aria-busy', 'false');
                ui.startBtn.textContent = 'Start Game';
                return;
            }

            // A small map area may have fewer places than rounds asked for.
            state.totalRounds = Math.min(state.totalRounds, state.questions.length);

            initMap();
            loadQuestion();
        } catch (error) {
            console.error("Failed to load questions", error);
            showFeedback("Failed to connect to the server.", 'error');
            ui.startBtn.disabled = false;
            ui.startBtn.setAttribute('aria-busy', 'false');
            ui.startBtn.textContent = 'Start Game';
        }
    }

    function loadQuestion() {
        const q = state.questions[state.currentQuestionIndex];
        ui.currentPlace.textContent = q.place;
        ui.currentPrompt.textContent = q.prompt;

        // Reset Map State for new round
        if (state.guessMarker) {
            state.map.removeLayer(state.guessMarker);
            state.guessMarker = null;
        }
        if (state.targetMarker) {
            state.map.removeLayer(state.targetMarker);
            state.targetMarker = null;
        }
        if (state.polyline) {
            state.map.removeLayer(state.polyline);
            state.polyline = null;
        }

        hideReveal();
        showFeedback(null);
        state.currentGuessLat = null;
        state.currentGuessLng = null;
        ui.submitGuessBtn.disabled = true;
        ui.locationInput.value = '';

        updateStats();
        showScreen('game');

        // Zoom to the chosen map area (or the whole world). Done once the map
        // is on screen, so Leaflet knows its real size when it picks the zoom.
        state.map.invalidateSize();
        applyRegionLimits();
        resetMapView();
    }

    async function submitGuess() {
        if (state.currentGuessLat === null || state.currentGuessLng === null) return;

        const q = state.questions[state.currentQuestionIndex];
        ui.submitGuessBtn.disabled = true;
        ui.submitGuessBtn.setAttribute('aria-busy', 'true');
        ui.submitGuessBtn.textContent = 'Submitting...';

        try {
            const response = await fetch('/api/score', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    id: q.id,
                    lat: state.currentGuessLat,
                    lng: state.currentGuessLng
                })
            });

            const data = await response.json();
            if (data.error) {
                showFeedback(data.error, 'error');
                ui.submitGuessBtn.disabled = false;
                ui.submitGuessBtn.setAttribute('aria-busy', 'false');
                ui.submitGuessBtn.textContent = 'Submit Guess';
                return;
            }

            // Draw Target Pin and Line
            const redIcon = new L.Icon({
                iconUrl: '/static/img/marker-icon-red.svg',
                shadowUrl: '/static/vendor/leaflet/images/marker-shadow.png',
                iconSize: [25, 41],
                iconAnchor: [12, 41],
                popupAnchor: [1, -34],
                shadowSize: [41, 41]
            });

            state.targetMarker = L.marker([data.target_lat, data.target_lng], {icon: redIcon})
                .bindPopup(answerPopup(data))
                .addTo(state.map);

            state.polyline = L.polyline([
                [state.currentGuessLat, state.currentGuessLng],
                [data.target_lat, data.target_lng]
            ], {color: 'red', dashArray: '5, 10'}).addTo(state.map);

            // Update Score and Show Result
            state.score += data.score;
            ui.resultDistance.textContent = data.distance_miles.toFixed(2);
            ui.resultPoints.textContent = data.score;

            if (data.score === 10) {
                ui.resultTitle.innerHTML = "Bullseye! <span aria-hidden=\"true\">🎯</span>";
            } else if (data.score === 5) {
                ui.resultTitle.innerHTML = "Very Close! <span aria-hidden=\"true\">🔥</span>";
            } else if (data.score === 2) {
                ui.resultTitle.innerHTML = "Close! <span aria-hidden=\"true\">👏</span>";
            } else {
                ui.resultTitle.innerHTML = "Far Away! <span aria-hidden=\"true\">❄️</span>";
            }

            updateStats();
            ui.submitGuessBtn.setAttribute('aria-busy', 'false');
            ui.submitGuessBtn.textContent = 'Submit Guess';
            // The map stays up with the answer and its details until "Next Round".
            showReveal(data);

        } catch (error) {
            console.error("Submit error:", error);
            showFeedback("Error submitting guess.", 'error');
            ui.submitGuessBtn.disabled = false;
            ui.submitGuessBtn.setAttribute('aria-busy', 'false');
            ui.submitGuessBtn.textContent = 'Submit Guess';
        }
    }

    function nextRound() {
        state.currentQuestionIndex++;
        if (state.currentQuestionIndex >= state.totalRounds) {
            endGame();
        } else {
            loadQuestion();
        }
    }

    function endGame() {
        hideReveal();
        ui.finalScore.textContent = state.score;
        showScreen('end');
    }

    // --- Event Listeners ---
    ui.startBtn.addEventListener('click', startGame);
    ui.searchBtn.addEventListener('click', handleSearch);
    ui.locationInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') handleSearch();
    });
    ui.submitGuessBtn.addEventListener('click', submitGuess);
    ui.nextRoundBtn.addEventListener('click', nextRound);
    ui.zoomAnswerBtn.addEventListener('click', zoomToAnswer);
    ui.playAgainBtn.addEventListener('click', () => {
        ui.startBtn.disabled = false;
        ui.startBtn.textContent = 'Start Game';
        showScreen('start');
    });
});
