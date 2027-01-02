# Where In The World

A Flask web application that presents a geography guessing game based on a CSV file of locations.

## Features

- Reads location data from a CSV file (`Where In The World Is.csv` by default).
- Presents random locations for the user to guess.
- Calculates the score based on the distance between the guessed location and the actual target.
- Interactive map interface (powered by Leaflet/OpenStreetMap).
- Pick a **Map Area** (the whole world, the UK, Europe, the USA, North or South
  America, Africa, Asia, or Australia & Oceania) so you're not searching the
  whole globe. Only questions from that area are asked, the map opens zoomed
  in on it and stays there, and place-name searches only look inside it.
  A question's area comes from its "The Place..." column (e.g. `UK` counts
  for the UK and Europe); if that isn't a country the app knows, its
  coordinates decide. Areas with no questions are greyed out.
- Or pick a **city** to zoom right in: London, New York City, Paris, Tokyo,
  Los Angeles, Washington D.C., Rome, Berlin, Sydney or Hong Kong. A question
  counts for a city when its coordinates are inside it (so a `UK` question in
  Tottenham counts for London), or when its place column names the city.
  To add a city, add an entry to `CITIES` in `where_in_the_world_app.py`.

## Requirements

- Python 3.10+
- Flask

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Ensure your CSV file is in the root directory (or configure the path using the `CSV_FILE` environment variable).

## Running the App

Start the Flask server:
```bash
python3 where_in_the_world_app.py
```

By default, the server runs on port `5004` (configurable via the `PORT` environment variable).

Then open your browser and go to:
[http://127.0.0.1:5004](http://127.0.0.1:5004)

## Usage

- The game will present a location to find.
- Click on the interactive map to make your guess.
- The app will calculate your score based on how close your guess was to the actual location.
- After each guess the map stays up with both pins, next to the answer's
  details: its street address (looked up online), its coordinates, and its
  what3words address, with links to OpenStreetMap and what3words. "Next Round"
  unlocks after 10 seconds so everyone can read it, and the answer stays up
  until it's pressed.
