"""Figures for the report, drawn from results/results.csv only (nothing typed in by hand).

  uv run python src/make_figures.py            writes results/figures/*.pdf
Needs matplotlib and pandas.
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
df = pd.read_csv(ROOT / "results" / "results.csv")
df = df[df.status == "OK"].copy()

BLUE, ORANGE, GREEN, GREY = "#1f5fbf", "#d4380d", "#2a8f5a", "#6b7788"
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8, "legend.fontsize": 7,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.alpha": .25, "figure.dpi": 150, "pdf.fonttype": 42})


def note(row, key):
    for part in str(row["note"]).split(";"):
        if part.startswith(key + "="):
            return float(part.split("=", 1)[1])
    return np.nan


def series(module, exp, algo):
    x = df[(df.module == module) & (df.experiment == exp) & (df.algorithm == algo)].sort_values("size")
    return x


def slope(x, y):
    return np.polyfit(np.log(x), np.log(y), 1)[0]


def draw(ax, module, exp, algos, xlabel, title, fit_label=True):
    for (algo, label, color, marker) in algos:
        s = series(module, exp, algo)
        if len(s) == 0:
            continue
        lab = label + (f" (slope {slope(s['size'], s['time_s']):.2f})" if fit_label and len(s) >= 5 else "")
        ax.errorbar(s["size"], s["time_s"] * 1000, yerr=s["time_iqr_s"].fillna(0) * 500, color=color,
                    marker=marker, ms=3.5, lw=1.2, capsize=1.5, label=lab)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel(xlabel); ax.set_ylabel("time (ms)"); ax.set_title(title); ax.legend(frameon=False)


# ---- Figure: scaling of modules A, B, C, D, F ------------------------------------------------
fig, axs = plt.subplots(2, 3, figsize=(7.4, 4.5))
draw(axs[0, 0], "A", "scaling", [("DP-capacity", "DP", BLUE, "o"), ("Ratio-greedy", "ratio greedy", ORANGE, "s")],
     "crates n", "A  relief inventory")
draw(axs[0, 1], "B", "scaling", [("Heap-Dijkstra", "heap Dijkstra", BLUE, "o"), ("Bellman-Ford", "Bellman-Ford", ORANGE, "s"),
                                 ("BFS-levels", "BFS", GREEN, "^")], "locations V", "B  route planning")
draw(axs[0, 2], "C", "scaling", [("EF-greedy", "earliest finish", BLUE, "o"), ("Weighted-DP", "weighted DP", GREEN, "^"),
                                 ("Value-greedy", "value greedy", ORANGE, "s")], "windows n", "C  rescue scheduling")
draw(axs[1, 0], "D", "scaling", [("Binary-heap", "binary heap", BLUE, "o"), ("Linear-scan", "linear scan", ORANGE, "s"),
                                 ("Bucket-queue", "bucket queue", GREEN, "^")], "alarms m", "D  emergency queue")
draw(axs[1, 1], "F", "scaling_3V", [("Kruskal", "Kruskal", BLUE, "o"), ("Prim", "Prim", ORANGE, "s")],
     "locations V", "F  cable layout, E = 3V")
draw(axs[1, 2], "F", "scaling_sparse", [("Kruskal", "Kruskal", BLUE, "o"), ("Prim", "Prim", ORANGE, "s")],
     "locations V", "F  cable layout, sparse maps")
fig.tight_layout(); fig.savefig(OUT / "fig_scaling.pdf"); plt.close(fig)

# ---- Figure: Module E -----------------------------------------------------------------------
fig, axs = plt.subplots(1, 4, figsize=(7.4, 2.2))
draw(axs[0], "E", "search_ordinary", [("KMP", "KMP", BLUE, "o"), ("Naive-scan", "naive", ORANGE, "s")],
     "log length N", "search, ordinary log")
draw(axs[1], "E", "search_trap", [("KMP", "KMP", BLUE, "o"), ("Naive-scan", "naive", ORANGE, "s")],
     "log length N", "search, trap log 2-49")
draw(axs[2], "E", "edit_scaling", [("Edit-DP", "DP", BLUE, "o"), ("Edit-memo", "memo", ORANGE, "s")],
     "report length n", "edit distance", fit_label=True)
draw(axs[3], "E", "code_scaling", [("Huffman-heap", "Huffman", BLUE, "o"), ("Fixed-length", "fixed length", ORANGE, "s")],
     "log length N", "prefix code")
for a in axs[1:]:
    a.set_ylabel("")
fig.tight_layout(); fig.savefig(OUT / "fig_scaling_E.pdf"); plt.close(fig)

# ---- Figure: gaps between primary and baseline -----------------------------------------------
fig, axs = plt.subplots(2, 2, figsize=(7.4, 4.3))
# (a) C: value and count of value-greedy relative to the exact methods
ef, dp, vg = (series("C", "scaling", a) for a in ("EF-greedy", "Weighted-DP", "Value-greedy"))
ax = axs[0, 0]
ax.plot(vg["size"].values, vg.apply(lambda r: note(r, "value"), axis=1).values / dp.apply(lambda r: note(r, "value"), axis=1).values,
        color=ORANGE, marker="s", ms=3.5, label="value: value greedy / weighted DP")
ax.plot(vg["size"].values, vg.apply(lambda r: note(r, "count"), axis=1).values / ef.apply(lambda r: note(r, "count"), axis=1).values,
        color=BLUE, marker="o", ms=3.5, label="count: value greedy / earliest finish")
ax.set_xscale("log"); ax.set_ylim(.6, 1.02); ax.set_xlabel("windows n"); ax.set_title("C  what value greedy gives up"); ax.legend(frameon=False)
# (b) D: linear scan over heap
hp, ls = series("D", "scaling", "Binary-heap"), series("D", "scaling", "Linear-scan")
ax = axs[0, 1]
ax.plot(hp["size"].values, ls["time_s"].values / hp["time_s"].values, color=ORANGE, marker="s", ms=3.5, label="time")
ax.plot(hp["size"].values, ls["ops"].values / hp["ops"].values, color=BLUE, marker="o", ms=3.5, label="operations")
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("alarms m"); ax.set_title("D  linear scan / binary heap"); ax.legend(frameon=False)
# (c) E: naive over KMP on the trap log
kp, nv = series("E", "search_trap", "KMP"), series("E", "search_trap", "Naive-scan")
ax = axs[1, 0]
ax.plot(kp["size"].values, nv["time_s"].values / kp["time_s"].values, color=ORANGE, marker="s", ms=3.5, label="time")
ax.plot(kp["size"].values, nv["ops"].values / kp["ops"].values, color=BLUE, marker="o", ms=3.5, label="operations")
ax.set_xscale("log"); ax.set_xlabel("log length N"); ax.set_title("E  naive / KMP on trap log 2-49"); ax.legend(frameon=False)
# (d) F: Kruskal over Prim, with and without Prim's heap comparisons
kr, pr = series("F", "scaling_3V", "Kruskal"), series("F", "scaling_3V", "Prim")
ax = axs[1, 1]
ax.plot(kr["size"].values, kr["time_s"].values / pr["time_s"].values, color=ORANGE, marker="s", ms=3.5, label="time")
ax.plot(kr["size"].values, kr["ops"].values / pr["ops"].values, color=BLUE, marker="o", ms=3.5, label="operations (Prim without heap comparisons)")
ax.plot(kr["size"].values, kr["ops"].values / (pr["ops"].values + pr.apply(lambda r: note(r, "heap_cmp"), axis=1).values),
        color=GREEN, marker="^", ms=3.5, label="operations (Prim with heap comparisons)")
ax.axhline(1, color=GREY, lw=.8, ls=":")
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("locations V"); ax.set_title("F  Kruskal / Prim, E = 3V"); ax.legend(frameon=False, loc="center right")
for a in axs.flat:
    a.axhline(1, color=GREY, lw=.8, ls=":") if a is not axs[0, 0] else None
fig.tight_layout(); fig.savefig(OUT / "fig_gaps.pdf"); plt.close(fig)
print("wrote", sorted(p.name for p in OUT.glob("*.pdf")))