import random
import modules.radio as R
from modules.radio import naive_search, kmp_search, edit_dp, huffman_code, RadioInputError
from reference import (search_bruteforce, edit_distance_reference, edit_script_reference,
                       huffman_reference)
from test_radio import rand_text, rand_pattern


# ---- (a) search: broken copies of the matching loop --------------------------------------
def search_with_bug(text, pattern, bug):
    n, m = len(text), len(pattern)
    stop = n - m if bug == "last_window" else n - m + 1          # fault: the last start is never tried
    out, i = [], 0
    while i < stop:
        if text[i:i + m] == pattern:
            out.append(i)
            i += m if bug == "no_overlap" else 1                  # fault: skips past a match, loses overlaps
        else:
            i += 1
    return out


def kmp_with_zero_table(text, pattern):
    """fault: failure table left at zero, so every mismatch restarts at pattern[0]."""
    m, fail, q, out = len(pattern), [0] * len(pattern), 0, []
    for i, c in enumerate(text):
        while True:
            if c == pattern[q]:
                q += 1
                break
            if q == 0:
                break
            q = fail[q - 1]
        if q == m:
            out.append(i - m + 1)
            q = fail[m - 1]
    return out


def search_check_fails(solver):
    """The reference check used by the real tests: compare with the brute-force positions."""
    rng = random.Random(84)
    for _ in range(500):
        text, pat = rand_text(rng), rand_pattern(rng)
        if solver(text, pat) != search_bruteforce(text, pat):
            return True
    return False


def test_real_searchers_pass_check():
    assert not search_check_fails(lambda t, p: naive_search(t, p).positions)
    assert not search_check_fails(lambda t, p: kmp_search(t, p).positions)


def test_fault_overlaps_lost_is_caught():
    assert search_check_fails(lambda t, p: search_with_bug(t, p, "no_overlap"))


def test_fault_last_window_missed_is_caught():
    assert search_check_fails(lambda t, p: search_with_bug(t, p, "last_window"))


def test_fault_wrong_failure_table_is_caught():
    assert search_check_fails(kmp_with_zero_table)


# ---- (b) edit distance: broken copies of the table fill ----------------------------------
def edit_with_bug(a, b, bug):
    n, p = len(a), len(b)
    d = [[0] * (p + 1) for _ in range(n + 1)]
    for j in range(p + 1):
        d[0][j] = j
    for i in range(1, n + 1):
        d[i][0] = 0 if bug == "boundary" else i                   # fault: deleting a prefix is free
    sub = 2 if bug == "replace_cost" else 1                       # fault: a replacement costs 2
    for i in range(1, n + 1):
        for j in range(1, p + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1,
                          d[i - 1][j - 1] + (0 if a[i - 1] == b[j - 1] else sub))
    return d[n][p]


def edit_check_fails(solver):
    rng = random.Random(84)
    for _ in range(300):
        a, b = rand_text(rng, 10, "ABC_"), rand_text(rng, 10, "ABC_")
        if solver(a, b) != edit_distance_reference(a, b):
            return True
    return False


def script_with_delete_first(a, b):
    """fault: traceback tries delete before the diagonal step (wrong tie rule)."""
    n, p = len(a), len(b)
    d = [[0] * (p + 1) for _ in range(n + 1)]
    for j in range(p + 1):
        d[0][j] = j
    for i in range(n + 1):
        d[i][0] = i
    for i in range(1, n + 1):
        for j in range(1, p + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
    i, j, out = n, p, []
    while i > 0 or j > 0:
        if i > 0 and d[i][j] == d[i - 1][j] + 1:
            out.append(("delete", i - 1, j)); i -= 1
        elif i > 0 and j > 0 and d[i][j] == d[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            out.append(("keep" if a[i - 1] == b[j - 1] else "replace", i - 1, j - 1)); i -= 1; j -= 1
        else:
            out.append(("insert", i, j - 1)); j -= 1
    return out[::-1]


def script_check_fails(solver):
    rng = random.Random(84)
    for _ in range(300):
        a, b = rand_text(rng, 8, "ABC_"), rand_text(rng, 8, "ABC_")
        if solver(a, b) != edit_script_reference(a, b):
            return True
    return False


def test_real_edit_dp_passes_checks():
    assert not edit_check_fails(lambda a, b: edit_dp(a, b).distance)
    assert not script_check_fails(lambda a, b: edit_dp(a, b).script)


def test_fault_wrong_boundary_is_caught():
    assert edit_check_fails(lambda a, b: edit_with_bug(a, b, "boundary"))


def test_fault_replace_cost_is_caught():
    assert edit_check_fails(lambda a, b: edit_with_bug(a, b, "replace_cost"))


def test_fault_wrong_traceback_tie_rule_is_caught():
    assert script_check_fails(script_with_delete_first)


# ---- (c) Huffman: broken copies of the merge loop ----------------------------------------
def huffman_with_bug(text, bug):
    freq = {}
    for c in text:
        freq[c] = freq.get(c, 0) + 1
    if len(freq) == 1:
        s = next(iter(freq))
        return freq[s], {s: "0"}
    items = [(f, s, s) for s, f in sorted(freq.items())]          # (count, smallest symbol, subtree)
    while len(items) > 1:
        if bug == "largest":                                      # fault: merges the two largest
            items.sort(key=lambda t: (-t[0], t[1]))
        elif bug == "tie_desc":                                   # fault: ties go to the larger symbol
            items.sort(key=lambda t: (t[0], [-ord(ch) for ch in t[1]]))
        else:
            items.sort(key=lambda t: (t[0], t[1]))
        x, y = items[0], items[1]
        merged = max(x[0], y[0]) if bug == "lose_weight" else x[0] + y[0]   # fault: weights not added
        items = items[2:] + [(merged, min(x[1], y[1]), (x[2], y[2]))]
    codes = {}

    def walk(node, prefix):
        if isinstance(node, str):
            codes[node] = prefix
        else:
            walk(node[0], prefix + "0")
            walk(node[1], prefix + "1")

    walk(items[0][2], "")
    return sum(freq[s] * len(c) for s, c in codes.items()), codes


def code_check_fails(solver):
    """Total length and exact codes must equal the reference (which fixes the tie rule)."""
    rng = random.Random(84)
    for _ in range(300):
        text = rand_text(rng, 40, "ABCDEF_-")
        if not text:
            continue
        freqs = {}
        for c in text:
            freqs[c] = freqs.get(c, 0) + 1
        if solver(text) != huffman_reference(freqs):
            return True
    return False


def test_real_huffman_passes_check():
    assert not code_check_fails(lambda t: (huffman_code(t).total_bits, huffman_code(t).codes))


def test_fault_merging_largest_is_caught():
    assert code_check_fails(lambda t: huffman_with_bug(t, "largest"))


def test_fault_weights_not_added_is_caught():
    assert code_check_fails(lambda t: huffman_with_bug(t, "lose_weight"))


def test_fault_wrong_tie_rule_is_caught():
    assert code_check_fails(lambda t: huffman_with_bug(t, "tie_desc"))


# ---- validation layer --------------------------------------------------------------------
def test_fault_missing_validation_is_caught(monkeypatch):
    monkeypatch.setattr(R, "check_pattern", lambda p: None)       # remove the validation layer
    try:
        R.naive_search("AAA", "")                                 # an empty pattern must be rejected
        rejected = False
    except RadioInputError:
        rejected = True
    assert not rejected                                           # without validation it slips through: fault detected