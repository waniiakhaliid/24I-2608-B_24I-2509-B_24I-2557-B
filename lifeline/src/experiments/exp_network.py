"""Module F experiments: Kruskal vs Prim, scaling with V at two densities, and the sample maps
on all 7 campaign days."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # makes src/ importable

import math
import tracemalloc
import loader
from config import RESULTS, RANDOM_SEED
from harness import time_it, log_row, reset_module
from stats import loglog_fit
from modules.network import kruskal, prim, case_inputs, random_cable_graph

SIZES = [250, 500, 1000, 2000, 4000]
SERIES = {"3V": lambda V: 3 * V, "sparse": lambda V: round(1.15 * V)}
NAMES = ("Kruskal", "Prim")


def _note(ops):
    return ";".join(f"{k}={v}" for k, v in ops.items())


def _fit_line(label, xs, ys, last):
    slope, ci, r2, _ = loglog_fit(xs, ys)
    a, _, _, b = loglog_fit(xs[:4], ys[:4])
    err = abs(math.exp(b + a * math.log(xs[-1])) - ys[-1]) / ys[-1]
    return (f"{label}: slope={slope:.3f} +/- {ci:.3f} (95% CI) R2={r2:.4f} "
            f"prediction error at V={last}: {err:.1%}")


def scaling():
    lines = []
    for tag, Ef in SERIES.items():
        t = {n: [] for n in NAMES}
        keep = {n: {} for n in NAMES}
        for V in SIZES:
            roads = random_cable_graph(V, Ef(V), RANDOM_SEED + V)    # seed = 84 + V
            E = len(roads)
            k0 = kruskal(V, roads, 0, ())
            p0 = prim(V, roads, 0, (), k0.reachable)
            assert k0.roads == p0.roads and k0.cost == p0.cost, "Kruskal and Prim disagree"
            assert len(k0.roads) == V - 1 and k0.reachable == V
            jobs = {"Kruskal": (kruskal, (V, roads, 0, ())),
                    "Prim": (prim, (V, roads, 0, (), V))}
            for name, (fn, args) in jobs.items():
                med, iqr, res = time_it(fn, *args)
                tracemalloc.start()
                fn(*args)
                mem = tracemalloc.get_traced_memory()[1]
                tracemalloc.stop()
                inst = f"{tag}_{V}"
                if med is None:
                    log_row(module="F", experiment=f"scaling_{tag}", algorithm=name, instance=inst,
                            size=V, size2=E, status="DNF", note=_note(res.ops))
                    continue
                log_row(module="F", experiment=f"scaling_{tag}", algorithm=name, instance=inst,
                        size=V, size2=E, time_s=med, time_iqr_s=iqr, ops=res.ops["total"],
                        mem_bytes=mem, status="OK", note=_note(res.ops))
                t[name].append((V, med))
                keep[name][V] = (med, res.ops, mem)
                print(f"{tag:6s} {name:8s} V={V:5d} E={E:6d} time={med:.5f}s "
                      f"ops={res.ops['total']} {_note(res.ops)}")
        for name in NAMES:
            if len(t[name]) == len(SIZES):
                lines.append(_fit_line(f"{tag} {name}", [p[0] for p in t[name]],
                                       [p[1] for p in t[name]], SIZES[-1]))
        if all(len(keep[n]) == len(SIZES) for n in NAMES):
            V = SIZES[-1]
            kt, ko, km = keep["Kruskal"][V]
            pt, po, pm = keep["Prim"][V]
            lines.append(f"{tag} Kruskal / Prim time at V={V}: {kt / pt:.2f}")
            lines.append(f"{tag} Kruskal / Prim total ops at V={V}: {ko['total'] / po['total']:.2f}; "
                         f"select only: {ko['select'] / po['select']:.2f}")
            lines.append(f"{tag} V={V} Kruskal sort ops {ko['sort']}, edges {ko['edges']}, "
                         f"find steps {ko['find_steps']}, unions {ko['unions']}; Prim adjacency "
                         f"{po['adjacency']}, edges {po['edges']}, pushes {po['pushes']}, "
                         f"pops {po['pops']}")
            lines.append(f"{tag} peak memory at V={V}: Kruskal {km} B, Prim {pm} B, "
                         f"ratio {km / pm:.2f}")
            fps = [keep["Kruskal"][v][1]["find_steps"] / keep["Kruskal"][v][1]["edges"]
                   for v in SIZES]
            fr = [keep["Kruskal"][v][1]["edges"] / keep["Kruskal"][v][1]["component_roads"]
                  for v in SIZES]
            lines.append(f"{tag} find steps per edge examined: min {min(fps):.2f} max {max(fps):.2f} "
                         f"(max/min {max(fps) / min(fps):.2f}); edges examined / roads in "
                         f"component: min {min(fr):.3f} max {max(fr):.3f}")
    return lines


def cases():
    """Every sample case on every day: both algorithms, identical layout, reachable component."""
    lines, alone, fails, n_rows, ratios, mst_share, frac = [], [], 0, 0, [], [], []
    for cid in loader.sample_cases()["case_id"]:
        case = loader.load_case(cid)
        total_cable = int(case["roads"]["cable"].sum())
        big = int(cid.split("-")[1]) >= 40                  # tiers L and X
        for day in range(1, 8):
            n, roads, closed = case_inputs(case, day)
            k = kruskal(n, roads, 0, closed)
            p = prim(n, roads, 0, closed, k.reachable)
            ok = (k.roads == p.roads and k.cost == p.cost and len(k.roads) == k.reachable - 1)
            status = "OK" if ok else "FAIL"
            fails += not ok
            n_rows += 1
            if k.reachable == 1:
                alone.append(f"{cid} day {day}")
            note = (f"day={day};reachable={k.reachable};layout_roads={len(k.roads)};"
                    f"cost={k.cost};open_roads={len(roads) - len(closed & {r[0] for r in roads})}")
            E_open = len(roads) - len(closed & {r[0] for r in roads})
            log_row(module="F", experiment="cases", algorithm="Kruskal", instance=cid, size=n,
                    size2=E_open, ops=k.ops["total"], status=status,
                    note=note + ";" + _note(k.ops))
            log_row(module="F", experiment="cases", algorithm="Prim", instance=cid, size=n,
                    size2=E_open, ops=p.ops["total"], status=status,
                    note=note + ";" + _note(p.ops))
            if big and day == 1:
                ratios.append(k.ops["total"] / p.ops["total"])
                mst_share.append(k.cost / total_cable)
                frac.append(k.ops["edges"] / k.ops["component_roads"])
        print(cid, "done")
    lines.append(f"quality: {n_rows} case-days, {fails} disagreements or invalid layouts")
    lines.append(f"HQ alone (V_r = 1) on {len(alone)} case-days: {', '.join(alone) or 'none'}")
    if ratios:
        lines.append(f"day 1, tier L and X: Kruskal / Prim total ops {min(ratios):.2f} to "
                     f"{max(ratios):.2f}; MST cable / all cable {min(mst_share):.1%} to "
                     f"{max(mst_share):.1%}; Kruskal edges examined / component roads "
                     f"{min(frac):.3f} to {max(frac):.3f}")
    return lines


if __name__ == "__main__":
    reset_module("F")
    out = scaling() + cases()
    (RESULTS / "fit_F.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n" + "\n".join(out))