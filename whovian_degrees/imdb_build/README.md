# IMDb map

Builds the shortest-path map that Whovian Degrees reads at start-up (`../imdb_paths.py`).
The "Whovian Degrees IMDb map" GitHub Action runs these monthly; run them by hand only
to test.

IMDb's datasets are "for personal and non-commercial use"
(https://developer.imdb.com/non-commercial-datasets/). If this is used in the app,
the page must credit IMDb, and the data must not be used commercially.

## Run

Needs `numpy`, `scipy` and `pandas` (not app requirements), about 10 GB of memory
for the full data, and the five files from https://datasets.imdbws.com/:
`name.basics`, `title.basics`, `title.principals`, `title.episode`, `title.ratings`
(`.tsv.gz`), saved in their own folder.

```bash
python -I prepare.py DATA_DIR WORK_DIR
```

```bash
python -I build.py WORK_DIR 100 --export WORK_DIR/imdb_map.bin.gz
```

Then point the app at it with `WHOVIAN_IMDB_MAP_FILE=WORK_DIR/imdb_map.bin.gz`.

The number is the minimum IMDb votes a title needs to count. 0 keeps every title,
which lets in junk credits (fan review videos that list William Hartnell as cast).

## Results, 29 December 2026

| Minimum votes | Actors linked to all 14 Doctors | Map file |
|---|---|---|
| 100 (the default) | 571,562 (96% of actors in the map) | 49 MB; about 130 MB of memory in the app |
| 20 | 940,285 (95%) | about 80 MB |
| 0 | about 2.2 million, with junk links | too big for Render's free tier |

A search for all 14 Doctors takes under a millisecond. IMDb lists only the main billed
cast of each title, so some real links are missing.
