"""Stage 2: build the who-acted-with-whom map and shortest paths to each Doctor.

Usage: python -I build.py WORK_DIR MIN_VOTES [--export imdb_map.bin.gz]
MIN_VOTES drops titles with fewer IMDb votes than this (0 keeps everything).
Prints coverage and test paths; --export writes the file the app reads.
"""
import datetime
import os
import pickle  # nosec B403 - only reads the file prepare.py wrote
import sys
import time
import unicodedata
from collections import Counter

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import breadth_first_order

WORK, MIN_VOTES = sys.argv[1], int(sys.argv[2])
EXPORT = sys.argv[sys.argv.index('--export') + 1] if '--export' in sys.argv else None
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from imdb_paths import encode_map  # noqa: E402  (whovian_degrees/imdb_paths.py)
DOCTORS = ["William Hartnell", "Patrick Troughton", "Jon Pertwee", "Tom Baker", "Peter Davison", "Colin Baker",
           "Sylvester McCoy", "Paul McGann", "Christopher Eccleston", "David Tennant", "Matt Smith",
           "Peter Capaldi", "Jodie Whittaker", "Ncuti Gatwa"]
TEST_ACTORS = ["Claire Foy", "Tom Hanks", "Kylie Minogue", "Meryl Streep", "Olivia Colman", "Idris Elba",
               "Shah Rukh Khan", "Ryan Gosling", "Peter Kay", "Bill Nighy", "Zendaya", "Toshiro Mifune"]
t0 = time.time()


def log(msg):
    print(f"[{time.time() - t0:5.0f}s] {msg}", flush=True)


d = np.load(f"{WORK}/credits.npz")
ct, cn = d['t'], d['n']
with open(f"{WORK}/meta.pkl", 'rb') as f:
    meta = pickle.load(f)  # nosec B301 - file written by prepare.py
titles, names, ep_parent = meta['titles'], meta['names'], meta['ep_parent']

if MIN_VOTES > 0:
    good = np.array([tid for tid, v in titles.items() if v[3] >= MIN_VOTES], dtype=np.int64)
    m = np.isin(ct, good)
    ct, cn = ct[m], cn[m]

actor_ids, a_idx = np.unique(cn, return_inverse=True)
title_ids, t_idx = np.unique(ct, return_inverse=True)
A, T = len(actor_ids), len(title_ids)
rows = np.concatenate([a_idx, t_idx + A])
cols = np.concatenate([t_idx + A, a_idx])
G = csr_matrix((np.ones(len(rows), dtype=np.int8), (rows, cols)), shape=(A + T, A + T))
log(f"min votes {MIN_VOTES}: {A:,} actors, {T:,} titles, {len(ct):,} credits")

def fold(text):
    text = unicodedata.normalize('NFKD', text)
    return ' '.join(''.join(c for c in text if not unicodedata.combining(c)).casefold().split())


credits_per_actor = np.bincount(a_idx, minlength=A)
name_to_nodes = {}
for i, nid in enumerate(actor_ids.tolist()):
    nm = names.get(nid)
    if isinstance(nm, str) and nm:
        name_to_nodes.setdefault(fold(nm), []).append(i)

dw_series = {tid for tid, v in titles.items() if v[0] == 'tvSeries' and v[1] == 'Doctor Who'}
dw_titles = dw_series | {e for e, p in ep_parent.items() if p in dw_series}
dw_set = set(np.flatnonzero(np.isin(title_ids, list(dw_titles))).tolist())
dw_credit_count = Counter(a_idx[np.isin(t_idx, list(dw_set))].tolist())


def resolve(name, prefer_dw=False):
    nodes = name_to_nodes.get(fold(name), [])
    if not nodes:
        return None
    if prefer_dw:
        best = max(nodes, key=lambda i: (dw_credit_count.get(i, 0), credits_per_actor[i]))
        return best
    return max(nodes, key=lambda i: credits_per_actor[i])


doc_nodes = {}
for doc in DOCTORS:
    node = resolve(doc, prefer_dw=True)
    doc_nodes[doc] = node
    if node is None:
        log(f"  {doc}: NOT FOUND")
    else:
        log(f"  {doc}: nm{actor_ids[node]:07d}, {credits_per_actor[node]} credits, {dw_credit_count.get(node, 0)} Doctor Who")

N = A + T
preds, dists = {}, {}
for doc, node in doc_nodes.items():
    if node is None:
        continue
    order, pred = breadth_first_order(G, node, directed=False, return_predecessors=True)
    dist = np.full(N, -1, dtype=np.int16)
    dist[node] = 0
    for _ in range(64):
        m = (dist == -1) & (pred >= 0)
        m[m] = dist[pred[m]] >= 0
        if not m.any():
            break
        dist[m] = dist[pred[m]] + 1
    preds[doc], dists[doc] = pred, dist
log("BFS done")

deg = np.stack([dists[doc][:A] for doc in preds]).astype(np.int32)  # (doctors, actors), in title-hops*2
reach = deg >= 0
all_linked = reach.all(axis=0)
within6 = ((deg >= 0) & (deg <= 12)).all(axis=0)
log(f"actors linked to all {len(preds)} Doctors: {all_linked.sum():,} ({all_linked.mean():.1%}); "
    f"all within 6 steps: {within6.sum():,}")
nearest = np.where(reach, deg, 999).min(axis=0) // 2
hist = Counter(nearest[nearest < 999].tolist())
log("steps to nearest Doctor: " + ", ".join(f"{k}: {hist[k]:,}" for k in sorted(hist)))
avg_all = np.where(within6, deg.sum(axis=0) / 2 / len(preds), np.nan)
log(f"average steps per Doctor (actors linked to all): {np.nanmean(avg_all):.2f}")


def title_label(tid):
    typ, name, year, _ = titles[tid]
    if typ == 'tvEpisode' and tid in ep_parent and ep_parent[tid] in titles:
        p = titles[ep_parent[tid]]
        return f"{p[1]}: \"{name}\"" + (f" ({year})" if year else "")
    return name + (f" ({year})" if year else "")


def path(actor_node, doc):
    pred = preds[doc]
    steps, cur = [], actor_node
    while cur != doc_nodes[doc]:
        t = pred[cur]
        nxt = pred[t]
        if t < 0 or nxt < 0:
            return None
        steps.append((names.get(int(actor_ids[cur]), '?'), title_label(int(title_ids[t - A])),
                      names.get(int(actor_ids[nxt]), '?')))
        cur = nxt
    return steps


print()
for name in TEST_ACTORS:
    node = resolve(name)
    if node is None:
        print(f"{name}: not in map")
        continue
    ds = [int(dists[doc][node]) // 2 if dists[doc][node] >= 0 else None for doc in preds]
    linked = sum(x is not None for x in ds)
    print(f"{name} (nm{actor_ids[node]:07d}, {credits_per_actor[node]} credits): linked to {linked}/{len(preds)}; "
          f"steps {ds}")
for name in ["Claire Foy", "Tom Hanks"]:
    node = resolve(name)
    if node is None:
        continue
    for doc in ["David Tennant", "William Hartnell"]:
        p = path(node, doc)
        print(f"  {name} -> {doc}:")
        for a, t, b in (p or []):
            print(f"     {a} was in {t} with {b}")



def project_label(tid):
    """Film title, or the series title for an episode, plus the year."""
    typ, name, year, _ = titles[tid]
    if typ == 'tvEpisode' and tid in ep_parent and ep_parent[tid] in titles:
        name = titles[ep_parent[tid]][1]
    return name + (f" ({year})" if year else "")


if EXPORT and len(preds) < len(DOCTORS):
    sys.exit("Not every Doctor was found in the data; not exporting a map")

if EXPORT:
    keep = np.flatnonzero(reach.any(axis=0))
    remap = np.full(A, -1, dtype=np.int64)
    remap[keep] = np.arange(len(keep))
    next_titles, next_actors = {}, {}
    title_nodes = []
    for doc in preds:
        pt = preds[doc][keep]
        pa = np.where(pt >= 0, preds[doc][np.maximum(pt, 0)], -1)
        next_titles[doc] = np.where(pt >= 0, pt - A, -1)
        next_actors[doc] = np.where(pa >= 0, remap[np.maximum(pa, 0)], -1)
        title_nodes.append(next_titles[doc])
    used = np.unique(np.concatenate(title_nodes))
    used = used[used >= 0]
    title_remap = np.full(T, -1, dtype=np.int64)
    title_remap[used] = np.arange(len(used))
    for doc in preds:
        nt = next_titles[doc]
        next_titles[doc] = np.where(nt >= 0, title_remap[np.maximum(nt, 0)], -1).tolist()
        next_actors[doc] = next_actors[doc].tolist()
    actor_names = []
    for nid in actor_ids[keep].tolist():
        nm = names.get(nid)
        actor_names.append(nm if isinstance(nm, str) and nm.strip() else f"nm{nid:07d}")
    labels = [project_label(int(title_ids[t])) for t in used.tolist()]
    blob = encode_map(actor_names, credits_per_actor[keep].tolist(), labels,
                      {doc: int(remap[doc_nodes[doc]]) for doc in preds}, next_titles, next_actors,
                      info={'built': datetime.date.today().isoformat(), 'minVotes': MIN_VOTES,
                            'source': 'IMDb non-commercial datasets'})
    os.makedirs(os.path.dirname(os.path.abspath(EXPORT)), exist_ok=True)
    with open(EXPORT, "wb") as f:
        f.write(blob)
    log(f"exported {EXPORT}: {len(blob) / 1e6:.1f} MB, {len(keep):,} actors, {len(used):,} titles")
