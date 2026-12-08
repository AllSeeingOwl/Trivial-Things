import random

import pytest

from maze import choose_size, direction, distances, generate, neighbours


@pytest.mark.parametrize('size', [4, 5, 6, 7, 8, 9])
def test_generated_maze_is_connected_and_well_formed(size):
    m = generate(size, random.Random(size))
    assert m['start'] == 0 and m['exit'] == size * size - 1
    assert len(distances(m, m['exit'])) == size * size                      # every room reachable
    assert len(m['doors']) == size * size - 1 + max(0, size - 5)              # tree + extra loops
    assert len({tuple(d) for d in m['doors']}) == len(m['doors'])
    assert m['doors'] == sorted(m['doors'])
    for a, b in m['doors']:
        assert a < b and (b - a == size or (b - a == 1 and b % size != 0))


def test_same_seed_same_maze():
    assert generate(7, random.Random(1)) == generate(7, random.Random(1))


def test_directions_and_neighbours():
    m = {'size': 3, 'doors': [[0, 1], [1, 4]], 'start': 0, 'exit': 8}
    assert neighbours(m, 1) == [0, 4]
    assert direction(3, 1, 4) == 'south' and direction(3, 1, 0) == 'west'
    assert direction(3, 4, 1) == 'north' and direction(3, 0, 1) == 'east'
    assert distances(m, 0) == {0: 0, 1: 1, 4: 2}


@pytest.mark.parametrize('minutes,teams,size', [
    (15, 2, 5), (15, 4, 5), (15, 5, 4), (30, 4, 7), (30, 8, 6), (60, 4, 9), (60, 5, 8)])
def test_choose_size(minutes, teams, size):
    assert choose_size(minutes, teams) == size
