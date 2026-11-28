"""Trusted reference solvers for checking the submitted modules.
Kept in tests/ on purpose: verification code is separate from src/ (Section 7.2).
Deliberately simple and slow; only for small inputs."""


def knapsack_bruteforce(weights, values, capacity, max_n=20):
    """Exact 0/1 knapsack by trying all 2^n subsets. Returns (value, chosen)."""
    n = len(weights)
    if n > max_n:
        raise ValueError(f"brute force limited to n <= {max_n}, got {n}")
    best_v, best_mask = -1, 0
    for mask in range(1 << n):
        w = v = 0
        for i in range(n):
            if (mask >> i) & 1:
                w += weights[i]
                v += values[i]
        if w <= capacity and v > best_v:
            best_v, best_mask = v, mask
    return best_v, [i for i in range(n) if (best_mask >> i) & 1]


def route_bruteforce(penalties, roads, closed, source, max_n=8):
    """Cheapest cost to every location by trying all simple paths. None = unreachable.
    Independent of src (does not use build_graph)."""
    n = len(penalties)
    if n > max_n:
        raise ValueError(f"brute force limited to n <= {max_n}, got {n}")
    arcs = [[] for _ in range(n)]
    for rn, u, v, m in roads:
        if rn in closed:
            continue
        arcs[u].append((v, m + penalties[v]))
        arcs[v].append((u, m + penalties[u]))
    best = [None] * n

    def dfs(u, cost, seen):
        if best[u] is None or cost < best[u]:
            best[u] = cost
        for v, c in arcs[u]:
            if v not in seen:
                dfs(v, cost + c, seen | {v})

    dfs(source, 0, {source})
    return best


def windows_bruteforce(windows, max_n=14):
    """Exact interval scheduling by trying every compatible subset.
    Windows are (id, start, finish, value). Returns (max_count, max_value),
    each maximised independently."""
    n = len(windows)
    if n > max_n:
        raise ValueError(f"brute force limited to n <= {max_n}, got {n}")
    best = [0, 0]

    def rec(i, chosen, count, value):
        if i == n:
            best[0] = max(best[0], count)
            best[1] = max(best[1], value)
            return
        rec(i + 1, chosen, count, value)                       # skip window i
        _, s, f, v = windows[i]
        if all(f <= c[1] or c[2] <= s for c in chosen):        # compatible with all chosen
            rec(i + 1, chosen + [windows[i]], count + 1, value + v)

    rec(0, [], 0, 0)
    return best[0], best[1]


def alarm_reference(alarms):
    """Release schedule by the plain definition: at each tick, take the most urgent alarm among
    those that have arrived (python min over all of them). Returns [(alarm_id, release_tick)].
    Independent of src: no heap, no merge sort."""
    left = list(alarms)
    t, out = 0, []
    while left:
        ready = [a for a in left if a[1] <= t]
        if not ready:
            t = min(a[1] for a in left)
            continue
        best = min(ready, key=lambda a: (-a[2], a[1], a[0]))
        left.remove(best)
        out.append((best[0], t))
        t += 1
    return out

# ---- Module E references (append to the end of tests/reference.py) ----------------------
# Independent of src: no failure table, no DP table, no heap.
from collections import deque
from fractions import Fraction
import math


def search_bruteforce(text, pattern):
    """All start positions, overlaps included, by comparing slices."""
    m = len(pattern)
    return [i for i in range(len(text) - m + 1) if text[i:i + m] == pattern]


def edit_table_reference(a, b):
    """Prefix edit distances as shortest paths in the edit graph (0-1 BFS): from (i, j), a
    diagonal step costs 0 if a[i] == b[j] else 1, a step down or right costs 1."""
    n, p, INF = len(a), len(b), 10 ** 9
    dist = [[INF] * (p + 1) for _ in range(n + 1)]
    dist[0][0] = 0
    dq = deque([(0, 0)])
    while dq:
        i, j = dq.popleft()
        d = dist[i][j]
        moves = []
        if i < n and j < p:
            moves.append((i + 1, j + 1, 0 if a[i] == b[j] else 1))
        if i < n:
            moves.append((i + 1, j, 1))
        if j < p:
            moves.append((i, j + 1, 1))
        for ni, nj, w in moves:
            if d + w < dist[ni][nj]:
                dist[ni][nj] = d + w
                (dq.appendleft if w == 0 else dq.append)((ni, nj))
    return dist


def edit_distance_reference(a, b):
    return edit_table_reference(a, b)[len(a)][len(b)]


def edit_script_reference(a, b):
    """The script the specification asks for: walk back from (n, p) over the reference table,
    diagonal first, then delete, then insert."""
    d = edit_table_reference(a, b)
    i, j, out = len(a), len(b), []
    while i > 0 or j > 0:
        if i > 0 and j > 0 and d[i][j] == d[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            out.append(("keep" if a[i - 1] == b[j - 1] else "replace", i - 1, j - 1))
            i, j = i - 1, j - 1
        elif i > 0 and d[i][j] == d[i - 1][j] + 1:
            out.append(("delete", i - 1, j))
            i -= 1
        else:
            out.append(("insert", i, j - 1))
            j -= 1
    return out[::-1]


def apply_script(a, b, script):
    """Apply an edit script to a, building the output from a (keep) and b (replace, insert).
    Returns (resulting string, cost). Asserts that every index is where the script says."""
    out, ia, ib, cost = [], 0, 0, 0
    for op, i, j in script:
        if op == "keep":
            assert (i, j) == (ia, ib) and a[i] == b[j]
            out.append(a[i]); ia += 1; ib += 1
        elif op == "replace":
            assert (i, j) == (ia, ib) and a[i] != b[j]
            out.append(b[j]); ia += 1; ib += 1; cost += 1
        elif op == "delete":
            assert (i, j) == (ia, ib)
            ia += 1; cost += 1
        elif op == "insert":
            assert (i, j) == (ia, ib)
            out.append(b[j]); ib += 1; cost += 1
        else:
            raise AssertionError(f"unknown op {op!r}")
    assert ia == len(a) and ib == len(b)
    return "".join(out), cost


def huffman_reference(freqs):
    """Huffman by the plain definition: take the two smallest (count, smallest symbol) items
    from a list, merge, repeat. Returns (total_bits, codes); first item taken gets bit 0."""
    if not freqs:
        return 0, {}
    if len(freqs) == 1:
        s = next(iter(freqs))
        return freqs[s], {s: "0"}
    items = [(f, s, s) for s, f in sorted(freqs.items())]      # (count, smallest symbol, subtree)
    while len(items) > 1:
        items.sort(key=lambda t: (t[0], t[1]))
        x, y = items[0], items[1]
        items = items[2:] + [(x[0] + y[0], min(x[1], y[1]), (x[2], y[2]))]
    codes = {}

    def walk(node, prefix):
        if isinstance(node, str):
            codes[node] = prefix
        else:
            walk(node[0], prefix + "0")
            walk(node[1], prefix + "1")

    walk(items[0][2], "")
    return sum(freqs[s] * len(c) for s, c in codes.items()), codes


def prefix_free_reference(codes):
    ws = list(codes.values())
    return all(not (x != y and y.startswith(x)) for x in ws for y in ws)


def kraft_reference(codes):
    return sum((Fraction(1, 2 ** len(c)) for c in codes.values()), Fraction(0))


def entropy_bits_reference(freqs):
    """Shannon lower bound N * H(freqs) in bits: no prefix code can do better."""
    n = sum(freqs.values())
    return sum(f * math.log2(n / f) for f in freqs.values())
# ---- Module F reference (append to the end of tests/reference.py) ------------------------
from itertools import combinations


def _label_find(label, x):
    while label[x] != x:
        x = label[x]
    return x


def mst_bruteforce(n, roads, closed, source, max_roads=12):
    """Cheapest cable layout over the locations reachable from source, by trying every subset of
    V_r - 1 open roads. Among equal-cost layouts the one whose sorted (cable, road_no) keys are
    smallest wins, which is the layout the total order of Section 4.4 defines.
    Returns (cost, sorted road_no list, V_r). Independent of src: no sort, no union-find."""
    open_r = [r for r in roads if r[0] not in closed]
    reach, changed = {source}, True
    while changed:
        changed = False
        for _, u, v, _ in open_r:
            if (u in reach) != (v in reach):
                reach |= {u, v}
                changed = True
    comp = [r for r in open_r if r[1] in reach]
    if len(comp) > max_roads:
        raise ValueError(f"brute force limited to {max_roads} roads, got {len(comp)}")
    best = None
    for combo in combinations(comp, len(reach) - 1):
        label = {x: x for x in reach}
        ok = True
        for _, u, v, _ in combo:
            a, b = _label_find(label, u), _label_find(label, v)
            if a == b:
                ok = False
                break
            label[a] = b
        if not ok:
            continue
        cost = sum(r[3] for r in combo)
        keys = sorted((r[3], r[0]) for r in combo)
        if best is None or (cost, keys) < best[0]:
            best = ((cost, keys), sorted(r[0] for r in combo))
    return best[0][0], best[1], len(reach)