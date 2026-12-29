# Whovian Degrees

A Flask web application that acts as a Doctor Who trivia game, utilizing the Gemini API to connect actors to the Doctor.

## Features

- Challenges users to connect various actors to the Doctor.
- **All Doctors mode**: type in any actor and see whether they can be linked to all 14 Doctors, with the fewest connections found for each (and which Doctors, if any, have no link within six steps).
- Uses the Gemini API to suggest the connections.
- Checks every step against [TMDB](https://www.themoviedb.org/): each step is marked *Checked on TMDB*, *Corrected by TMDB* (they did work together, but in a different title, which is shown instead) or *Not confirmed*.
- Interactive and engaging web interface.

## Requirements

- Python 3.6+
- Flask
- Gemini API Key

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Obtain a Gemini API Key from Google AI Studio.
3. Set the `GEMINI_API_KEY` environment variable:
   ```bash
   export GEMINI_API_KEY="your_api_key_here"
   ```
4. Optional but recommended: get a free TMDB key (themoviedb.org → Settings → API) and set `TMDB_API_KEY`.
   Either the v3 "API Key" or the v4 "API Read Access Token" works. Without it, paths are shown unchecked.
   ```bash
   export TMDB_API_KEY="your_tmdb_key_here"
   ```

### Optional settings

- `GEMINI_MODEL`: the Gemini model to use (default `gemini-3.6-flash`).
- `GEMINI_FALLBACK_MODEL`: when Gemini answers "overloaded" (HTTP 503/429/500), the app retries twice; set this to use a different model on the last retry.
- `GEMINI_THINKING_LEVEL`: `MINIMAL`, `LOW` (default), `MEDIUM` or `HIGH`. Lower is faster.

- `WHOVIAN_CACHE_HOURS`: how long finished searches are remembered (default 24). A repeated search, or a One Doctor search for an actor already searched in All Doctors mode, is answered from memory without asking Gemini. The memory empties when the server restarts.
- `GEMINI_PRICE_INPUT_PER_M` / `GEMINI_PRICE_OUTPUT_PER_M`: US dollars per million tokens (defaults 1.50 and 7.50), used only to estimate cost in the log.

The server log records, for each Gemini request, how long it took, how many tokens it used (input, answer and "thinking", which is billed as output), its estimated cost, and a running total since the server started.

## Running the App

Start the Flask server:
```bash
python3 whovian_degrees_app.py
```

By default, the server runs on port `5005` (configurable via the `PORT` environment variable).

Then open your browser and go to:
[http://127.0.0.1:5005](http://127.0.0.1:5005)

## Usage

- The app will present a challenge to connect an actor to a specific Doctor.
- Enter your guesses and reasoning.
- Switch to **All Doctors** to link one actor to every Doctor at once. The results show how many Doctors they link to, the number of steps to each, and the full path for each Doctor.
- The app will use the Gemini API to evaluate your answer and provide feedback.

## Credits

This product uses the TMDB API but is not endorsed or certified by TMDB. The TMDB logo (`static/img/tmdb-logo.svg`) is TMDB's own, from themoviedb.org/about/logos-attribution.
