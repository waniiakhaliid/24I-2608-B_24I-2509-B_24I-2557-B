"""Module F: network planning (minimum-cost cable layout). Written from scratch.

A road is a tuple (road_no, u, v, cable). Only roads that are open today are used, and only
the locations reachable from the source (the HQ) are linked.

Tie rule (Section 4.4): roads are ordered by the total order (cable, road_no), so the layout is
unique and every correct algorithm returns the same set of roads.

Operation counts (defined in README); preprocessing is counted separately:
  Kruskal : pre    = adjacency entries (2 per open road) + BFS (locations visited + edges
                     examined) + sort (key comparisons + element placements)
            select = edges examined + find steps (parent pointers followed) + unions
  Prim    : pre    = adjacency entries (2 per open road)
            select = edges examined + heap pushes + heap pops (heap comparisons in `heap_cmp`)
  total = pre + select
"""
import random
from typing import NamedTuple

from modules.scheduling import merge_sort
from modules.routing import MinHeap, closed_for_day


class NetworkInputError(ValueError):
    pass


class Layout(NamedTuple):
    roads: list        # road_no of the chosen roads, ascending
    cost: int          # total cable cost
    reachable: int     # number of locations reachable from the source (the HQ included)
    ops: dict


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def check_input(n, roads, source):
    if not _is_int(n) or n < 1:
        raise NetworkInputError("map has no locations (no HQ)")
    if not _is_int(source) or not 0 <= source < n:
        raise NetworkInputError(f"source {source!r} is not a location of this map")
    seen = set()
    for r in roads:
        if not isinstance(r, (tuple, list)) or len(r) != 4:
            raise NetworkInputError(f"road must be (road_no, u, v, cable), got {r!r}")
        rn, u, v, c = r
        if not all(_is_int(x) for x in r):
            raise NetworkInputError(f"road fields must be integers, got {r!r}")
        if not (0 <= u < n and 0 <= v < n):
            raise NetworkInputError(f"road {rn}: endpoint outside 0..{n - 1}")
        if c < 0:
            raise NetworkInputError(f"road {rn}: negative cable cost {c}")
        if rn in seen:
            raise NetworkInputError(f"duplicate road_no {rn}")
        seen.add(rn)


def _adjacency(n, open_roads):
    adj = [[] for _ in range(n)]
    for rn, u, v, c in open_roads:
        adj[u].append((v, c, rn))
        adj[v].append((u, c, rn))
    return adj


def kruskal(n, roads, source=0, closed=()):
    """Primary: reachable component by BFS, own merge sort on (cable, road_no), union-find with
    union by size and path halving, stop once V_r - 1 roads are accepted."""
    check_input(n, roads, source)
    closed = set(closed)
    open_roads = [r for r in roads if r[0] not in closed]
    adj = _adjacency(n, open_roads)
    entries = 2 * len(open_roads)

    seen = [False] * n
    seen[source] = True
    queue, head, bfs_edges = [source], 0, 0
    while head < len(queue):
        u = queue[head]
        head += 1
        for v, _, _ in adj[u]:
            bfs_edges += 1
            if not seen[v]:
                seen[v] = True
                queue.append(v)
    vr = len(queue)

    comp = [r for r in open_roads if seen[r[1]]]
    order, sort_cmp, sort_moves = merge_sort(comp, lambda r: (r[3], r[0]))

    parent, size = list(range(n)), [1] * n
    chosen, cost = [], 0
    edges = find_steps = unions = 0
    for rn, u, v, c in order:
        if len(chosen) == vr - 1:
            break
        edges += 1
        x = u
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
            find_steps += 1
        ru = x
        x = v
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
            find_steps += 1
        rv = x
        if ru != rv:
            if size[ru] < size[rv]:
                ru, rv = rv, ru
            parent[rv] = ru
            size[ru] += size[rv]
            chosen.append(rn)
            cost += c
            unions += 1
    if len(chosen) != vr - 1:
        raise RuntimeError("internal error: component not spanned")
    chosen.sort()
    pre = entries + vr + bfs_edges + sort_cmp + sort_moves
    select = edges + find_steps + unions
    return Layout(chosen, cost, vr,
                  {"total": pre + select, "pre": pre, "select": select, "adjacency": entries,
                   "bfs_visited": vr, "bfs_edges": bfs_edges, "sort": sort_cmp + sort_moves,
                   "sort_cmp": sort_cmp, "sort_moves": sort_moves, "edges": edges,
                   "find_steps": find_steps, "unions": unions, "component_roads": len(comp)})


def prim(n, roads, source=0, closed=(), stop_at=None):
    """Baseline: Prim with a binary heap and lazy deletion, started at the source. Heap key is
    (cable, road_no, location). stop_at = number of reachable locations V_r when it is known
    (taken from Kruskal's BFS and not charged to Prim); the run then stops once V_r - 1 roads
    are accepted. Without it the run stops when the heap is empty."""
    check_input(n, roads, source)
    closed = set(closed)
    open_roads = [r for r in roads if r[0] not in closed]
    adj = _adjacency(n, open_roads)
    entries = 2 * len(open_roads)

    in_tree = [False] * n
    in_tree[source] = True
    heap = MinHeap()
    chosen, cost = [], 0
    edges = pushes = pops = 0
    cur = source
    while True:
        if stop_at is not None and len(chosen) >= stop_at - 1:
            break
        for v, c, rn in adj[cur]:
            edges += 1
            if not in_tree[v]:
                heap.push((c, rn, v))
                pushes += 1
        found = False
        while len(heap):
            c, rn, v = heap.pop()
            pops += 1
            if not in_tree[v]:
                in_tree[v] = True
                chosen.append(rn)
                cost += c
                cur = v
                found = True
                break
        if not found:
            break
    chosen.sort()
    select = edges + pushes + pops
    return Layout(chosen, cost, len(chosen) + 1,
                  {"total": entries + select, "pre": entries, "select": select,
                   "adjacency": entries, "edges": edges, "pushes": pushes, "pops": pops,
                   "heap_cmp": heap.cmp})


# ---- data helpers -----------------------------------------------------------
def roads_from_df(df):
    """DataFrame of one case (columns road_no, u, v, cable) -> list of (road_no, u, v, cable)."""
    d = df.sort_values("road_no")
    return [(int(a), int(b), int(c), int(e))
            for a, b, c, e in zip(d["road_no"], d["u"], d["v"], d["cable"])]


def case_inputs(case, day):
    """loader.load_case dict + day -> (n, roads, closed). Closures as in Module B."""
    n = len(case["locations"])
    return n, roads_from_df(case["roads"]), closed_for_day(case["waves"], day)


def random_cable_graph(V, E, seed):
    """Connected random map (Section 4.3): random spanning tree plus extra roads up to E roads,
    cable uniform integer 1..100. Networks are never pooled."""
    rng = random.Random(seed)
    roads = [(i - 1, rng.randrange(i), i, rng.randint(1, 100)) for i in range(1, V)]
    for _ in range(max(0, E - (V - 1))):
        u, v = rng.randrange(V), rng.randrange(V)
        if u == v:
            v = (v + 1) % V
        roads.append((len(roads), u, v, rng.randint(1, 100)))
    return roads