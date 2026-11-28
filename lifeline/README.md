# LIFELINE: Phase 2 (Algorithmic Relief-Command Engine)

Group seed: 84 | Course: DAA, FAST-NUCES Islamabad | Dataset: master_release_v1

## Team
| Member | Roll no. | Modules |
|---|---|---|
| Wania Khalid | 24i2608 | A (relief inventory), B (route planning) |
| Eshaal Hussain | 24i2509 | C (rescue scheduling), D (emergency queue) |
| Hasnain Afkar | 24i2557 | E (radio logs), F (network planning) |

Status: modules A to F are implemented, tested and measured; the 7-day campaign
and the bonus web interface are implemented. The final report (`report.pdf`) and
the recommendation section below are TODO.

## Data
- Dataset: **master_release_v1** (released 2026-11-12), 75 groups, 3,622 cases.
- Checksums verified against `data/CHECKSUMS.txt` (SHA-256): all 19 files OK.
- The CSVs are not committed (too large). Place the release files in `data/`
  and run `uv run python src/verify_checksums.py`.
- Sample rule: per tier, cases at positions 84 mod 7 = 0, 7, 14, ... in master
  order, first N per tier, with N = {S: 10, M: 5, L: 3, X: 4} (our choice; the
  statement does not fix N). 22 cases, including tier L and all four traps
  (46 to 49). Listed in `results/sample_cases.csv`.
- The sample follows the seed rule and so comes from groups 1 to 7 only; our own
  84-xx cases are not in it.
- Sizes of the sample are in `results/sample_summary.csv`.
- Defective cases found: TODO (list case_ids, or "none").

## Hardware and software
- OS: Windows 11 (10.0.26200)
- CPU: Intel64 Family 6 Model 142 Stepping 12 (GenuineIntel)
- RAM: 16 GB
- Python 3.14.6 (MSC v.1944, 64 bit), managed with uv; pytest 9.2.0
- Timing: `time.perf_counter`, one discarded warm-up run, then median of 5 runs
  with interquartile range, single-threaded, data loading excluded. Memory:
  peak `tracemalloc` allocation of one extra run.
- Growth fits: least squares on log-log, slope with 95% confidence interval
  (Student t, 5 sizes), R2, and the error of predicting the largest size from a
  fit on the first four (`src/stats.py`).

## Setup
- Install: `uv sync` (Python version in `.python-version`)
- Dependencies: pandas (file reading), pytest (tests), Flask (only for the
  bonus web interface, `uv add flask`). No library is used inside any algorithm
  (own binary heaps, own merge sort, own union-find, own failure table).
- All commands below are run from the `lifeline/` folder.

## Run: data steps (once)
```
uv run python src/verify_checksums.py     # check the master dataset
uv run python src/sample.py               # pick the seed-84 sample
uv run python src/build_cache.py          # cache the sample's rows in results/sample_data/
uv run python src/summary.py              # size table of the sample
```

## Run: modules (tests and experiments)

Each module has its own test command and experiment command. The experiment
writes `results/results_<module>.csv` (columns as in the statement: module,
experiment, algorithm, instance, size, size2, time_s, time_iqr_s, ops,
mem_bytes, status, note) and `results/fit_<module>.txt`. A rerun replaces that
module's file only.

| Module | Algorithm file | Tests | Experiment script | Outputs |
|---|---|---|---|---|
| A relief inventory | `src/modules/knapsack.py` | `tests/test_knapsack.py`, `tests/test_fault_injection_A.py` | `src/experiments/exp_knapsack.py` | `results_A.csv`, `fit_A.txt` |
| B route planning | `src/modules/routing.py`, `src/graphgen.py` | `tests/test_routing.py`, `tests/test_fault_injection_B.py` | `src/experiments/exp_routing.py` | `results_B.csv`, `fit_B.txt` |
| C rescue scheduling | `src/modules/scheduling.py` | `tests/test_scheduling.py`, `tests/test_fault_injection_C.py` | `src/experiments/exp_scheduling.py` | `results_C.csv`, `fit_C.txt` |
| D emergency queue | `src/modules/alarm_queue.py` | `tests/test_alarm_queue.py`, `tests/test_fault_injection_D.py` | `src/experiments/exp_alarm_queue.py` | `results_D.csv`, `fit_D.txt` |
| E radio logs | `src/modules/radio.py` | `tests/test_radio.py`, `tests/test_fault_injection_E.py` | `src/experiments/exp_radio.py` | `results_E.csv`, `fit_E.txt` |
| F network planning | `src/modules/network.py` | `tests/test_network.py`, `tests/test_fault_injection_F.py` | `src/experiments/exp_network.py` | `results_F.csv`, `fit_F.txt` |

Shared by all modules: `src/config.py`, `src/loader.py`, `src/validation.py`,
`src/harness.py` (timing and results files), `src/stats.py` (growth fit),
`tests/reference.py` (brute-force and plain-definition references, kept out of
`src/`), `tests/conftest.py`. Module D imports the merge sort from
`modules/scheduling.py`.

### Module A: relief inventory (knapsack)
```
uv run pytest tests/test_knapsack.py tests/test_fault_injection_A.py -v
uv run python src/experiments/exp_knapsack.py
```

### Module B: route planning
```
uv run pytest tests/test_routing.py tests/test_fault_injection_B.py -v
uv run python src/experiments/exp_routing.py
```

### Module C: rescue scheduling
```
uv run pytest tests/test_scheduling.py tests/test_fault_injection_C.py -v
uv run python src/experiments/exp_scheduling.py
```

### Module D: emergency queue
```
uv run pytest tests/test_alarm_queue.py tests/test_fault_injection_D.py -v
uv run python src/experiments/exp_alarm_queue.py
```

### Module E: radio logs
```
uv run pytest tests/test_radio.py tests/test_fault_injection_E.py -v
uv run python src/experiments/exp_radio.py
```

### Module F: network planning
```
uv run pytest tests/test_network.py tests/test_fault_injection_F.py -v
uv run python src/experiments/exp_network.py
```

### Everything
```
uv run pytest tests -v                            # all tests
uv run python src/combine_results.py              # merge results_<module>.csv into results/results.csv
```

### 7-day campaign (Section 7.4)
```
uv run pytest tests/test_campaign.py -v
uv run python src/campaign.py --case 1-40         # one case, all seven days, readable output
uv run python src/campaign.py --case 1-20 --days 2,5
uv run python src/campaign.py --suite             # the five cases of the report, plus a summary table
uv run python src/campaign.py --scenario          # the deliberately difficult scenario
uv run python src/campaign.py --suite --json results/campaign   # also save one JSON file per case
```
Exit code: 0 if every day passed all checks, 1 if a check failed, 2 if the case
cannot run.

### Bonus: web interface
```
uv add flask                                      # once
uv run python src/app.py                          # then open http://127.0.0.1:5000
```
See "Bonus web interface" below. Random seeds: group seed 84 (sample rule, random
tests use `random.Random(84)`, random maps for the Module B scaling use seed
84 + V, Module F maps use seed 84 + V).

## Problem definitions
- **A. Relief inventory:** 0/1 knapsack. Primary: DP over capacity with
  traceback. Baseline: ratio greedy (exact cross-multiplication). Reference
  (tests only): brute force, n <= 20.
- **B. Route planning:** cheapest routes, reachability and fewest-roads route.
  Primary: heap Dijkstra (cost) and BFS (reachability, fewest roads).
  Baseline: Bellman-Ford. Reference (tests only): all simple paths, n <= 8.
- **C. Rescue scheduling:** interval scheduling, touching windows compatible.
  Primary: earliest-finish greedy (count) and weighted-interval DP (value).
  Baseline: greedy by value. Reference (tests only): all compatible subsets,
  n <= 14.
- **D. Emergency queue:** one alarm released per tick in urgency order.
  Primary: binary heap. Baseline: linear scan of the pending list. Extra
  series: 10-level bucket queue. Reference (tests only): the plain definition
  (minimum over the arrived alarms at each tick).
- **E. Radio logs:** three decisions on the radio logs.
  (a) Phrase search: every start position of a pattern in a log, overlaps
  included. Primary: KMP (own failure table). Baseline: naive scan.
  (b) Report comparison: minimum number of insertions, deletions and
  replacements between two reports, with an edit script. Primary: DP table.
  Baseline: memoised recursion.
  (c) Compact code: prefix-free binary code of minimum total length for a log.
  Primary: Huffman (own binary heap). Baseline: fixed-length code.
  Reference (tests only): the plain definitions in `tests/reference.py`.
- **F. Network planning:** minimum-cost cable layout over the locations
  reachable from the HQ after the day's closures (minimum spanning tree of the
  reachable component). Primary: Kruskal (BFS for the reachable component, own
  merge sort on (cable, road_no), union-find with union by size and path halving,
  stops after V_r - 1 roads). Baseline: Prim with a binary heap and lazy
  deletion. Reference (tests only): all subsets of V_r - 1 open roads, at most
  12 roads.
- **Campaign (Section 7.4):** seven days on one master-dataset case, one event
  per day, calling A to D and F each day (see "7-day campaign" below). Module E
  works on the radio logs, which are not part of the daily case, so it is not
  called by the campaign.

## Conventions and tie rules (Section 4.4)
- Every ordering is total; ties are broken by id ascending.
- A: crate ratio value/weight compared by cross-multiplication; DP takes a crate
  only if it strictly improves the value.
- B: a directed step u to v costs minutes + penalty of v; every road gives two
  steps. Dijkstra heap key (cost, node id); BFS visits neighbours in ascending id.
- C: windows sorted by (finish, window_id); value-greedy by (value descending,
  window_id); the DP takes a window only if it strictly improves the value.
- D: urgency = priority descending, then tick ascending, then alarm_id ascending.
  If nothing is waiting, time jumps to the next arrival tick.
- E: positions are 0-based start indices in ascending order. Edit script
  traceback tie rule: diagonal (keep or replace) first, then delete, then insert.
  Huffman heap key (frequency, smallest symbol in the subtree) is a total order
  because two subtrees never share a symbol; the first item popped gets bit 0; a
  log with one symbol gets code "0". "Smallest symbol" is Python string order
  ('-' < digits < capitals < '_'). A log is joined from its parts in part order;
  pooled logs are joined by one underscore, which is itself one of the 38 symbols.
- F: roads are ordered by (cable, road_no), a total order, so the layout is
  unique. Prim's heap key is (cable, road_no, location). An HQ with no open road
  gives an empty layout of cost 0.
- Campaign calendar (Section 7.4): wave i means wave (i mod number of waves);
  days 6 and 7 close the union of all waves (not every road); storm multiplies
  minutes by 1.5 rounded up; dangerous area doubles penalties of 2 or more;
  windows with (window_id + day) divisible by 5 are unavailable; day 2 adds a
  priority-9 alarm and day 5 a priority-10 alarm at tick 0 (new alarm_id = max
  id + 1); crate values are floor(base * multiplier).
- Pooling (Section 4.3): crates appended; windows shifted by 1440 minutes per
  case; alarm ticks shifted past the previous case; ids renumbered. Networks are
  never pooled: Module B and F scaling use random connected maps (random spanning
  tree plus extra roads, E about 3V, minutes 1 to 60, penalties from
  {0, 1, 2, 4, 6}; cable 1 to 100 for F).

## Operation counts (definitions)
Preprocessing is counted separately where it exists (field `sort` vs `select`
in the `note` column; for E and F `pre` vs `select`). total = pre + select.
- **A, DP over capacity (selection and tabulation):** table cells computed, i.e.
  the sum over crates that fit of (W - weight + 1).
- **A, ratio greedy (ordering):** key comparisons made while sorting plus crates
  examined in the fill pass.
- **B, heap Dijkstra (map exploration):** edges examined + heap pushes + heap
  pops (heap key comparisons are reported in `note` as `heap_cmp`).
- **B, Bellman-Ford:** relaxations attempted (passes reported in `note`).
- **B, BFS:** nodes visited + edges examined.
- **C, sort (own merge sort):** key comparisons + element placements.
- **C, earliest-finish greedy:** windows examined in the selection pass.
- **C, weighted DP:** table cells computed + binary-search steps.
- **C, value-greedy:** windows examined + binary-search steps + element shifts.
- **D, sort of arrivals:** key comparisons + element placements (merge sort).
- **D, binary heap:** key comparisons + element moves (a swap counts as 2).
- **D, linear scan:** key comparisons + element shifts when an alarm leaves the
  pending list.
- **D, bucket queue:** appends + pops + priority-level checks.
- **E, naive scan:** character comparisons (pre = 0).
- **E, KMP:** pre = comparisons while building the failure table; select = text
  comparisons.
- **E, edit-distance DP:** table cells computed, (n + 1) * (p + 1); traceback
  steps reported separately.
- **E, edit-distance memo:** select = calls + cells filled.
- **E, Huffman:** pre = symbols counted; select = heap comparisons + element
  moves (a swap counts as 2) + code-assignment steps (tree nodes visited).
- **E, fixed-length code:** pre = symbols examined to find the alphabet; select
  = code-table entries built.
- **F, Kruskal (cable layout):** `pre` = adjacency entries (2 per open road) +
  BFS (locations visited + edges examined) + sort (key comparisons + element
  placements); `select` = edges examined + find steps (parent pointers
  followed) + unions.
- **F, Prim:** `pre` = adjacency entries; `select` = edges examined + heap
  pushes + heap pops (heap key comparisons in `note` as `heap_cmp`). V_r is
  passed to Prim so it can stop after V_r - 1 roads; finding V_r is not charged
  to Prim.

## 7-day campaign (Section 7.4)
`src/campaign.py` plays seven days on one case of the master dataset. Each day
runs the same seven steps, in this order, and records its input, its decision,
the constraints it checked and the outcome:

1. Apply the day's event. 2. Reachability check: if the destination is
unreachable the trip is skipped and the reason is printed. 3. Route (B).
4. Load the truck (A), days 1 to 6 and only if the trip is made. 5. Rescue
windows (C). 6. Alarm stream (D). 7. Cable layout (F).

| Day | Event | Target | Closed roads | Other changes |
|---|---|---|---|---|
| 1 | Normal | target_0 | none | |
| 2 | Storm | target_1 | wave 0 | minutes x1.5 rounded up; tool crates (category 3) value x2; alarm of priority 9 at tick 0 |
| 3 | Food shortage | target_2 | wave 1 | food crates (category 0) value x2 |
| 4 | Dangerous area | target_0 | wave 2 | penalties of 2 or more doubled |
| 5 | Medical emergency | target_1 | wave 3 | medicine crates (category 2) value x3; alarm of priority 10 at tick 0 |
| 6 | Flood | target_2 | union of all waves | |
| 7 | Evacuation | target_0 | union of all waves | no loading |

Baselines run on the same days and the difference is reported on every day:
fewest-roads route against the cheapest (B), ratio greedy against the DP (A),
value greedy against the weighted DP and the maximum count (C), first-come
first-served against the heap queue for alarms of priority 9 or more (D),
Prim against Kruskal (F). Constraints checked each day include: Dijkstra and
Bellman-Ford agree; the route uses no closed road; the load is within the truck
capacity and its DP value is at least the greedy value; the chosen windows are
available and pairwise compatible; the heap and the linear scan release the same
order, one alarm per tick, none before arrival; Kruskal and Prim return the same
layout, which uses no closed road. A failed check marks the day FAIL; a module
input error is recorded on that day (ERROR) and the campaign continues.

Results of `uv run python src/campaign.py --suite` (all five cases: 7 of 7 days
passed every check):

| Case | Tier | Trips made | Route cost | Load DP / ratio greedy | Windows DP / value greedy | Cable cost |
|---|---|---|---|---|---|---|
| 1-07 | S | 6/7 | 331 | 3674 / 3674 | 1304 / 1304 | 1600 |
| 2-28 | M | 1/7 | 1152 | 1954 / 1954 | 8515 / 7875 | 4265 |
| 1-20 | M | 7/7 | 879 | 17326 / 17284 | 16731 / 15166 | 11047 |
| 1-40 | L | 1/7 | 7688 | 44468 / 44463 | 23930 / 15359 | 36058 |
| 4-48 | X (trap) | 6/7 | 38735 | 199224 / 199200 | 13832 / 3191 | 206227 |

The suite covers a tier S, two tier M, a tier L and a trap case. The cases and
tier labels come from the case number (0 to 19 S, 20 to 39 M, 40 to 45 L, 46 to
49 X).

**Deliberately difficult scenario** (`--scenario`):
- Case 4-48 (shortest-looks-cheapest trap): the fewest-roads route costs 3.17,
  3.37 and 3.17 times the cheapest on days 1, 4 and 7 (187, 199 and 187 against
  59) and 1.13 times on days 2, 3 and 5; on day 6 the flood cuts the destination
  off (151 of 2055 locations reachable) and the trip is skipped.
- Case 7-47 (best-looking-crate trap): ratio greedy gets 43%, 21%, 43% and 38%
  of the DP value on days 1, 2, 4 and 5 (capacity 20).
- Handled: reachability is checked before routing and loading; the DP is exact
  on the loading; the route is the cheapest, not the shortest.
- Limitation: a skipped trip delivers nothing, even if part of the way could be
  driven or another destination reached. On cases 1-40 and 2-28 six of the seven
  trips are skipped because the closed waves cut off the destination, and the
  cable layout on those days links only the part reachable from the HQ. The DP
  costs O(n W) and would be slow for a very large truck. Alarms, windows and
  cable still run on skipped days.

Tests (`tests/test_campaign.py`, 10): a small hand-made case with every value
worked out on paper (day 1 load and cable, day 2 storm route and floor of the
doubled value, flood skipping the trip, evacuation with no loading, window
unavailability), a full seven-day run with totals, a bad crate row recorded as
an ERROR without stopping the other steps, and invalid input (missing capacity,
day 8, missing tables).

## Bonus web interface
`src/app.py` (Flask) with one page, `src/web/index.html` (plain JavaScript and
canvas, no internet needed). It calls `campaign.py` and the modules, so the
numbers on the page are the ones of the command line. It listens only on
127.0.0.1.
- Pick any sample case; the seven-day campaign runs and the page shows, for each
  day, the route, load, windows, alarms and cable steps with the primary
  algorithm and its baseline side by side, and the list of constraint checks.
- Map of the chosen day: the cheapest-route tree from the HQ drawn radially
  (distance from the centre = number of roads from the HQ), the cable layout,
  the closed roads, and the chosen route from the HQ to the destination, with
  layers that can be switched off. The data has no coordinates, so this is a
  schematic layout, not a geographic map. Locations cut off today sit on the
  outer ring; click a location to see its number.
- "Compare suite" shows the table above; "Difficult scenario" shows the
  scenario text.
- Module E is not part of the page (it does not belong to the daily case).
- Interface limits: one user at a time (a development server); the first load
  of a large case (1-40, 4-48) takes a few seconds, later loads of the same case
  are cached in memory.

## Testing
- Verification code is in `tests/reference.py`, separate from `src/`.
- Each module has unit, boundary, malformed-input, random-versus-reference,
  sample-case (all 7 days where the module is calendar-driven) and trap tests,
  plus fault-injection tests: a broken copy of the algorithm must fail the
  reference check (wrong boundary, wrong tie rule or sort key, wrong direction,
  ignored closures, missing validation).
- Tier S claims: A matches `cargo_opt` and C matches `window_count_opt` and
  `window_value_opt` on all 10 tier S cases.
- Test counts: A 15, B 15, C 20, D 21, F 18 (12 in `test_network.py`, 6 in
  `test_fault_injection_F.py`), campaign 10; E: TODO. Confirm the total with
  `uv run pytest tests -v`.
- Failures found and fixed during development are documented in the report
  (a test that misread the closure rule for days 6 and 7; stray imports after
  the file reorganisation; the reference file not updated for a new module).

## Prediction log
`prediction_log.md` has one entry per experiment round: Entry 1 (A), Entry 2
(B), Entry 3 (C), Entry 4 (D), Entry 5 (E), Entry 6 (F). Each entry was committed
before its experiment was run; the "After the run" parts record predictions that
were missed (Entry 6: 29 of 33 predictions held).

## Proposal choices kept or changed
- A: kept (DP primary, ratio greedy baseline). Brute force is used only as a
  test reference, not as an experiment baseline.
- B to D: kept as proposed. Added the bucket queue as an extra series in D.
- E: TODO (state what was kept or changed, with the reason).
- F: Kruskal kept as primary with Prim as the baseline. In the measurements
  Kruskal counts about five times as many operations as Prim, but the running
  times are close and the gap is within the interquartile range; counting Prim's
  heap comparisons brings the two operation counts to about 1.07. See Entry 6
  and `fit_F.txt`. TODO: confirm this decision.

## Recommendation to the lead designer (Problem N)
TODO: per module: algorithm to ship, evidence (cite the experiment), the
assumption it depends on, and one condition under which it would be wrong, with
the measurement that would show it. End with the top 3 failure risks.

## Limitations
- Timing noise on the test machine is large (IQR up to about 30% of the median
  at some sizes), which widens the slope confidence intervals.
- Sample comes from groups 1 to 7 only (seed rule).
- Campaign: a skipped trip delivers nothing and no other destination is tried;
  the loading DP costs O(n W); on the cut-off days the cable layout covers only
  the locations reachable from the HQ.
- Web interface: schematic map only (no coordinates in the data), development
  server, one user.
- TODO: complete after the report.

## Files
```
README.md, prediction_log.md, repository.txt, report.pdf (TODO)
data/        master_release_v1 (CSVs not committed), CHECKSUMS.txt, Phase 1 files
proposal/    proposal.pdf, approach.pdf
src/         config, loader, validation, harness, stats, graphgen, sample, summary,
             build_cache, verify_checksums, combine_results, campaign, app
src/modules/ knapsack.py, routing.py, scheduling.py, alarm_queue.py, radio.py, network.py
src/experiments/ exp_knapsack.py, exp_routing.py, exp_scheduling.py, exp_alarm_queue.py,
             exp_radio.py, exp_network.py
src/web/     index.html
tests/       reference.py, conftest.py, test_<module>, test_fault_injection_<A..F>,
             test_campaign.py
results/     sample_cases.csv, sample_summary.csv, results_<A..F>.csv, results.csv,
             fit_<A..F>.txt, campaign/ (optional JSON), pytest_output.txt, screenshots/
```