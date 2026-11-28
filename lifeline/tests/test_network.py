import random
import pytest
from modules.network import (kruskal, prim, NetworkInputError, case_inputs, random_cable_graph)
from reference import mst_bruteforce
import loader
from config import CACHE

needs_cache = pytest.mark.skipif(not (CACHE / "roads.csv").exists(),
                                 reason="run src/build_cache.py first")

# hand example: 4 locations; keys (cable, road_no): (2,1) (3,2) (4,0) (7,3) (7,4)
HAND = [(0, 0, 1, 4), (1, 1, 2, 2), (2, 0, 2, 3), (3, 2, 3, 7), (4, 1, 3, 7)]


def both(n, roads, closed=(), source=0):
    k = kruskal(n, roads, source, closed)
    p = prim(n, roads, source, closed, k.reachable)
    return k, p


def rand_instance(rng):
    n = rng.randint(1, 6)
    roads = [(i, rng.randrange(n), rng.randrange(n), rng.randint(1, 3))   # small cables: many ties
             for i in range(rng.randint(0, 9))]                           # self-loops, parallel roads
    closed = {r[0] for r in roads if rng.random() < 0.25}
    return n, roads, closed


def layout_invariants(n, roads, closed, layout, source=0):
    """Exactly V_r - 1 open roads, no cycle, every reachable location linked, cost adds up."""
    by_no = {r[0]: r for r in roads}
    chosen = [by_no[rn] for rn in layout.roads]
    assert not set(layout.roads) & set(closed)                    # only open roads are used
    assert len(chosen) == layout.reachable - 1
    assert sum(r[3] for r in chosen) == layout.cost
    label = list(range(n))

    def find(x):
        while label[x] != x:
            x = label[x]
        return x
    for _, u, v, _ in chosen:
        a, b = find(u), find(v)
        assert a != b                                              # no cycle
        label[a] = b
    linked = {x for x in range(n) if find(x) == find(source)}
    assert len(linked) == layout.reachable                         # connects every reachable location


def test_hand_example():
    k, p = both(4, HAND)
    assert k.roads == p.roads == [1, 2, 3]
    assert k.cost == p.cost == 12 and k.reachable == 4
    layout_invariants(4, HAND, set(), k)


def test_tie_rule_road_no_breaks_equal_cables():
    roads = [(3, 0, 1, 5), (1, 0, 1, 5), (2, 0, 1, 5)]
    k, p = both(2, roads)
    assert k.roads == p.roads == [1] and k.cost == 5


def test_unreachable_and_empty_layout():
    roads = [(0, 0, 1, 5), (1, 1, 2, 5)]
    k, p = both(3, roads, closed={0})                 # HQ cut off: empty layout, no error
    assert k.roads == p.roads == [] and k.cost == 0 and k.reachable == 1
    k, p = both(3, roads, closed={1})                 # location 2 unreachable, left out
    assert k.roads == p.roads == [0] and k.reachable == 2
    k, p = both(1, [])                                # single location
    assert k.roads == [] and k.cost == 0 and k.reachable == 1


def test_self_loops_and_parallel_roads():
    roads = [(0, 0, 0, 1), (1, 0, 1, 9), (2, 0, 1, 4), (3, 1, 1, 1)]
    k, p = both(2, roads)
    assert k.roads == p.roads == [2] and k.cost == 4


def test_prim_without_stop_at_gives_the_same_layout():
    k = kruskal(4, HAND)
    assert prim(4, HAND).roads == k.roads


def test_bad_input_rejected():
    for fn in (kruskal, prim):
        with pytest.raises(NetworkInputError):
            fn(0, [], 0)                                       # no locations
        with pytest.raises(NetworkInputError):
            fn(2, [(0, 0, 5, 3)], 0)                           # endpoint outside map
        with pytest.raises(NetworkInputError):
            fn(2, [(0, 0, 1, -1)], 0)                          # negative cable
        with pytest.raises(NetworkInputError):
            fn(2, [(0, 0, 1, 3), (0, 1, 0, 4)], 0)             # duplicate road_no
        with pytest.raises(NetworkInputError):
            fn(2, [(0, 0, 1, 2.5)], 0)                         # non-integer cable
        with pytest.raises(NetworkInputError):
            fn(2, [(0, 0, 1)], 0)                              # malformed road
        for bad in (-1, 2, 1.5, True):
            with pytest.raises(NetworkInputError):
                fn(2, [(0, 0, 1, 3)], bad)


def test_random_against_bruteforce():
    rng = random.Random(84)
    for _ in range(300):
        n, roads, closed = rand_instance(rng)
        k, p = both(n, roads, closed)
        cost, ref_roads, vr = mst_bruteforce(n, roads, closed, 0)
        assert (k.cost, k.roads, k.reachable) == (cost, ref_roads, vr)
        assert (p.cost, p.roads, p.reachable) == (cost, ref_roads, vr)
        layout_invariants(n, roads, closed, k)


def test_random_scaling_graphs_agree_and_span():
    for V, E in ((50, 150), (80, 92)):
        roads = random_cable_graph(V, E, 84 + V)
        assert len(roads) == E
        k, p = both(V, roads)
        assert k.roads == p.roads and k.cost == p.cost
        assert k.reachable == V
        layout_invariants(V, roads, set(), k)


def test_operation_counts_are_consistent():
    roads = random_cable_graph(200, 600, 284)
    k, p = both(200, roads)
    assert k.ops["unions"] == 199 and k.ops["total"] == k.ops["pre"] + k.ops["select"]
    assert p.ops["adjacency"] == 1200 and p.ops["total"] == p.ops["pre"] + p.ops["select"]
    assert p.ops["pops"] <= p.ops["pushes"] and k.ops["edges"] <= len(roads)


@needs_cache
def test_sample_cases_all_days():
    from modules.routing import case_graph, bfs
    for cid in loader.sample_cases()["case_id"]:
        case = loader.load_case(cid)
        for day in range(1, 8):
            n, roads, closed = case_inputs(case, day)
            k, p = both(n, roads, closed)
            assert k.roads == p.roads and k.cost == p.cost, f"{cid} day {day}"
            layout_invariants(n, roads, closed, k)
            hops = bfs(case_graph(case, day)[0], 0).hops          # reach from Module B
            assert k.reachable == sum(h is not None for h in hops), f"{cid} day {day}"


@needs_cache
def test_day1_every_sample_map_fully_reachable():
    for cid in loader.sample_cases()["case_id"]:
        case = loader.load_case(cid)
        n, roads, closed = case_inputs(case, 1)
        assert kruskal(n, roads, 0, closed).reachable == n, cid


@needs_cache
def test_hq_alone_on_day_6_gives_empty_layout():
    """Prediction 10 of the prediction log; if this fails, correct the log, do not hide it."""
    for cid in ("3-16", "1-46"):
        n, roads, closed = case_inputs(loader.load_case(cid), 6)
        k, p = both(n, roads, closed)
        assert k.reachable == 1 and k.roads == p.roads == [] and k.cost == 0, cid