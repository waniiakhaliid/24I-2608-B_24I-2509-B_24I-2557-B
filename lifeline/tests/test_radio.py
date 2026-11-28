import math
import random
import pandas as pd
import pytest
import modules.radio as R
from modules.radio import (naive_search, kmp_search, failure_table, search_many, edit_dp, edit_memo,
                           check_script, huffman_code, fixed_length_code, encode, decode,
                           check_code, kraft_sum, MinHeap, pool_texts, pool_reports,
                           logs_by_case, patterns_by_case, reports_by_case,
                           read_radio_tables, RadioInputError)
from reference import (search_bruteforce, edit_distance_reference, edit_script_reference,
                       apply_script, huffman_reference, prefix_free_reference, kraft_reference,
                       entropy_bits_reference)
import loader
from config import CACHE

needs_cache = pytest.mark.skipif(not (CACHE / "radio_log.csv").exists(),
                                 reason="run src/build_cache.py first")
SEARCHERS = [naive_search, kmp_search]


def rand_text(rng, max_n=30, alphabet="AB_"):
    return "".join(rng.choice(alphabet) for _ in range(rng.randint(0, max_n)))


def rand_pattern(rng, max_m=5, alphabet="AB_"):
    return "".join(rng.choice(alphabet) for _ in range(rng.randint(1, max_m)))


# ---- (a) phrase search --------------------------------------------------------------
@pytest.mark.parametrize("solver", SEARCHERS)
def test_search_hand_examples(solver):
    assert solver("AAAA", "AA").positions == [0, 1, 2]                  # overlaps included
    assert solver("ABABAB", "ABAB").positions == [0, 2]
    assert solver("XYZ", "Q").positions == []
    assert solver("ABC", "ABC").positions == [0]
    assert solver("ABCABC", "C").positions == [2, 5]                    # match at the last position
    assert solver("A_B_A_", "_").positions == [1, 3, 5]                 # underscore is a symbol


@pytest.mark.parametrize("solver", SEARCHERS)
def test_search_boundaries(solver):
    assert solver("", "A").positions == []                              # empty log
    assert solver("AB", "ABC").positions == []                          # pattern longer than the log
    assert solver("A", "A").positions == [0]
    assert solver("AAAAAAAAAA", "AAAAAAAAAA").positions == [0]


@pytest.mark.parametrize("solver", SEARCHERS)
def test_search_bad_input_rejected(solver):
    for text, pat in (("ABC", ""), ("ABC", None), ("ABC", 5), (None, "A"), (123, "A"), (["A"], "A")):
        with pytest.raises(RadioInputError):
            solver(text, pat)


def test_failure_table():
    assert failure_table("ABABAC")[0] == [0, 0, 1, 2, 3, 0]
    assert failure_table("AAAA")[0] == [0, 1, 2, 3]
    assert failure_table("A")[0] == [0]
    assert failure_table("ABCD")[0] == [0, 0, 0, 0]


def test_naive_operation_count_by_hand():
    # starts 0 and 2 compare I,5,I then mismatch on A (4 each); start 1 mismatches at once (1)
    r = naive_search("I5I5I5", "I5IA")
    assert r.positions == [] and r.ops["cmp"] == 9 and r.ops["total"] == 9 and r.ops["pre"] == 0


def test_kmp_comparison_bound():
    rng = random.Random(84)
    for _ in range(200):
        text, pat = rand_text(rng, 60), rand_pattern(rng, 6)
        r = kmp_search(text, pat)
        assert r.ops["select"] <= 2 * len(text)                         # at most 2N text comparisons
        assert r.ops["pre"] <= 2 * len(pat)                             # at most 2m table comparisons
        assert r.ops["total"] == r.ops["pre"] + r.ops["select"]


def test_search_random_against_reference():
    rng = random.Random(84)
    for _ in range(500):
        text, pat = rand_text(rng), rand_pattern(rng)
        ref = search_bruteforce(text, pat)
        for fn in SEARCHERS:
            assert fn(text, pat).positions == ref


def test_search_many_sums_operations():
    text = "ABABABAB_ABAB"
    pats = ["AB", "BA", ("ABAB", 3)]                                   # plain or (pattern, count)
    for fn in SEARCHERS:
        r = search_many(fn, text, pats)
        assert r.positions == [search_bruteforce(text, "AB"), search_bruteforce(text, "BA"),
                               search_bruteforce(text, "ABAB")]
        assert r.ops["total"] == sum(o["total"] for o in r.per_pattern)
    with pytest.raises(RadioInputError):
        search_many(kmp_search, text, ["AB", ""])


def test_kmp_does_far_fewer_comparisons_on_a_periodic_log():
    text = "I5" * 2000
    pats = ["I5I5I5I5I5I5I5I5I5IA", "I5I5I5I5I5I5I5I5I5I5I5I5I5I5I5I5I5I5I5IA"]
    naive = search_many(naive_search, text, pats).ops["select"]
    kmp = search_many(kmp_search, text, pats).ops["select"]
    assert kmp <= 2 * len(text) * len(pats) and naive > 5 * kmp


# ---- (b) report comparison ----------------------------------------------------------
def test_edit_hand_examples():
    assert edit_dp("kitten", "sitting").distance == 3
    assert edit_dp("flaw", "lawn").distance == 2
    assert edit_dp("ABC", "ABC").distance == 0
    assert edit_dp("A", "B").script == [("replace", 0, 0)]
    assert edit_dp("AB", "B").script == [("delete", 0, 0), ("keep", 1, 0)]


def test_edit_script_prefers_diagonal_then_delete_then_insert():
    # two optimal scripts of cost 2 exist: replace, replace  or  delete, keep, insert
    assert edit_dp("AX", "XA").script == [("replace", 0, 0), ("replace", 1, 1)]


def test_edit_boundaries():
    r = edit_dp("", "")
    assert (r.distance, r.script) == (0, [])
    assert edit_dp("", "ABC").distance == 3 and [s[0] for s in edit_dp("", "ABC").script] == ["insert"] * 3
    assert edit_dp("ABC", "").distance == 3 and [s[0] for s in edit_dp("ABC", "").script] == ["delete"] * 3
    r = edit_dp("ABC", "ABC")
    assert [s[0] for s in r.script] == ["keep"] * 3


def test_edit_bad_input_rejected():
    for fn in (edit_dp, edit_memo):
        for a, b in (("A", None), (None, "A"), (5, "A"), ("A", ["A"])):
            with pytest.raises(RadioInputError):
                fn(a, b)


def test_edit_random_against_reference():
    rng = random.Random(84)
    for _ in range(300):
        a, b = rand_text(rng, 12, "ABC_"), rand_text(rng, 12, "ABC_")
        r = edit_dp(a, b)
        assert r.distance == edit_distance_reference(a, b)
        out, cost = apply_script(a, b, r.script)                         # independent script check
        assert out == b and cost == r.distance
        assert r.script == edit_script_reference(a, b)                   # the specified tie rule
        check_script(a, b, r.script, r.distance)
        assert r.ops["cells"] == (len(a) + 1) * (len(b) + 1) == r.ops["total"]


def test_edit_memo_matches_dp_and_counts():
    rng = random.Random(84)
    for _ in range(100):
        a, b = rand_text(rng, 15, "ABC_"), rand_text(rng, 15, "ABC_")
        m, d = edit_memo(a, b), edit_dp(a, b)
        assert m.distance == d.distance and m.script is None
        if a and b:                                                      # every table cell filled once
            assert m.ops["cells"] == (len(a) + 1) * (len(b) + 1)
        else:                                                            # an empty side stops at the first cell
            assert m.ops["cells"] == 1
        assert m.ops["calls"] >= m.ops["cells"]
        assert m.ops["total"] == m.ops["calls"] + m.ops["cells"]


def test_edit_memo_hits_the_recursion_limit_but_dp_does_not():
    a, b = "A" * 800, "B" * 800                                          # depth about n + p = 1600
    with pytest.raises(RecursionError):
        edit_memo(a, b)
    assert edit_dp(a, b).distance == 800


def test_check_script_rejects_bad_scripts():
    good = edit_dp("kitten", "sitting")
    check_script("kitten", "sitting", good.script, good.distance)
    bad_scripts = [good.script[:-1],                                     # incomplete
                   good.script + [("keep", 7, 7)],                       # runs past the end
                   [("keep", 0, 0)] + good.script[1:],                   # claims keep on k -> s
                   [("fly", 0, 0)]]
    for s in bad_scripts:
        with pytest.raises(RadioInputError):
            check_script("kitten", "sitting", s, good.distance)
    with pytest.raises(RadioInputError):
        check_script("kitten", "sitting", good.script, good.distance + 1)  # wrong cost


# ---- (c) prefix code ----------------------------------------------------------------
def test_huffman_hand_codes():
    r = huffman_code("AAAABBC")                  # C(1) and B(2) merge first; node(3) < A(4) gets bit 0
    assert r.codes == {"A": "1", "C": "00", "B": "01"} and r.total_bits == 10
    assert huffman_code("AABB").codes == {"A": "0", "B": "1"}            # tie on count: smaller symbol first
    assert huffman_code("ABCD").codes == {"A": "00", "B": "01", "C": "10", "D": "11"}
    assert huffman_code("-_").codes == {"-": "0", "_": "1"}              # '-' sorts before '_'


def test_huffman_single_symbol_and_empty():
    r = huffman_code("AAAA")
    assert r.codes == {"A": "0"} and r.total_bits == 4
    assert decode(encode("AAAA", r.codes), r.codes) == "AAAA"
    e = huffman_code("")
    assert e.codes == {} and e.total_bits == 0


def test_huffman_random_against_reference():
    rng = random.Random(84)
    for _ in range(300):
        text = rand_text(rng, 60, "ABCDEFG_-")
        freqs = {}
        for c in text:
            freqs[c] = freqs.get(c, 0) + 1
        r = huffman_code(text)
        bits, codes = huffman_reference(freqs)
        assert r.total_bits == bits and r.codes == codes                 # same length, same codes
        if text:
            assert prefix_free_reference(r.codes)
            check_code(r.codes)
            if len(freqs) > 1:
                assert kraft_reference(r.codes) == 1 == kraft_sum(r.codes)   # a full tree
                assert r.total_bits >= entropy_bits_reference(freqs) - 1e-9  # Shannon lower bound
                assert r.total_bits < entropy_bits_reference(freqs) + len(text)
            assert len(encode(text, r.codes)) == r.total_bits
            assert decode(encode(text, r.codes), r.codes) == text
            assert r.total_bits <= fixed_length_code(text).total_bits
        assert r.ops["total"] == r.ops["pre"] + r.ops["select"] and r.ops["pre"] == len(text)


def test_fixed_length_widths():
    for s, width in ((1, 1), (2, 1), (3, 2), (4, 2), (5, 3), (38, 6)):
        text = "".join(chr(65 + k) for k in range(s)) * 2
        r = fixed_length_code(text)
        assert r.ops["width"] == width and r.total_bits == width * len(text)
        assert len(set(r.codes.values())) == s
        check_code(r.codes)
        assert decode(encode(text, r.codes), r.codes) == text
    assert fixed_length_code("").total_bits == 0


def test_code_bad_input_rejected():
    for fn in (huffman_code, fixed_length_code):
        for bad in (None, 5, ["A"]):
            with pytest.raises(RadioInputError):
                fn(bad)
    codes = huffman_code("AAAABBC").codes
    with pytest.raises(RadioInputError):
        encode("AAZ", codes)                                             # symbol without a code
    with pytest.raises(RadioInputError):
        decode("0", codes)                                               # ends inside a code word
    with pytest.raises(RadioInputError):
        decode("012", codes)                                             # not a bit
    for bad_code in ({"A": "0", "B": "01"}, {"A": "", "B": "1"}, {"A": "0", "B": "x"}):
        with pytest.raises(RadioInputError):
            check_code(bad_code)


def test_heap_sorts():
    rng = random.Random(84)
    xs = [(rng.randint(0, 50), rng.choice("ABCDEF"), rng.randint(0, 50)) for _ in range(200)]
    h = MinHeap()
    for x in xs:
        h.push(x)
    assert [h.pop() for _ in xs] == sorted(xs)
    assert h.cmp > 0 and h.moves > 0


# ---- pooling and data helpers -------------------------------------------------------
def test_pool_texts_and_reports():
    assert pool_texts(["AB", "C", ""]) == "AB_C_"
    assert pool_texts(["AB"]) == "AB" and pool_texts([]) == ""
    assert pool_reports([("A1", "B1"), ("A2", "B2")]) == ("A1_A2", "B1_B2")


def test_pooled_counts_equal_sum_only_for_patterns_without_underscore():
    a, b = "XAB_", "_YAB"
    pooled = pool_texts([a, b])                                          # "XAB___YAB"
    for pat in ("AB", "X", "YA"):                                        # no underscore: cannot span the join
        assert len(kmp_search(pooled, pat).positions) == (len(search_bruteforce(a, pat))
                                                          + len(search_bruteforce(b, pat)))
    assert len(kmp_search(pooled, "__").positions) == 2                  # pooled count ...
    assert len(search_bruteforce(a, "__")) + len(search_bruteforce(b, "__")) == 0   # ... differs from the sum
    rng = random.Random(84)
    for _ in range(200):
        t1, t2, pat = rand_text(rng, 15, "AB_"), rand_text(rng, 15, "AB_"), rand_pattern(rng, 4, "AB")
        both = len(kmp_search(pool_texts([t1, t2]), pat).positions)
        assert both == len(search_bruteforce(t1, pat)) + len(search_bruteforce(t2, pat))


def test_logs_by_case_joins_parts_in_numeric_order():
    df = pd.DataFrame({"case_id": ["c1", "c1", "c1", "c2"], "part": ["10", "2", "1", "1"],
                       "text": ["C", "B", "A", "Z"]})
    assert logs_by_case(df) == {"c1": "ABC", "c2": "Z"}                  # 1, 2, 10 (not 1, 10, 2)
    pdf = pd.DataFrame({"case_id": ["c1", "c1"], "pattern_no": ["1", "0"], "pattern": ["BB", "AA"],
                        "count": ["3", "0"]})
    assert patterns_by_case(pdf) == {"c1": [("AA", 0), ("BB", 3)]}
    rdf = pd.DataFrame({"case_id": ["c1"], "report_a": ["NA"], "report_b": ["007"]})
    assert reports_by_case(rdf) == {"c1": ("NA", "007")}


# ---- sample data and trap -----------------------------------------------------------
@pytest.fixture(scope="module")
def radio():
    log_df, pat_df, rep_df = read_radio_tables(CACHE)
    return logs_by_case(log_df), patterns_by_case(pat_df), reports_by_case(rep_df)


@needs_cache
def test_sample_pattern_counts_match_claims(radio):
    logs, pats, _ = radio
    checked = 0
    for cid in loader.sample_cases()["case_id"]:
        for fn in SEARCHERS:
            r = search_many(fn, logs[cid], pats[cid])
            assert [len(p) for p in r.positions] == [c for _, c in pats[cid]], f"{cid} {fn.__name__}"
        checked += len(pats[cid])
    assert checked == 132


@needs_cache
def test_sample_edit_distance_within_bound_with_valid_scripts(radio):
    _, _, reps = radio
    bounds = loader.sample_cases().set_index("case_id")["edit_bound"]
    for cid, (a, b) in reps.items():
        r = edit_dp(a, b)
        assert r.distance <= bounds[cid], f"{cid}: distance {r.distance} > edit_bound {bounds[cid]}"
        out, cost = apply_script(a, b, r.script)
        assert out == b and cost == r.distance
        if len(a) + len(b) <= 300:
            assert edit_memo(a, b).distance == r.distance
        if len(a) <= 60:
            assert r.distance == edit_distance_reference(a, b)


@needs_cache
def test_sample_huffman_on_every_log(radio):
    logs, _, _ = radio
    for cid, text in logs.items():
        h, f = huffman_code(text), fixed_length_code(text)
        check_code(h.codes)
        assert decode(encode(text, h.codes), h.codes) == text
        assert h.total_bits <= f.total_bits, cid
        freqs = {}
        for c in text:
            freqs[c] = freqs.get(c, 0) + 1
        assert h.total_bits == huffman_reference(freqs)[0]
    assert len(set(logs["2-49"])) == 2 and huffman_code(logs["2-49"]).total_bits == len(logs["2-49"])


@needs_cache
def test_trap_case_is_costly_for_naive_but_not_for_kmp(radio):
    logs, pats, _ = radio
    text = logs["2-49"][:20000]
    naive = search_many(naive_search, text, pats["2-49"])
    kmp = search_many(kmp_search, text, pats["2-49"])
    assert naive.positions == kmp.positions
    assert naive.ops["select"] > 3 * kmp.ops["select"]
    assert all(o["select"] <= 2 * len(text) for o in kmp.per_pattern)    # KMP stays linear per pattern


@needs_cache
def test_pooled_sample_log_algorithms_agree(radio):
    logs, pats, _ = radio
    ids = list(loader.sample_cases()["case_id"])
    pooled = pool_texts([logs[c] for c in ids])[:6250]
    n = search_many(naive_search, pooled, pats["1-40"])
    k = search_many(kmp_search, pooled, pats["1-40"])
    assert n.positions == k.positions
    assert [search_bruteforce(pooled, p) for p, _ in pats["1-40"]] == k.positions