"""Module E experiments: scaling of phrase search (ordinary text and the periodic trap), edit
distance and Huffman code; quality per sample case.

  uv run python src/experiments/exp_radio.py            full run, writes results_E.csv, fit_E.txt
  uv run python src/experiments/exp_radio.py --smoke    tiny sizes, prints rows, writes no files
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # makes src/ importable

import math
import tracemalloc
import loader
from config import CACHE, RESULTS
from harness import time_it, log_row, reset_module
from stats import loglog_fit
from modules.radio import (naive_search, kmp_search, search_many, edit_dp, edit_memo, check_script,
                           huffman_code, fixed_length_code, encode, decode, check_code, pool_texts,
                           pool_reports, read_radio_tables, logs_by_case, patterns_by_case,
                           reports_by_case)

SMOKE = "--smoke" in sys.argv
SIZES_N = [6250, 12500, 25000, 50000, 100000]          # ordinary search and Huffman: log length N
SIZES_TRAP = [3500, 7000, 14000, 28000, 56000]         # trap search: prefixes of the 2-49 log
SIZES_EDIT = [63, 125, 250, 500, 1000]                 # edit distance: n = p
if SMOKE:
    SIZES_N, SIZES_TRAP, SIZES_EDIT = [200, 400, 800, 1600, 3200], [100, 200, 400, 800, 1600], \
        [30, 60, 120, 240, 520]
PATTERN_CASE = "1-40"                                  # its six patterns are searched in the pooled log
TRAP_CASE = "2-49"
MEMO_QUALITY_MAX = 400                                 # run the memo baseline per case only if n + p <= this

SEARCH_ALGOS = {"KMP": kmp_search, "Naive-scan": naive_search}
CODE_ALGOS = {"Huffman-heap": huffman_code, "Fixed-length": fixed_length_code}
lines = []                                             # lines of fit_E.txt


def log(**row):
    if SMOKE:
        print("  row:", {k: (round(v, 6) if isinstance(v, float) else v) for k, v in row.items()
                         if k not in ("module", "note")}, "|", row.get("note", "")[:90])
    else:
        log_row(module="E", **row)


def note_of(ops, **extra):
    d = dict(ops)
    d.update(extra)
    return ";".join(f"{k}={v}" for k, v in d.items())


def peak_memory(fn, *args):
    tracemalloc.start()
    fn(*args)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return peak


def fit_line(label, pts):
    """pts: list of (size, seconds). Same fit and extrapolation check as modules A to D."""
    if len(pts) < 5:
        return f"{label}: only {len(pts)} sizes finished; no growth fit (needs 5)"
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    slope, ci, r2, _ = loglog_fit(xs, ys)
    a, _, _, b = loglog_fit(xs[:4], ys[:4])
    err = abs(math.exp(b + a * math.log(xs[-1])) - ys[-1]) / ys[-1]
    return (f"{label}: slope={slope:.3f} +/- {ci:.3f} (95% CI) R2={r2:.4f} "
            f"prediction error at size {xs[-1]}: {err:.1%}")


def load_data():
    log_df, pat_df, rep_df = read_radio_tables(CACHE)
    ids = list(loader.sample_cases()["case_id"])
    return ids, logs_by_case(log_df), patterns_by_case(pat_df), reports_by_case(rep_df)


# ---- (a) phrase search: scaling -----------------------------------------------------------
def search_series(exp, text_full, sizes, patterns, prefix):
    assert sizes[-1] <= len(text_full), f"{exp}: need {sizes[-1]} characters, have {len(text_full)}"
    data = {k: [] for k in SEARCH_ALGOS}
    last = {}
    for n in sizes:
        text, res = text_full[:n], {}
        for name, fn in SEARCH_ALGOS.items():
            med, iqr, r = time_it(search_many, fn, text, patterns)
            if med is None:
                log(experiment=exp, algorithm=name, instance=f"{prefix}{n}", size=n, status="DNF")
                continue
            mem = peak_memory(search_many, fn, text, patterns)
            matches = sum(len(p) for p in r.positions)
            log(experiment=exp, algorithm=name, instance=f"{prefix}{n}", size=n, size2=matches,
                time_s=med, time_iqr_s=iqr, ops=r.ops["total"], mem_bytes=mem, status="OK",
                note=note_of(r.ops, patterns=len(patterns), matches=matches))
            data[name].append((n, med))
            res[name] = r
            print(f"{exp:14s} {name:10s} N={n:6d} time={med:.5f}s ops={r.ops['total']}")
        if len(res) == 2:
            assert res["KMP"].positions == res["Naive-scan"].positions, f"{exp}: positions differ at N={n}"
        last = res
    for name, pts in data.items():
        lines.append(fit_line(f"{exp} {name} time vs N", pts))
    n = sizes[-1]
    if len(last) == 2:
        k, v = last["KMP"], last["Naive-scan"]
        t = {name: data[name][-1][1] for name in SEARCH_ALGOS if data[name]}
        lines.append(f"{exp} at N={n}: Naive-scan comparisons={v.ops['select']} "
                     f"KMP text comparisons={k.ops['select']} KMP table comparisons={k.ops['pre']}")
        lines.append(f"{exp} at N={n}: Naive-scan / KMP operations (select) = "
                     f"{v.ops['select'] / k.ops['select']:.2f}; per pattern N-multiples: "
                     f"naive {v.ops['select'] / n:.2f} N, KMP {k.ops['select'] / n:.2f} N")
        if len(t) == 2:
            lines.append(f"{exp} at N={n}: time KMP={t['KMP']:.4f}s Naive-scan={t['Naive-scan']:.4f}s "
                         f"Naive-scan / KMP = {t['Naive-scan'] / t['KMP']:.2f}")
        longest = max(range(len(patterns)), key=lambda i: len(patterns[i][0]))
        lines.append(f"{exp} at N={n}: longest pattern (length {len(patterns[longest][0])}) alone: "
                     f"Naive-scan comparisons={v.per_pattern[longest]['select']} "
                     f"KMP text comparisons={k.per_pattern[longest]['select']}")


def search_quality(ids, logs, pats):
    """Every sample case: all six patterns, both algorithms, counts against the claimed counts."""
    ok_total = zero = total = 0
    for cid in ids:
        res = {name: search_many(fn, logs[cid], pats[cid]) for name, fn in SEARCH_ALGOS.items()}
        want = [c for _, c in pats[cid]]
        agree = res["KMP"].positions == res["Naive-scan"].positions
        for name, r in res.items():
            got = [len(p) for p in r.positions]
            ok = agree and got == want
            log(experiment="search_quality", algorithm=name, instance=cid, size=len(logs[cid]),
                size2=len(want), ops=r.ops["total"], status="OK" if ok else "FAIL",
                note=note_of(r.ops, counts_ok=got == want, agree=agree, zero_patterns=want.count(0)))
        ok_total += sum(a == b for a, b in zip([len(p) for p in res["KMP"].positions], want))
        zero += want.count(0)
        total += len(want)
        print(cid, "search quality done")
    lines.append(f"search_quality: KMP matches the claimed count on {ok_total} of {total} patterns "
                 f"({zero} have count 0)")


# ---- (b) edit distance --------------------------------------------------------------------
def edit_scaling(ids, reps):
    big_a, big_b = pool_reports([reps[c] for c in ids])
    assert SIZES_EDIT[-1] <= min(len(big_a), len(big_b))
    dp_pts, memo_pts, done_memo = [], [], {}
    for n in SIZES_EDIT:
        a, b = big_a[:n], big_b[:n]
        med, iqr, r = time_it(edit_dp, a, b)
        if med is None:
            log(experiment="edit_scaling", algorithm="Edit-DP", instance=f"pool{n}", size=n, size2=n,
                status="DNF")
            continue
        check_script(a, b, r.script, r.distance)
        mem = peak_memory(edit_dp, a, b)
        log(experiment="edit_scaling", algorithm="Edit-DP", instance=f"pool{n}", size=n, size2=n,
            time_s=med, time_iqr_s=iqr, ops=r.ops["total"], mem_bytes=mem, status="OK",
            note=note_of(r.ops, distance=r.distance, script_len=len(r.script)))
        dp_pts.append((n, med, r))
        print(f"edit_scaling   Edit-DP    n={n:5d} time={med:.5f}s cells={r.ops['cells']} d={r.distance}")
        try:
            mmed, miqr, mr = time_it(edit_memo, a, b)
        except RecursionError:
            log(experiment="edit_scaling", algorithm="Edit-memo", instance=f"pool{n}", size=n, size2=n,
                status="FAIL", note=f"RecursionError: depth about n+p={2 * n} exceeds the recursion "
                                    f"limit {sys.getrecursionlimit()}")
            print(f"edit_scaling   Edit-memo  n={n:5d} RecursionError (limit {sys.getrecursionlimit()})")
            continue
        assert mr.distance == r.distance, f"memo and DP distances differ at n={n}"
        mmem = peak_memory(edit_memo, a, b)
        log(experiment="edit_scaling", algorithm="Edit-memo", instance=f"pool{n}", size=n, size2=n,
            time_s=mmed, time_iqr_s=miqr, ops=mr.ops["total"], mem_bytes=mmem, status="OK",
            note=note_of(mr.ops, distance=mr.distance))
        memo_pts.append((n, mmed))
        done_memo[n] = (mmed, mr, med, r)
        print(f"edit_scaling   Edit-memo  n={n:5d} time={mmed:.5f}s calls={mr.ops['calls']} "
              f"cells={mr.ops['cells']}")
    lines.append(fit_line("edit_scaling Edit-DP time vs n", [(n, t) for n, t, _ in dp_pts]))
    lines.append(fit_line("edit_scaling Edit-memo time vs n", memo_pts))
    if dp_pts:
        n, t, r = dp_pts[-1]
        lines.append(f"edit_scaling at n={n}: Edit-DP cells={r.ops['cells']} time={t:.4f}s")
    lines.append(f"edit_scaling: Edit-memo finished sizes {sorted(done_memo)}; failed sizes "
                 f"{[n for n in SIZES_EDIT if n not in done_memo]} (recursion limit "
                 f"{sys.getrecursionlimit()})")
    for n, (mt, mr, dt, dr) in sorted(done_memo.items()):
        lines.append(f"edit_scaling at n={n}: memo cells={mr.ops['cells']} (DP cells "
                     f"{dr.ops['cells']}) calls/cells={mr.ops['calls'] / mr.ops['cells']:.2f} "
                     f"time memo / DP = {mt / dt:.2f}")


def edit_quality(ids, reps):
    bounds = loader.sample_cases().set_index("case_id")["edit_bound"]
    equal = below = 0
    for cid in ids:
        a, b = reps[cid]
        r = edit_dp(a, b)
        check_script(a, b, r.script, r.distance)
        bound = int(bounds[cid])
        within = r.distance <= bound
        equal += r.distance == bound
        below += r.distance < bound
        log(experiment="edit_quality", algorithm="Edit-DP", instance=cid, size=len(a), size2=len(b),
            ops=r.ops["total"], status="OK" if within else "FAIL",
            note=note_of(r.ops, distance=r.distance, edit_bound=bound, within_bound=within,
                         script_ok=True))
        if len(a) + len(b) <= MEMO_QUALITY_MAX:
            m = edit_memo(a, b)
            log(experiment="edit_quality", algorithm="Edit-memo", instance=cid, size=len(a), size2=len(b),
                ops=m.ops["total"], status="OK" if m.distance == r.distance else "FAIL",
                note=note_of(m.ops, distance=m.distance, agrees_with_dp=m.distance == r.distance))
        print(cid, "edit quality done")
    lines.append(f"edit_quality: distance <= edit_bound on {equal + below} of {len(ids)} cases "
                 f"(equal on {equal}, below on {below})")


# ---- (c) prefix code ----------------------------------------------------------------------
def code_series(logs_by_id, ids):
    pooled = pool_texts([logs_by_id[c] for c in ids])
    assert SIZES_N[-1] <= len(pooled)
    data = {k: [] for k in CODE_ALGOS}
    sel_ops, ratios = [], []
    for n in SIZES_N:
        text, res = pooled[:n], {}
        for name, fn in CODE_ALGOS.items():
            med, iqr, r = time_it(fn, text)
            if med is None:
                log(experiment="code_scaling", algorithm=name, instance=f"pool{n}", size=n, status="DNF")
                continue
            check_code(r.codes)
            mem = peak_memory(fn, text)
            log(experiment="code_scaling", algorithm=name, instance=f"pool{n}", size=n,
                size2=r.ops["symbols"], time_s=med, time_iqr_s=iqr, ops=r.ops["total"], mem_bytes=mem,
                status="OK", note=note_of(r.ops, bits=r.total_bits))
            data[name].append((n, med))
            res[name] = r
            print(f"code_scaling   {name:12s} N={n:6d} time={med:.5f}s ops={r.ops['total']} bits={r.total_bits}")
        if len(res) == 2:
            h, f = res["Huffman-heap"], res["Fixed-length"]
            sel_ops.append((n, h.ops["select"]))
            ratios.append((n, h.total_bits / f.total_bits))
    for name, pts in data.items():
        lines.append(fit_line(f"code_scaling {name} time vs N", pts))
    if all(data[k] for k in data):
        n = SIZES_N[-1]
        lines.append(f"code_scaling at N={n}: time Huffman-heap={data['Huffman-heap'][-1][1]:.4f}s "
                     f"Fixed-length={data['Fixed-length'][-1][1]:.4f}s "
                     f"Huffman / Fixed = {data['Huffman-heap'][-1][1] / data['Fixed-length'][-1][1]:.2f}")
    lines.append("code_scaling Huffman heap+assign operations (select) by N: "
                 + ", ".join(f"{n}:{o}" for n, o in sel_ops))
    lines.append("code_scaling Huffman bits / fixed-length bits by N: "
                 + ", ".join(f"{n}:{r:.3f}" for n, r in ratios))


def code_quality(ids, logs):
    worst, ratio_249 = 0.0, None
    for cid in ids:
        text = logs[cid]
        h, f = huffman_code(text), fixed_length_code(text)
        check_code(h.codes)
        trip = decode(encode(text, h.codes), h.codes) == text
        ratio = h.total_bits / f.total_bits
        worst = max(worst, ratio)
        if cid == TRAP_CASE:
            ratio_249 = ratio
        ok = trip and h.total_bits <= f.total_bits
        for name, r in (("Huffman-heap", h), ("Fixed-length", f)):
            log(experiment="code_quality", algorithm=name, instance=cid, size=len(text),
                size2=r.ops["symbols"], ops=r.ops["total"], status="OK" if ok else "FAIL",
                note=note_of(r.ops, bits=r.total_bits, ratio=f"{r.total_bits / f.total_bits:.4f}",
                             prefix_free=True, roundtrip=trip))
        print(cid, "code quality done")
    lines.append(f"code_quality: largest Huffman / fixed-length bits ratio over the sample = {worst:.4f}; "
                 f"on {TRAP_CASE} = {ratio_249}")


if __name__ == "__main__":
    if not SMOKE:
        reset_module("E")
    ids, logs, pats, reps = load_data()
    pooled = pool_texts([logs[c] for c in ids])
    search_series("search_ordinary", pooled, SIZES_N, pats[PATTERN_CASE], "pool")
    search_series("search_trap", logs[TRAP_CASE], SIZES_TRAP, pats[TRAP_CASE], "trap")
    search_quality(ids, logs, pats)
    edit_scaling(ids, reps)
    edit_quality(ids, reps)
    code_series(logs, ids)
    code_quality(ids, logs)
    text = "\n".join(lines) + "\n"
    if SMOKE:
        print("\n--smoke: nothing written\n" + text)
    else:
        (RESULTS / "fit_E.txt").write_text(text, encoding="utf-8")
        print("\n" + text)