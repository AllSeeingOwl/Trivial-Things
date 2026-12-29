# IMDb map (experiment)

Test scripts for answering Whovian Degrees searches from IMDb's free datasets
instead of asking Gemini. Not used by the app yet.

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
python -I build.py WORK_DIR 100 --save WORK_DIR/paths_100.npz
```

The number is the minimum IMDb votes a title needs to count. 0 keeps every title,
which lets in junk credits (fan review videos that list William Hartnell as cast).

## Results, 29 December 2026

| Minimum votes | Actors linked to all 14 Doctors | Saved paths | Memory when loaded |
|---|---|---|---|
| 100 | 571,562 (96% of actors in the map) | 43 MB | about 80 MB |
| 20 | 940,285 (95%) | 73 MB | about 135 MB |
| 0 | about 2.2 million, with junk links | 161 MB | too big for Render's free tier |

A lookup for all 14 Doctors takes about 0.02 ms. IMDb lists only the main billed
cast of each title, so some real links are missing.
