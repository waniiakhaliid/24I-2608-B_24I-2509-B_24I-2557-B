"""Deliberate faults: a broken copy of Kruskal must fail the reference check (Section 7.2)."""
import random
import modules.network as N
from modules.network import kruskal
from reference import mst_bruteforce


def kruskal_with_bug(n, roads, closed, source, bug):
    open_r = list(roads) if bug == "closed_ignored" else [r for r in roads if r[0] not in closed]
    reach, changed = {source}, True
    while changed:
        changed = False
        for _, u, v, _ in open_r:
            if (u in reach) != (v in reach):
                reach |= {u, v}
                changed = True
    comp = [r for r in open_r if r[1] in reach]
    if bug == "tie_rule":                                      # fault 1: ties by road_no descending
        order = sorted(comp, key=lambda r: (r[3], -r[0]))
    else:
        order = sorted(comp, key=lambda r: (r[3], r[0]))
    need = len(reach) - 1 - (1 if bug == "stop_early" else 0)  # fault 3: one road short
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x
    chosen, cost = [], 0
    for rn, u, v, c in order:
        if len(chosen) >= need:
            break
        if bug == "no_cycle_check":                            # fault 2: accepts a road closing a cycle
            chosen.append(rn)
            cost += c
            continue
        a, b = find(u), find(v)
        if a != b:
            parent[a] = b
            chosen.append(rn)
            cost += c
    return cost, sorted(chosen)


def reference_check_fails(solver):
    """The reference check used by the real tests: compare with brute force."""
    rng = random.Random(84)
    for _ in range(300):
        n = rng.randint(1, 6)
        roads = [(i, rng.randrange(n), rng.randrange(n), rng.randint(1, 3))
                 for i in range(rng.randint(0, 9))]
        closed = {r[0] for r in roads if rng.random() < 0.25}
        cost, ref_roads, _ = mst_bruteforce(n, roads, closed, 0)
        if solver(n, roads, closed) != (cost, ref_roads):
            return True
    return False


def real(n, roads, closed):
    k = kruskal(n, roads, 0, closed)
    return k.cost, k.roads


def test_real_kruskal_passes_check():
    assert not reference_check_fails(real)


def test_fault_wrong_tie_rule_is_caught():
    assert reference_check_fails(lambda n, r, c: kruskal_with_bug(n, r, c, 0, "tie_rule"))


def test_fault_missing_cycle_check_is_caught():
    assert reference_check_fails(lambda n, r, c: kruskal_with_bug(n, r, c, 0, "no_cycle_check"))


def test_fault_stops_one_road_early_is_caught():
    assert reference_check_fails(lambda n, r, c: kruskal_with_bug(n, r, c, 0, "stop_early"))


def test_fault_closed_roads_ignored_is_caught():
    assert reference_check_fails(lambda n, r, c: kruskal_with_bug(n, r, c, 0, "closed_ignored"))


def test_fault_missing_validation_is_caught(monkeypatch):
    monkeypatch.setattr(N, "check_input", lambda *a: None)    # remove the validation layer
    try:
        N.kruskal(2, [(0, 0, 1, -5)], 0)                      # negative cable should be rejected
        rejected = False
    except N.NetworkInputError:
        rejected = True
    assert not rejected                                       # slips through: fault detected