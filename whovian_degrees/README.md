# Whovian Degrees

A Flask web application that acts as a Doctor Who trivia game, connecting actors to the Doctor through IMDb's cast lists, with an AI as a backup: Google Gemini, Claude (Anthropic), or both, with players choosing which.

## Features

- Challenges users to connect various actors to the Doctor.
- **All Doctors mode**: type in any actor and see whether they can be linked to all 14 Doctors, with the fewest connections found for each (and which Doctors, if any, have no link within six steps).
- Finds the true shortest path in IMDb's cast lists when the IMDb map is loaded (instant, and no AI cost), and asks the AI only for actors or Doctors the map can't link.
- **Choice of AI**: with both a Gemini key and an Anthropic key set, players pick Google Gemini or Claude from a menu. With one key, that one is used and no menu is shown.
- Checks every step against [TMDB](https://www.themoviedb.org/): each step is marked *Checked on TMDB*, *Corrected by TMDB* (they did work together, but in a different title, which is shown instead) or *Not confirmed*.
- Interactive and engaging web interface.

## Requirements

- Python 3.10+
- Flask
- A Gemini API key, an Anthropic API key, or both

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
   To offer Claude as well (or instead), get an Anthropic API key from the Claude Console
   (platform.claude.com → API keys) and set `ANTHROPIC_API_KEY`:
   ```bash
   export ANTHROPIC_API_KEY="your_anthropic_key_here"
   ```
4. Optional but recommended: get a free TMDB key (themoviedb.org → Settings → API) and set `TMDB_API_KEY`.
   Either the v3 "API Key" or the v4 "API Read Access Token" works. Without it, paths are shown unchecked.
   ```bash
   export TMDB_API_KEY="your_tmdb_key_here"
   ```

### The IMDb map

A map of shortest paths, built from [IMDb's non-commercial datasets](https://developer.imdb.com/non-commercial-datasets/),
answers most searches without Gemini. The "Whovian Degrees IMDb map" GitHub Action builds it on the 2nd of each
month and keeps it as an Actions artifact for 90 days (not a public download: IMDb's data is for personal,
non-commercial use). Without it, every search asks Gemini, as before.

- `WHOVIAN_IMDB_MAP_GITHUB_TOKEN`: a fine-grained GitHub token for this repository with only **Actions: read**
  permission. At start-up the app downloads the newest map with it (about 50 MB, a few seconds); searches made
  before it finishes go to Gemini. The map uses about 130 MB of memory.
- `WHOVIAN_IMDB_MAP_REPO`: the repository to take the map from (default `AllSeeingOwl/Trivial-Things`).
- `WHOVIAN_IMDB_MAP_FILE`: read a map file from disk instead, for local testing (see `imdb_build/README.md`).

The server log says whether the map loaded, and for each search how many Doctors it answered and whether Gemini
was asked. IMDb lists only the main billed cast of each title, so some real links are missing; titles with fewer
than 100 IMDb votes are left out, which keeps out junk credits.

### Optional settings

- `GEMINI_MODEL`: the Gemini model to use (default `gemini-3.6-flash`).
- `GEMINI_FALLBACK_MODEL`: when Gemini answers "overloaded" (HTTP 503/429/500), the app retries twice; set this to use a different model on the last retry.
- `GEMINI_THINKING_LEVEL`: `MINIMAL`, `LOW` (default), `MEDIUM` or `HIGH`. Lower is faster.

- `WHOVIAN_AI_PROVIDER`: `gemini` or `claude`, the AI used when a player doesn't choose (default: Gemini if its key is set).
- `CLAUDE_MODEL`: the Claude model to use (default `claude-opus-5-6`, which needs your Anthropic organization on 30-day data retention; set `claude-opus-5-5` if it uses zero data retention). `claude-sonnet-5-6` and `claude-haiku-5-5` cost less.
- `CLAUDE_EFFORT`: how hard Claude thinks: `low`, `medium` (default), `high`, `xhigh` or `max`. Lower is faster and cheaper.

  If Claude's safety checks decline a request, it is re-run on the model Anthropic recommends for that case in the same call (server-side fallback), on the models that support it.

- `WHOVIAN_CACHE_HOURS`: how long finished searches are remembered (default 24). A repeated search, or a One Doctor search for an actor already searched in All Doctors mode, is answered from memory without asking the AI. Each AI's answers are remembered separately. The memory empties when the server restarts.
- `GEMINI_PRICE_INPUT_PER_M` / `GEMINI_PRICE_OUTPUT_PER_M`: US dollars per million tokens (defaults 1.50 and 7.50), used only to estimate cost in the log.

The server log records, for each Gemini or Claude request, how long it took, how many tokens it used (input, answer and "thinking", which is billed as output), its estimated cost, and a running total since the server started.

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
- Each path says whether it came from IMDb's cast lists or was suggested by Gemini or Claude, and which.

## Credits

Information courtesy of IMDb (https://www.imdb.com), from its datasets for personal and non-commercial use.
This product uses the TMDB API but is not endorsed or certified by TMDB. The TMDB logo (`static/img/tmdb-logo.svg`) is TMDB's own, from themoviedb.org/about/logos-attribution.
