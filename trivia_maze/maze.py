"""Maze generation and geometry. A cell is the int ``y * size + x``."""
from collections import deque

_SIDES = {15: 5, 30: 7, 60: 9}


def _grid_neighbours(size, cell):
    y, x = divmod(cell, size)
    if y > 0:
        yield cell - size
    if x > 0:
        yield cell - 1
    if x < size - 1:
        yield cell + 1
    if y < size - 1:
        yield cell + size


def generate(size, rng):
    """A random maze: a perfect maze plus ``size - 5`` extra openings (loops)."""
    open_doors = set()
    seen = {0}
    stack = [0]
    while stack:
        cell = stack[-1]
        options = [n for n in _grid_neighbours(size, cell) if n not in seen]
        if not options:
            stack.pop()
            continue
        nxt = rng.choice(options)
        seen.add(nxt)
        open_doors.add((min(cell, nxt), max(cell, nxt)))
        stack.append(nxt)
    walls = sorted({(c, n) for c in range(size * size)
                    for n in _grid_neighbours(size, c) if c < n} - open_doors)
    open_doors.update(rng.sample(walls, min(max(0, size - 5), len(walls))))
    return {'size': size, 'doors': sorted([a, b] for a, b in open_doors),
            'start': 0, 'exit': size * size - 1}


def neighbours(maze, cell):
    """Sorted cells reachable from ``cell`` through one door."""
    return sorted(b if a == cell else a for a, b in maze['doors'] if cell in (a, b))


def direction(size, a, b):
    """Compass direction from ``a`` to its orthogonal neighbour ``b``."""
    return {-size: 'north', 1: 'east', size: 'south', -1: 'west'}[b - a]


def distances(maze, target):
    """Doors from every reachable cell to ``target`` (breadth-first search)."""
    dist = {target: 0}
    queue = deque([target])
    while queue:
        cell = queue.popleft()
        for n in neighbours(maze, cell):
            if n not in dist:
                dist[n] = dist[cell] + 1
                queue.append(n)
    return dist


def choose_size(minutes, teams):
    """Maze side for a game length (15, 30 or 60), one smaller with 5+ teams."""
    return _SIDES[minutes] - (1 if teams >= 5 else 0)
