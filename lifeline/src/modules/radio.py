"""Module E: radio logs. Written from scratch (own failure table, own DP, own binary heap).

Three decisions (Section 5, module E):
  (a) phrase search  : every start position of a pattern in a log, overlaps included
  (b) report compare : minimum insertions + deletions + replacements between two reports,
                       with an edit script
  (c) compact code   : prefix-free binary code of minimum total length for a log

Conventions
  * A log is a str. The data stores it in parts of at most 10,000 characters; join them in part
    order (logs_by_case). Pooled logs are joined by one underscore (Section 4.3); the underscore
    is itself one of the 38 symbols, so a pooled pattern can match across a join.
  * Search: positions are 0-based start indices in ascending order.
  * Edit script: list of (op, i, j), op in keep / replace / delete / insert.
      keep, replace : a[i] is consumed and b[j] produced (equal / different characters)
      delete        : a[i] is consumed; j = number of characters of b produced so far
      insert        : b[j] is produced; i = number of characters of a consumed so far
    Traceback tie rule: diagonal (keep or replace) first, then delete, then insert.
  * Huffman: heap key (frequency, smallest symbol in the subtree) is a total order because two
    subtrees never share a symbol. The first item popped gets bit 0. One symbol gets "0".
    "Smallest symbol" is Python string order ('-' < digits < capitals < '_').

Operation counts (defined in README); preprocessing is counted separately:
  naive scan   : character comparisons (pre = 0)
  KMP          : pre = comparisons while building the failure table; select = text comparisons
  edit DP      : table cells computed, (n + 1) * (p + 1); traceback steps reported separately
  edit memo    : select = calls + cells filled
  Huffman      : pre = symbols counted; select = heap comparisons + element moves (a swap counts
                 as 2) + code-assignment steps (tree nodes visited)
  fixed length : pre = symbols examined to find the alphabet; select = code-table entries built
  total = pre + select
"""
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple


class RadioInputError(ValueError):
    pass


class SearchResult(NamedTuple):
    positions: list     # start positions, ascending, overlaps included
    ops: dict


class ManyResult(NamedTuple):
    positions: list     # one position list per pattern, in pattern order
    ops: dict           # summed over the patterns
    per_pattern: list   # one ops dict per pattern


class EditResult(NamedTuple):
    distance: int
    script: object      # list of (op, i, j); None for the memoised baseline
    ops: dict


class CodeResult(NamedTuple):
    codes: dict         # symbol -> bit string
    total_bits: int
    ops: dict


# ---- validation ---------------------------------------------------------------------
def check_text(text, what="text"):
    if not isinstance(text, str):
        raise RadioInputError(f"{what} must be a string, got {type(text).__name__}")


def check_pattern(pattern):
    check_text(pattern, "pattern")
    if pattern == "":
        raise RadioInputError("pattern must not be empty")


def _ops(pre, select, **extra):
    d = {"total": pre + select, "pre": pre, "select": select}
    d.update(extra)
    return d


# ---- (a) phrase search -------------------------------------------------------------
def naive_search(text, pattern):
    """Baseline: try every start position, compare left to right until a mismatch."""
    check_text(text)
    check_pattern(pattern)
    n, m = len(text), len(pattern)
    pos, cmp = [], 0
    for i in range(n - m + 1):
        j = 0
        while j < m:
            cmp += 1
            if text[i + j] != pattern[j]:
                break
            j += 1
        if j == m:
            pos.append(i)
    return SearchResult(pos, _ops(0, cmp, cmp=cmp))


def failure_table(pattern):
    """fail[i] = length of the longest proper border of pattern[:i + 1].
    Returns (fail, character comparisons made while building it)."""
    m = len(pattern)
    fail = [0] * m
    k, cmp = 0, 0
    for i in range(1, m):
        while True:
            cmp += 1
            if pattern[i] == pattern[k]:
                k += 1
                break
            if k == 0:
                break
            k = fail[k - 1]
        fail[i] = k
    return fail, cmp


def kmp_search(text, pattern):
    """Primary: Knuth-Morris-Pratt. O(N + m); the text pointer never moves back."""
    check_text(text)
    check_pattern(pattern)
    m = len(pattern)
    fail, build = failure_table(pattern)
    pos, cmp, q = [], 0, 0
    for i, c in enumerate(text):
        while True:
            cmp += 1
            if c == pattern[q]:
                q += 1
                break
            if q == 0:
                break
            q = fail[q - 1]
        if q == m:                      # full match; keep the longest border so overlaps are found
            pos.append(i - m + 1)
            q = fail[m - 1]
    return SearchResult(pos, _ops(build, cmp, table=m, build_cmp=build, text_cmp=cmp))


def search_many(algo, text, patterns):
    """Run one single-pattern search per pattern. patterns: list of str, or of (str, count)."""
    check_text(text)
    positions, per, total = [], [], {}
    for p in patterns:
        r = algo(text, p[0] if isinstance(p, (tuple, list)) else p)
        positions.append(r.positions)
        per.append(r.ops)
        for k, v in r.ops.items():
            total[k] = total.get(k, 0) + v
    return ManyResult(positions, total, per)


# ---- (b) report comparison ---------------------------------------------------------
def edit_dp(a, b):
    """Primary: table of prefix distances with traceback. O(n * p) time and space."""
    check_text(a, "report a")
    check_text(b, "report b")
    n, p = len(a), len(b)
    d = [[0] * (p + 1) for _ in range(n + 1)]
    for j in range(p + 1):
        d[0][j] = j
    for i in range(n + 1):
        d[i][0] = i
    for i in range(1, n + 1):
        ai, row, prev = a[i - 1], d[i], d[i - 1]
        for j in range(1, p + 1):
            best = prev[j - 1] + (ai != b[j - 1])
            x = prev[j] + 1
            if x < best:
                best = x
            x = row[j - 1] + 1
            if x < best:
                best = x
            row[j] = best
    script = _traceback(a, b, d)
    cells = (n + 1) * (p + 1)
    return EditResult(d[n][p], script, _ops(0, cells, cells=cells, trace=len(script)))


def _traceback(a, b, d):
    i, j, out = len(a), len(b), []
    while i > 0 or j > 0:
        if i > 0 and j > 0 and d[i][j] == d[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            out.append(("keep" if a[i - 1] == b[j - 1] else "replace", i - 1, j - 1))
            i -= 1
            j -= 1
        elif i > 0 and d[i][j] == d[i - 1][j] + 1:
            out.append(("delete", i - 1, j))
            i -= 1
        else:
            out.append(("insert", i, j - 1))
            j -= 1
    out.reverse()
    return out


def edit_memo(a, b):
    """Baseline: top-down recursion with a memo table. Recursion depth reaches n + p, so it
    raises RecursionError on long reports; callers record that as a failed run."""
    check_text(a, "report a")
    check_text(b, "report b")
    memo = {}
    cnt = {"calls": 0, "cells": 0}

    def f(i, j):
        cnt["calls"] += 1
        key = (i, j)
        if key in memo:
            return memo[key]
        cnt["cells"] += 1
        if i == 0:
            v = j
        elif j == 0:
            v = i
        else:
            v = min(f(i - 1, j) + 1, f(i, j - 1) + 1, f(i - 1, j - 1) + (a[i - 1] != b[j - 1]))
        memo[key] = v
        return v

    dist = f(len(a), len(b))
    return EditResult(dist, None, _ops(0, cnt["calls"] + cnt["cells"],
                                       calls=cnt["calls"], cells=cnt["cells"]))


def check_script(a, b, script, distance):
    """Invariant on every output: applying the script to a gives b, and its cost is the distance."""
    ia = ib = cost = 0
    for op, i, j in script:
        if op in ("keep", "replace"):
            ok = (ia < len(a) and ib < len(b) and (i, j) == (ia, ib)
                  and (a[ia] == b[ib]) == (op == "keep"))
            ia, ib, cost = ia + 1, ib + 1, cost + (op == "replace")
        elif op == "delete":
            ok = ia < len(a) and (i, j) == (ia, ib)
            ia, cost = ia + 1, cost + 1
        elif op == "insert":
            ok = ib < len(b) and (i, j) == (ia, ib)
            ib, cost = ib + 1, cost + 1
        else:
            ok = False
        if not ok:
            raise RadioInputError(f"invalid edit script step {(op, i, j)!r}")
    if ia != len(a) or ib != len(b) or cost != distance:
        raise RadioInputError("edit script does not turn report a into report b at the distance")


# ---- (c) prefix code ---------------------------------------------------------------
class MinHeap:
    """Binary min-heap with operation counts (comparisons; moves, a swap counts as 2)."""

    def __init__(self):
        self.a = []
        self.cmp = 0
        self.moves = 0

    def __len__(self):
        return len(self.a)

    def push(self, item):
        a = self.a
        a.append(item)
        self.moves += 1
        i = len(a) - 1
        while i > 0:
            p = (i - 1) // 2
            self.cmp += 1
            if a[i] < a[p]:
                a[i], a[p] = a[p], a[i]
                self.moves += 2
                i = p
            else:
                break

    def pop(self):
        a = self.a
        top, last = a[0], a.pop()
        if a:
            a[0] = last
            self.moves += 1
            i, n = 0, len(a)
            while True:
                l, r, m = 2 * i + 1, 2 * i + 2, i
                if l < n:
                    self.cmp += 1
                    if a[l] < a[m]:
                        m = l
                if r < n:
                    self.cmp += 1
                    if a[r] < a[m]:
                        m = r
                if m == i:
                    break
                a[i], a[m] = a[m], a[i]
                self.moves += 2
                i = m
        return top


def huffman_code(text):
    """Primary: Huffman's algorithm with a binary heap. O(N + s log s), s = distinct symbols."""
    check_text(text)
    freq = {}
    for c in text:
        freq[c] = freq.get(c, 0) + 1
    counted = len(text)
    symbols = sorted(freq)
    if not symbols:
        return CodeResult({}, 0, _ops(counted, 0, heap_cmp=0, heap_moves=0, assign=0, symbols=0))
    if len(symbols) == 1:
        s = symbols[0]
        return CodeResult({s: "0"}, freq[s], _ops(counted, 1, heap_cmp=0, heap_moves=0,
                                                  assign=1, symbols=1))
    nodes = []                                    # (left, right, symbol); leaves have left = -1
    heap = MinHeap()
    for s in symbols:
        nodes.append((-1, -1, s))
        heap.push((freq[s], s, len(nodes) - 1))
    while len(heap) > 1:
        f1, m1, i1 = heap.pop()                   # first popped gets bit 0
        f2, m2, i2 = heap.pop()
        nodes.append((i1, i2, None))
        heap.push((f1 + f2, min(m1, m2), len(nodes) - 1))
    root = heap.pop()[2]
    codes, stack, steps = {}, [(root, "")], 0
    while stack:
        idx, prefix = stack.pop()
        steps += 1
        left, right, sym = nodes[idx]
        if sym is not None:
            codes[sym] = prefix
        else:
            stack.append((right, prefix + "1"))
            stack.append((left, prefix + "0"))
    bits = sum(freq[s] * len(codes[s]) for s in symbols)
    return CodeResult(codes, bits, _ops(counted, heap.cmp + heap.moves + steps,
                                        heap_cmp=heap.cmp, heap_moves=heap.moves,
                                        assign=steps, symbols=len(symbols)))


def fixed_length_code(text):
    """Baseline: every symbol gets ceil(log2 s) bits (at least 1), symbols in sorted order."""
    check_text(text)
    seen = {}
    for c in text:
        if c not in seen:
            seen[c] = True
    symbols = sorted(seen)
    width = max(1, (len(symbols) - 1).bit_length()) if symbols else 0
    codes = {s: format(k, f"0{width}b") for k, s in enumerate(symbols)}
    return CodeResult(codes, width * len(text), _ops(len(text), len(symbols), width=width,
                                                     symbols=len(symbols)))


def encode(text, codes):
    check_text(text)
    try:
        return "".join(codes[c] for c in text)
    except KeyError as e:
        raise RadioInputError(f"symbol {e.args[0]!r} has no code") from None


def decode(bits, codes):
    check_text(bits, "bits")
    inverse = {v: k for k, v in codes.items()}
    out, cur = [], ""
    for b in bits:
        if b not in "01":
            raise RadioInputError(f"not a bit: {b!r}")
        cur += b
        if cur in inverse:
            out.append(inverse[cur])
            cur = ""
    if cur:
        raise RadioInputError("bit string ends inside a code word")
    return "".join(out)


def kraft_sum(codes):
    return sum((Fraction(1, 2 ** len(c)) for c in codes.values()), Fraction(0))


def check_code(codes):
    """Invariant on every output: binary, non-empty words, prefix-free."""
    words = sorted(codes.values())
    for w in words:
        if w == "" or set(w) - {"0", "1"}:
            raise RadioInputError(f"bad code word {w!r}")
    for x, y in zip(words, words[1:]):
        if y.startswith(x):
            raise RadioInputError(f"code is not prefix-free: {x!r} is a prefix of {y!r}")


# ---- data and pooling helpers ------------------------------------------------------
def pool_texts(texts):
    """Pooling (Section 4.3): logs are joined by one underscore."""
    return "_".join(texts)


def pool_reports(pairs):
    """Join the report_a's and the report_b's of consecutive cases, each by one underscore."""
    return "_".join(p[0] for p in pairs), "_".join(p[1] for p in pairs)


def read_radio_tables(cache_dir):
    """The three radio tables as DataFrames of strings (no NA or number conversion, so a
    pattern such as NA or 007 is kept as written)."""
    import pandas as pd
    kw = dict(dtype=str, keep_default_na=False)
    return tuple(pd.read_csv(Path(cache_dir) / f"{name}.csv", **kw)
                 for name in ("radio_log", "radio_patterns", "radio_reports"))


def logs_by_case(df):
    """{case_id: log}: the parts of each case joined in part order."""
    parts = {}
    for r in df.itertuples(index=False):
        parts.setdefault(r.case_id, []).append((int(r.part), r.text))
    return {cid: "".join(t for _, t in sorted(ps)) for cid, ps in parts.items()}


def patterns_by_case(df):
    """{case_id: [(pattern, expected_count), ...]} in pattern_no order."""
    out = {}
    for r in df.itertuples(index=False):
        out.setdefault(r.case_id, []).append((int(r.pattern_no), r.pattern, int(r.count)))
    return {cid: [(p, c) for _, p, c in sorted(v)] for cid, v in out.items()}


def reports_by_case(df):
    """{case_id: (report_a, report_b)}."""
    return {r.case_id: (r.report_a, r.report_b) for r in df.itertuples(index=False)}