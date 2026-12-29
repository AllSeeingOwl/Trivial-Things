"""Stage 1: read IMDb's TSV files once into compact arrays (cache.npz + names).

Usage: python -I prepare.py DATA_DIR OUT_DIR
Keeps films, TV films, series, mini-series, specials and episodes (no adult titles,
no shorts/videos/games), and only actor/actress credits (no 'self', no archive footage).
"""
import os
import pickle  # nosec B403 - only reads the file prepare.py wrote
import sys
import time

import numpy as np
import pandas as pd

DATA, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
KEEP_TYPES = ['movie', 'tvMovie', 'tvSeries', 'tvMiniSeries', 'tvSpecial', 'tvEpisode']
t0 = time.time()


def log(msg):
    print(f"[{time.time() - t0:6.0f}s] {msg}", flush=True)


def ids(series, prefix):
    return series.str.slice(len(prefix)).astype(np.int64)


tb = pd.read_csv(f"{DATA}/title.basics.tsv.gz", sep='\t', quoting=3, na_values='\\N', keep_default_na=False,
                 usecols=['tconst', 'titleType', 'primaryTitle', 'isAdult', 'startYear'],
                 dtype={'tconst': str, 'titleType': str, 'primaryTitle': str, 'isAdult': str, 'startYear': 'Int32'})
tb = tb[tb.titleType.isin(KEEP_TYPES) & (tb.isAdult != '1')]
tb['tid'] = ids(tb.tconst, 'tt')
log(f"titles kept: {len(tb):,}")

rt = pd.read_csv(f"{DATA}/title.ratings.tsv.gz", sep='\t', quoting=3, usecols=['tconst', 'numVotes'],
                 dtype={'tconst': str, 'numVotes': np.int64})
rt['tid'] = ids(rt.tconst, 'tt')
tb = tb.merge(rt[['tid', 'numVotes']], on='tid', how='left')
tb['numVotes'] = tb.numVotes.fillna(0).astype(np.int64)

ep = pd.read_csv(f"{DATA}/title.episode.tsv.gz", sep='\t', quoting=3, na_values='\\N', keep_default_na=False,
                 usecols=['tconst', 'parentTconst'], dtype=str)
ep = ep.dropna()
ep_parent = dict(zip(ids(ep.tconst, 'tt'), ids(ep.parentTconst, 'tt')))
log(f"episodes with parent: {len(ep_parent):,}")

kept = set(tb.tid.to_numpy().tolist())
act_t, act_n = [], []
for i, chunk in enumerate(pd.read_csv(f"{DATA}/title.principals.tsv.gz", sep='\t', quoting=3,
                                      usecols=['tconst', 'nconst', 'category'], dtype=str, chunksize=5_000_000)):
    chunk = chunk[chunk.category.isin(['actor', 'actress'])]
    t = ids(chunk.tconst, 'tt').to_numpy()
    n = ids(chunk.nconst, 'nm').to_numpy()
    mask = np.fromiter((x in kept for x in t), dtype=bool, count=len(t))
    act_t.append(t[mask])
    act_n.append(n[mask])
    log(f"principals chunk {i}: kept {mask.sum():,}")
act_t = np.concatenate(act_t)
act_n = np.concatenate(act_n)
log(f"actor credits: {len(act_t):,}; actors: {len(np.unique(act_n)):,}")

people = set(np.unique(act_n).tolist())
nb = pd.read_csv(f"{DATA}/name.basics.tsv.gz", sep='\t', quoting=3, usecols=['nconst', 'primaryName'], dtype=str)
nb['nid'] = ids(nb.nconst, 'nm')
nb = nb[nb.nid.isin(people)]
names = dict(zip(nb.nid.to_numpy().tolist(), nb.primaryName.tolist()))
log(f"names: {len(names):,}")

titles = {int(r.tid): (r.titleType, r.primaryTitle, None if pd.isna(r.startYear) else int(r.startYear), int(r.numVotes))
          for r in tb.itertuples(index=False)}
np.savez(f"{OUT}/credits.npz", t=act_t, n=act_n)
with open(f"{OUT}/meta.pkl", 'wb') as f:
    pickle.dump({'titles': titles, 'names': names, 'ep_parent': ep_parent}, f, protocol=pickle.HIGHEST_PROTOCOL)
log("done")
