### Entry 1: Module A (relief inventory) DP vs ratio greedy, scaling with n
- **Date and time written:** 
   Fri Nov 27 10:02:49 2026 +0500
- **Commit before run:** 
-   commit fa207dc570253ceaa8966b7d77e008e021112cdb (HEAD -> main)
-  Author: waniiakhaliid <waniiakhaliidwork.gmail.com>
- **Experiment:** 0/1 knapsack on pooled crate sets of n = 100, 200, 400, 800, 1600
  (consecutive sampled cases joined as in Section 4.3). Capacity per input is set
  to the same fraction of total weight as in the sample (about 0.3 to 0.4). Primary:
  DP over capacity with traceback. Baseline: ratio greedy. Time: 1 warm-up, median
  of 5, IQR. Operation count: DP table cells computed; greedy items examined.
  Also run on the trap cases to compare value.
- **Expected winner:**
  - Speed: ratio greedy.
  - Quality: DP (exact).
  - On trap case 47, DP should beat greedy by a large margin.
- **Numerical prediction (with tolerance):**
  1. DP cells = n x (W+1) exactly, so the ops column is deterministic. Since W
     grows with n (about 3.3n from the sample), cells grow like n^2.
     Log-log slope of DP time vs n: 2.0 (tolerance +/- 0.2).
  2. Greedy time slope vs n: 1.1 (tolerance +/- 0.3, because n log n and Python
     overhead blur it).
  3. DP at n = 1600 (W about 5,300, about 8.5M cells): about 2 s in pure Python,
     tolerance x/÷ 3. Greedy at n = 1600: under 5 ms.
  4. DP/greedy time ratio at n = 1600: about 500, tolerance x/÷ 4.
  5. Greedy value is at least 95% of the DP optimum on ordinary cases,
     and about 55% on trap 47 (the figure our proposal claimed), tolerance +/- 10 points.
  6. DP matches `cargo_opt` on all 10 tier S cases (exact, no tolerance).
- **Reasoning:** The DP cost is n x W, and the sample summary shows W is
  about 0.17 to 0.64 of total weight with weights 1 to 20, so W is proportional
  to n and the cost is quadratic. Greedy only sorts, so it is O(n log n).
  The absolute time guess assumes roughly 0.2 microseconds per cell in a pure
  Python loop; I am least sure of this number. Greedy gets close to the optimum
  when many small crates fill the truck, but trap 47 is built so that the best
  value-per-kg crate blocks the better combination.
- **After the run:**
- **Commit after run:** 
-  commit 94aa1aff6d14c139adb61d534d986eef11778f91 (HEAD -> main)
-  add experiment_knapsack,separated bruteforce knapsack into test folder
-  Date:   Fri Nov 27 14:59:05 2026 +0500
-  Author: waniiakhaliid <waniiakhaliidwork.gmail.com>
  - **Measured vs predicted:**
    | Prediction | Measured | Verdict |
    |---|---|---|
    | DP time slope 2.0 +/- 0.2 | 2.132 +/- 0.209 (95% CI), R2 0.9972 | Held (CI contains 2.0) |
    | Greedy time slope 1.1 +/- 0.3 | 1.196 +/- 0.296, R2 0.9821 | Held |
    | DP at n=1600 about 2 s (x/÷ 3) | 1.020 s | Inside tolerance, low end |
    | Greedy at n=1600 under 5 ms | 6.35 ms | Missed |
    | DP/greedy time ratio at n=1600 about 500 (x/÷ 4) | about 161 | Inside tolerance, low end |
    | Greedy >= 95% of DP on ordinary cases | M and L: 99.6% to 100%; tier S: 2-01 61.8%, 3-02 92.2%, 1-00 94.98% | Held for M and L, wrong for tier S |
    | Trap 47: greedy about 55% of DP (+/- 10 points) | 7-47: 40 / 94 = 42.6% | Missed |
    | DP equals cargo_opt on all 10 tier S cases | DP equals cargo_opt on all 10 tier S cases | Held (test_tier_s_against_claims passes)|
  - **What I got wrong and why:**
    - Cost per cell was about 0.107 us (1.020 s / 9.52M cells), not the 0.2 us I
      assumed, so the absolute DP time was overestimated by about 2x. The slope was
      unaffected because it depends on the cell count, not the constant.
    - Greedy was slower than 5 ms because sorting with a Python comparison function
      costs more than I allowed for.
    - The 55% figure for trap 47 came from our own case 84-47. Case 7-47 comes from
      group 7's generator, and its trap is harsher (42.6%). This is a likely
      explanation, not a tested one.
    - "At least 95% on ordinary cases" was too broad. Tiny tier S instances leave
      greedy little room to fill the truck, so it can lose badly there. Traps 46, 48
      and 49 are not knapsack traps: greedy reached 99.9% or more on them.
  - **Cell count:** 9,522,166 at n=1600 is slightly below n x (W+1) = 9,540,000
    because the code counts W - wi + 1 cells per crate. This is not a clash.
  - **Theory vs measurement clash:** Predicting n=1600 from a fit on the first four
    sizes erred by 45.2% for DP (14.1% for greedy), although the slope CI is only
    +/- 0.2. The IQR reached about 30% of the median at n=800 (0.092 s on 0.301 s),
    so timing noise is the likely cause. This is a hypothesis; more repeats on a
    quieter machine would test it.

### Entry 2: Module B (route planning) heap Dijkstra vs Bellman-Ford, scaling with V
- **Date and time written:** 2026-11-27 HH:MM  (fill in the real time)
- **Commit before run:** 
- commit f5e1d6b6f25ea7be3edc24c39a94e3f482797dbd (HEAD -> main)
-  Module B: updated prediction log
- Author: waniiakhaliid <waniiakhaliidwork.gmail.com>
- Date:   Fri Nov 27 15:37:48 2026 +0500

    
- **Experiment:** Single-source cheapest cost from the HQ (location 0) on random
  connected graphs built from seed 84 (random spanning tree plus extra roads,
  E = 3V, minutes 1 to 60, penalties from {0, 1, 2, 4, 6}), V = 250, 500, 1000,
  2000, 4000. Networks are not pooled. Primary: heap Dijkstra. Baseline:
  Bellman-Ford (stops early when a full pass changes nothing). BFS (fewest roads)
  is timed as an extra series. Also run on the 22 sample cases (cost, reachability)
  and on trap 4-48, comparing the cost of the fewest-roads route with the cheapest.
  Time: 1 warm-up, median of 5, IQR. Operation counts: relaxations attempted,
  edges examined, heap operations (Dijkstra); passes and relaxations (Bellman-Ford);
  nodes visited (BFS).
- **Expected winner:** Heap Dijkstra on speed. Both give the same cost, which is
  checked on every input.
- **Numerical prediction (with tolerance):**
  1. Dijkstra time slope vs V: 1.1 (tolerance +/- 0.25), since E = 3V and the cost is
     O((V+E) log V).
  2. Bellman-Ford time slope vs V: 1.4 (tolerance +/- 0.35). Worst case is O(VE),
     slope 2, but early exit should stop after about the depth of the shortest-path
     tree, which grows slowly on a random graph.
  3. Dijkstra at V = 4000 (E = 12,000): about 10 ms, tolerance x/÷ 3.
  4. Bellman-Ford / Dijkstra time ratio at V = 4000: about 4, tolerance x/÷ 3.
  5. Bellman-Ford passes at V = 4000: about 15, tolerance x/÷ 2.
  6. On trap 4-48, the fewest-roads route costs about 3 times the cheapest, tolerance
     between 1.5 and 6. Our own trap 84-48 gave 5.7 in the proposal; I expect group 4
     to differ.
  7. Day-1 destination is reachable on all 22 sample cases (no tolerance).
  8. Dijkstra and Bellman-Ford agree on cost on every input (no tolerance).
- **Reasoning:** The sample summary shows E is about 1.1 to 1.3 times V on real cases,
  so the maps are sparse and the heap pays off. Bellman-Ford only reaches its
  quadratic worst case if shortest paths are long chains, which a random spanning
  tree plus extra roads should avoid. The absolute times assume about 0.5 microseconds
  per edge in Python heap code; this is my least certain number. I expect the
  slopes to be better predicted than the times, as in Module A.
- **After the run:**
- **After the run:**
  - **Measured vs predicted:**
    | # | Prediction | Measured | Verdict |
    |---|---|---|---|
    | 1 | Dijkstra time slope 1.1 +/- 0.25 | 1.112 +/- 0.092 (95% CI), R2 0.9980 | Held |
    | 2 | Bellman-Ford time slope 1.4 +/- 0.35 | 1.228 +/- 0.164, R2 0.9948 | Held, below my guess |
    | 3 | Dijkstra at V=4000 about 10 ms (x/÷ 3) | 26.6 ms | Inside tolerance, high end |
    | 4 | Bellman-Ford / Dijkstra time ratio at V=4000 about 4 (x/÷ 3) | 1.29 | Missed |
    | 5 | Bellman-Ford passes at V=4000 about 15 (x/÷ 2) | 8 | Held, low end |
    | 6 | Trap 4-48: fewest-roads route about 3x the cheapest (1.5 to 6) | Day 1: 187 / 59 = 3.17 | Held |
    | 7 | Day-1 destination reachable on all 22 sample cases | Yes (test passes) | Held |
    | 8 | Dijkstra and Bellman-Ford agree on cost everywhere | 0 disagreements on 154 case-days and 5 random sizes | Held |
  - **What I got wrong and why:**
    - Bellman-Ford needed only 5 to 8 passes, because shortest-path trees on these
      random graphs are shallow and the early exit stops the passes early. Its
      relaxations grew from 7,490 to 191,984 (about 26x for 16x the size), so it
      behaved near-linearly in practice despite the O(VE) worst case.
    - Dijkstra did 5.4x fewer operations than Bellman-Ford at V=4000 (35,772 vs
      191,984) but was only 1.29x faster in time. Each heap operation is several
      Python statements, while Bellman-Ford's inner loop is a single comparison.
      At V=1000 Bellman-Ford was faster (5.56 ms vs 6.23 ms), and the order also
      flipped at V=250 and V=500. The operation counts favour Dijkstra clearly; the
      wall clock barely does.
    - Absolute time was underestimated: about 1.1 us per edge examined against my
      0.5 us.
  - **Theory vs measurement clash:** Operation counts say Dijkstra wins by 5.4x;
    measured time says 1.29x, and it loses at some sizes. The cause is the constant
    factor of the Python heap (hypothesis, not separately tested). Also, the
    extrapolation error from four sizes to V=4000 was 4.3% (Dijkstra), 5.8%
    (Bellman-Ford) and 26.0% (BFS). BFS times are very small (0.13 to 4.2 ms), so
    timing noise is the likely cause (hypothesis).
  - **Trap and reachability observations:**
    - On 4-48 the fewest-roads route costs 3.17x the cheapest on days 1 and 7 and
      3.37x on day 4. On days 2, 3 and 5 (storm, closures) the ratio is only about
      1.1x, so this trap bites mainly on days with no minute multiplier or closure.
    - Case 2-01 on day 1 shows a ratio of 20, larger than the designated trap case.
    - The target is unreachable in 46 of 154 case-days (day 2: 4, day 3: 8, day 4: 5,
      day 5: 5, day 6: 13, day 7: 11). On 4-48, day 6 is unreachable. The campaign
      must therefore check reachability every day and skip the trip when it fails.
### Entry 3: Module C (rescue scheduling) earliest-finish greedy and weighted-interval DP vs greedy by value, scaling with n
- commit 2d37ed9a883be3757855d344fa91f24edb72cf01 (HEAD -> main)
- updated prediction log for module C, moved validator generator into data\phase1
- Author: eshallll <i242509@isb.nu.edu.pk>
- Date:   Sat Nov 28 07:36:50 2026 +0500

   
- **Experiment:** Windows from the sampled cases joined in sample order (pooling,
  Section 4.3: window times shifted by 1440 minutes per case, ids renumbered), first
  n = 200, 400, 800, 1600, 3200. Touching windows are compatible (finish <= next
  start). Primary: earliest-finish greedy (maximise count) and weighted-interval DP
  with binary search (maximise value). Baseline: greedy by value (highest value
  first, skip any window that overlaps one already chosen). Time: 1 warm-up, median
  of 5, IQR. Operation counts: key comparisons and element moves for the sort, binary
  search steps and table cells for the DP, windows examined for the greedy passes;
  sorting counted separately from the selection pass. Also run every sample case
  (count and value for each algorithm), and the 10 tier S cases against the
  `window_count_opt` and `window_value_opt` claims.
- **Expected winner:**
  - Speed: greedy by value and earliest-finish greedy are about equal; the DP is
    slowest by a small constant factor.
  - Quality: the DP wins on value and earliest-finish wins on count. Greedy by value
    should lose on both.
- **Numerical prediction (with tolerance):**
  1. Time slope vs n for all three algorithms: 1.1 (tolerance +/- 0.25), since each is
     O(n log n) and dominated by the sort.
  2. Weighted DP at n = 3200: about 15 ms, tolerance x/÷ 3. Earliest-finish greedy at
     n = 3200: about 5 ms, tolerance x/÷ 3.
  3. DP / earliest-finish time ratio at n = 3200: about 3, tolerance x/÷ 2.5.
  4. Greedy by value reaches about 80% of the DP's total value on the pooled inputs,
     tolerance +/- 15 points.
  5. Greedy by value schedules about 70% as many windows as earliest-finish,
     tolerance +/- 20 points.
  6. Earliest-finish count equals `window_count_opt`, and DP value equals
     `window_value_opt`, on all 10 tier S cases (no tolerance).
  7. The DP's value is at least as high as that of any other algorithm on every input,
     and earliest-finish's count is at least as high as any other's (no tolerance).
- **Reasoning:** All three algorithms sort once and then make one pass, so growth should
  be close to n log n, a slope slightly above 1. The DP adds a binary search per
  window, which costs a few times more than a plain pass, hence the 3x guess. Pooled
  inputs are independent blocks (each case sits in its own 1440-minute slot), so
  they should behave like many copies of a single case; quality ratios should not
  drift with n. The 80% and 70% figures are my least certain numbers: I have not
  looked at how heavily the sample windows overlap, only that tier L cases have about
  1,000 to 2,500 windows in a 1440-minute day. The absolute times assume about 1 to
  2 microseconds per window in pure Python.

- **After the run:**
  - **Measured vs predicted:**
    | # | Prediction | Measured | Verdict |
    |---|---|---|---|
    | 1 | Time slope 1.1 +/- 0.25 for all three algorithms | EF-greedy 1.203 +/- 0.141 (R2 0.9960); Weighted-DP 1.019 +/- 0.381 (R2 0.9602); Value-greedy 0.776 +/- 0.330 (R2 0.9491) | Held for EF and DP; missed for Value-greedy (0.776 is below 0.85) |
    | 2a | Weighted-DP at n=3200 about 15 ms (x/÷ 3) | 20.7 ms | Held |
    | 2b | EF-greedy at n=3200 about 5 ms (x/÷ 3) | 20.9 ms | Missed (limit was 15 ms) |
    | 3 | DP / EF time ratio at n=3200 about 3 (x/÷ 2.5) | 0.99 | Missed |
    | 4 | Value-greedy value about 80% of DP (+/- 15 points) | 82.7% at n=3200 (97.6% at n=200, falling to 82.7%) | Held at n=3200; the ratio drifts with n |
    | 5 | Value-greedy count about 70% of EF (+/- 20 points) | 75.0% at n=3200 (94.5% at n=200) | Held at n=3200; the ratio drifts with n |
    | 6 | EF count = window_count_opt and DP value = window_value_opt on all 10 tier S cases | test_tier_s_against_claims passes | Held |
    | 7 | DP value and EF count never beaten on any input | Held on all 22 quality rows and all five pooled sizes (asserted in the script) | Held |
  - **What I got wrong and why:**
    - EF-greedy and Weighted-DP took almost the same time (ratio 0.99), not 3x. The
      merge sort dominates both: it is the same sort, and the extra work in the DP
      (a binary search per window) is small next to it. In operations the DP costs
      1.44x as much as EF at n=3200 (107,015 vs 74,274), but the time hides that.
    - The absolute times were underestimated: about 6.5 us per window for EF-greedy
      (20.9 ms / 3200) against my 1 to 2 us. The own merge sort in pure Python is the
      likely reason (hypothesis).
    - Value-greedy's slope (0.776) is below 1 with a wide CI. The times are small
      (2.5 ms to 17 ms), and its time at n=3200 (17.1 ms) was below EF-greedy's, so
      timing noise is the likely cause (hypothesis).
    - I expected the quality ratios not to drift with n, because pooled blocks are
      independent. They did drift (value ratio 0.976, 0.954, 0.885, 0.844, 0.827).
      The pool joins cases in sample order, so the first 200 windows come from small
      tier S cases, and larger, denser cases enter as n grows. The per-case rows
      agree (below). This is a hypothesis; I did not test pools in a different order.
  - **Per-case quality (Value-greedy / DP value):** tier S is 1.000 on 8 of 10 cases
    (1-00 is 0.881, 3-09 is 0.756). Tier M ranges 0.581 to 0.920. Tier L ranges
    0.513 to 0.678. Trap cases: 1-46 0.568, 2-49 0.627, 7-47 0.520, and 4-48 is 0.210
    (count ratio 0.107), the worst case in the sample. Value-greedy is therefore worse
    than the DP on at least one case (test_value_greedy_loses_somewhere passes).
  - **Pooling check:** test_pooled_equals_sum_of_cases passes, so the pooled optima
    equal the sum of the per-case optima and no sampled case has windows past minute
    1440.
  - **Theory vs measurement clash:** Operation counts put the DP at 1.44x EF, and
    Value-greedy at 1.45x EF at n=3200 (107,393 vs 74,274), but measured times are
    nearly equal for the DP and EF, and Value-greedy is faster than EF at n=3200.
    The clash comes from constant factors and noise, not from a different growth
    order; the slope CIs for DP (+/- 0.381) and Value-greedy (+/- 0.330) are too wide
    to separate the algorithms.

### Entry 4: Module D (emergency queue) binary heap vs linear scan (and bucket queue), scaling with m
- commit 33b479587da25ff24855fb253580adbe0bf44fb6 (HEAD -> main)
- Module D: updated prediction log
- Author: eshallll <i242509@isb.nu.edu.pk>
- Date:   Sat Nov 28 08:33:40 2026 +0500

    
- **Experiment:** Alarms from the sampled cases joined in sample order (pooling,
  Section 4.3: ticks shifted past the previous case, ids renumbered), first
  m = 500, 1000, 2000, 4000, 8000. One alarm is released per tick, in urgency order
  (priority descending, then tick ascending, then alarm_id ascending) among alarms
  that have arrived. Primary: binary heap on (-priority, tick, alarm_id), written
  from scratch. Baseline: linear scan of the pending list. Extra series: 10-level
  FIFO bucket queue. Time: 1 warm-up, median of 5, IQR. Operation counts: key
  comparisons and element moves for the heap (a swap counts as 2), comparisons and
  element shifts for the scan, bucket appends and pops for the bucket queue. Also
  run every sample case and the campaign days with the extra alarm (priority 9 on
  day 2, priority 10 on day 5, both at tick 0), and compare the release orders.
- **Expected winner:** Bucket queue or heap on speed, with the linear scan clearly
  slowest at large m. All three must produce the same release order.
- **Numerical prediction (with tolerance):**
  1. Heap time slope vs m: 1.15 (tolerance +/- 0.25), since the cost is O(m log m).
  2. Linear-scan time slope vs m: 1.7 (tolerance +/- 0.35). The backlog grows
     linearly within a case, so the scan is quadratic, but the pool is made of
     separate cases, so the pooled slope should sit below 2.
  3. Bucket-queue time slope vs m: 1.0 (tolerance +/- 0.2).
  4. Heap at m = 8000: about 80 ms, tolerance x/÷ 3. Linear scan at m = 8000: about
     1.5 s, tolerance x/÷ 3.
  5. Linear scan / heap time ratio at m = 8000: about 20, tolerance x/÷ 3.
  6. Heap / bucket-queue time ratio at m = 8000: about 3, tolerance x/÷ 2.5. The
     bucket queue wins because there are only 10 priorities.
  7. The linear scan's comparisons at m = 8000 are about 3 million, tolerance
     x/÷ 2 (backlog about m^2/6 per case, summed over the pooled cases).
  8. All three algorithms release alarms in the identical order on every input, and
     no alarm is released before its arrival tick (no tolerance).
- **Reasoning:** The sample summary shows 1.29 to 1.74 alarms per tick on tiers M, L
  and X against one release per tick, so a backlog builds and drains within each
  case. The scan costs the backlog size per release, which gives roughly m^2/6 per
  case, while the heap pays about log2(backlog) per alarm. Pooling joins independent
  cases, so the scan's growth should be less than quadratic. I have not looked at
  the number of distinct priorities in the data; the proposal assumed 10. The
  absolute times assume about 0.5 microseconds per elementary step in Python, as
  in Modules B and C, and I am least sure of the 20x ratio.
- **After the run:**
  - **Measured vs predicted:**
    | # | Prediction | Measured | Verdict |
    |---|---|---|---|
    | 1 | Heap time slope 1.15 +/- 0.25 | 1.058 +/- 0.128 (95% CI), R2 0.9957 | Held |
    | 2 | Linear-scan time slope 1.7 +/- 0.35 | 1.903 +/- 0.170, R2 0.9976 | Held, at the upper end |
    | 3 | Bucket-queue time slope 1.0 +/- 0.2 | 1.101 +/- 0.122, R2 0.9964 | Held |
    | 4a | Heap at m=8000 about 80 ms (x/÷ 3) | 65.6 ms | Held |
    | 4b | Linear scan at m=8000 about 1.5 s (x/÷ 3) | 1.539 s | Held |
    | 5 | Linear scan / heap time ratio at m=8000 about 20 (x/÷ 3) | 23.47 | Held |
    | 6 | Heap / bucket time ratio at m=8000 about 3 (x/÷ 2.5) | 1.33 | Held, low end |
    | 7 | Linear-scan comparisons at m=8000 about 3 million (x/÷ 2) | 11,820,005 | Missed (about 4x higher) |
    | 8 | All algorithms release the identical order and no alarm before its arrival | agree=True and status OK on all 22 cases, all 7 days and all five pooled sizes; the scaling run asserts it; the Module D tests pass | Held |
  - **What I got wrong and why:**
    - The linear-scan comparisons were about 4x my estimate. I assumed the pool is
      made of independent cases whose backlogs drain separately, giving about
      m^2/6 per case. The measured peak backlog is a roughly constant share of m
      (200/500 = 0.40, 401/1000 = 0.40, 751/2000 = 0.38, 1481/4000 = 0.37,
      2896/8000 = 0.36). That fits a single backlog that never drains: arrivals
      come at 1.3 to 1.7 per tick, against one release per tick, and the pooled
      cases are placed back to back, so each case starts while the previous
      backlog is still waiting. With an average backlog of about 1,480 and 8,000
      releases, the scan needs about 11.8 million comparisons. This explanation is
      consistent with the figures; I did not test it with a different pool order.
    - The scan's slope (1.903) is therefore close to 2, not the 1.7 I expected for
      a pool of separate cases.
    - The heap / bucket ratio was 1.33, not 3. The bucket queue did 2.75x fewer
      operations (216,675 vs 595,300) but only ran 1.33x faster, because each
      release checks priority levels from the top down and the per-operation
      overhead in Python is similar for both.
    - The data property the proposal relies on holds, with exceptions: 16 of the 22
      cases have 8 to 10 distinct priorities, but 2-01 and 2-49 have only 6, and
      1-14 has 7 (2-49 has 2,368 alarms on 6 levels, which would favour the bucket
      queue even more). Alarms per tick range from 1.29 to 1.74 on tiers M, L and X
      (as the proposal said); 3-16 (tier S) reaches 2.91.
  - **Campaign extra alarm:** On the days with an added alarm (priority 9 on day 2,
    priority 10 on day 5), it was released at tick 0 on 20 of 22 cases on day 2
    and on 21 of 22 on day 5. The exceptions were released at tick 1 or tick 3,
    because other alarms of equal or higher priority were already waiting at tick 0.
  - **Theory vs measurement clash:** Operation counts and time agree here, unlike
    in Modules B and C: the scan did 24.9x the heap's operations (14.79M vs 0.595M)
    and ran 23.5x slower. The extrapolation error from four sizes to m=8000 was
    9.0% (heap), 21.0% (scan) and 20.1% (bucket queue). For the scan the cause is
    visible in the data: its time ratio between successive sizes rose from 3.0x to
    4.35x, so the growth steepens toward 2 and a four-point fit underestimates
    the last size. The bucket queue's times are small (2 to 49 ms), so noise is the
    likely cause there (hypothesis).

### Entry 5: Module E (radio logs) KMP vs naive, edit-distance DP vs memoised recursion, Huffman vs fixed-length code, scaling with N, n and the trap case
- commit 8d3893ca9f4a9858428abe65a49701213e21a4d8 (HEAD -> main)
- Module E: updated the prediction_log
- Author: hasnain-afkar <i242557@isb.nu.edu.pk>
- Date:   Sat Nov 28 14:13:53 2026 +0500

    
- **Experiment:** Three parts, each on five geometric sizes. Time: 1 warm-up, median of 5, IQR. Logs are the `radio_log` parts joined in part order; pooled logs are joined by one underscore (an alphabet symbol, so pooled patterns can match across a join).
  - **(a) Phrase search, ordinary text:** pooled sample log in sample order, N = 6,250; 12,500; 25,000; 50,000; 100,000. Fixed pattern set: the six patterns of case 1-40 (lengths 2 to 40). Primary: KMP. Baseline: naive matching. Both must return identical start positions (overlaps included).
  - **(a) Phrase search, trap:** prefixes of the case 2-49 log (`I5` repeated), N = 3,500; 7,000; 14,000; 28,000; 56,000, with its own six patterns (`I5`, `I5I5`, and four near-misses of length 8, 12, 20, 40 ending in `IA`).
  - **(b) Edit distance:** pooled reports (A and B each joined by an underscore in sample order), prefixes of length n = 63, 125, 250, 500, 1000 on both sides. Primary: DP with traceback and edit script. Baseline: memoised recursion. Recursion limit is left at Python's default.
  - **(c) Huffman:** pooled sample log, N as in (a) ordinary. Primary: Huffman with own heap, tie key (frequency, smallest symbol in the subtree). Baseline: fixed-length code (ceil(log2 s) bits).
  - **Quality runs on all 22 sample cases (no timing):**
    - every `radio_patterns` count against KMP and naive;
    - edit distance against `edit_bound`;
    - Huffman bits against fixed-length bits.
  - **Operation counts:**
    - naive: character comparisons;
    - KMP: failure-table comparisons (preprocessing) and matching comparisons (selection);
    - DP: cells computed;
    - memo: calls and cells filled;
    - Huffman: symbols counted (preprocessing); heap comparisons + moves + code-assignment steps (selection);
    - fixed-length: symbols encoded.
- **Expected winner:**
  - Search, ordinary text: tie on operations; the faster one on the clock is uncertain.
  - Search, trap: KMP clearly.
  - Edit distance: DP, because the memoised recursion cannot finish the larger sizes.
  - Huffman: shorter code than fixed-length on every case, equal time.
- **Numerical prediction (with tolerance):**
  1. (a) ordinary: time slope vs N is 1.0 (tolerance +/- 0.2) for both KMP and naive.
  2. (a) ordinary: naive comparisons at N = 100,000 are about 6.3 N = 630,000 (tolerance +/- 15%). KMP matching comparisons are about the same (naive / KMP between 0.9 and 1.15). Time at N = 100,000 for both is about 0.2 s (x/÷ 3), and the two are within a factor 1.5 of each other either way.
  3. (a) trap: time slope vs N is 1.0 (tolerance +/- 0.2) for both, because the pattern lengths are fixed; the trap shows as a constant factor, not a slope.
  4. (a) trap, N = 56,000: naive comparisons about 2.57 million (tolerance +/- 3%). KMP matching comparisons about 8 N = 448,000 (tolerance +/- 10%). Naive / KMP operations about 5.7 (tolerance +/- 15%).
  5. (a) trap, pattern of length 40 alone, N = 56,000: naive about 1.15 million comparisons (+/- 3%), KMP about 1.5 N = 84,000 (+/- 10%).
  6. (a) trap: naive time about 0.5 s (x/÷ 3); KMP about 0.15 s (x/÷ 3); naive / KMP time about 3.5 (x/÷ 2).
  7. (a) quality: KMP and naive both reproduce the `count` of all 132 patterns on the 22 sample cases (no tolerance), and 42 of them are 0.
  8. (b) DP time slope vs n: 2.0 (tolerance +/- 0.3). DP cells are (n+1)(p+1), about 1.0 million at n = 1000 (+/- 5%). DP at n = 1000 takes about 0.4 s (x/÷ 3). Peak memory at n = 1000 is about 8 MB (x/÷ 2), since the traceback keeps the full table.
  9. (b) memoised recursion completes at n = 63, 125, 250 and fails with a RecursionError at n = 500 and 1000 (no tolerance). Where it completes, cells filled equal the DP's cells (within 0.1%), calls are about 3 x cells (+/- 10%), and time is about 3 x the DP's at n = 250 (x/÷ 2).
  10. (b) every DP distance is at most `edit_bound`, every edit script applied to report A gives report B with cost equal to the distance, and the memoised distance equals the DP distance wherever it completes (no tolerance).
  11. (c) Huffman and fixed-length time slopes vs N are 1.0 (tolerance +/- 0.2), and their time ratio at N = 100,000 is about 1.0 (x/÷ 1.5).
  12. (c) Heap comparisons + moves are almost constant across N (all five sizes within 20% of each other), about 900 (x/÷ 2), because s <= 38.
  13. (c) Huffman bits / fixed-length bits (6 bits) on the pooled log: about 0.80 (tolerance +/- 0.07). On 2-49 the ratio is exactly 1.00 (Huffman bits = N = 56,624). On every sample case the ratio is at most 1.00, and every code is prefix-free with Kraft sum 1, equals the heap-free reference length, and decodes back to the log (no tolerance).
- **Reasoning:**
  - On ordinary text over 38 symbols a naive scan mostly fails at the first character, so it costs about 1.05 N per pattern. KMP costs about 1.03 N, so I expect equal operation counts and a near-tie on the clock, with KMP's extra branching possibly slower in Python.
  - The trap is periodic over two symbols. A near-miss of length m is matched up to its last character at every second position, so naive costs about N(m+1)/2 per pattern. KMP falls back from the last mismatch in a cycle of 3 comparisons per 2 text characters, which gives 1.5 N. The two figures are counted by hand from those two loops, so predictions 4 and 5 are nearly deterministic.
  - Edit-distance DP fills (n+1)(p+1) cells, so growth is quadratic. The memoised version recurses to depth n + p because it explores the delete and insert chains, and about 1,000 frames is Python's default limit. So it should fail near n = 500. This is a planned clash between the baseline and the platform. I record it as FAIL with a note and do not raise the limit.
  - Huffman has at most 38 symbols, so its heap work is tiny and the O(N) symbol count dominates time. Letter frequencies in the logs are skewed, so I expect about 4.8 bits per symbol against 6. The absolute times assume about 0.3 microseconds per comparison in a pure Python loop; this is my least certain number, and in Modules B and C my per-step estimates were too low.

- **After the run:**
- **After the run:**
- **Commit after run:** (paste `git log -1` here)
  - **Measured vs predicted:**
    | # | Prediction | Measured | Verdict |
    |---|---|---|---|
    | 1 | (a) ordinary time slope 1.0 +/- 0.2, KMP and naive | KMP 0.965 +/- 0.071 (R2 0.9984); naive 0.979 +/- 0.073 (R2 0.9984) | Held |
    | 2a | Naive comparisons at N=100,000 about 630,000 (+/- 15%) | 633,243 (6.33 N) | Held |
    | 2b | Naive / KMP matching comparisons between 0.9 and 1.15 | 1.01 | Held |
    | 2c | Both times about 0.2 s (x/÷ 3) | KMP 0.0506 s, naive 0.0572 s | Missed (lower limit 0.067 s) |
    | 2d | The two times within a factor 1.5 | Naive / KMP 1.13 | Held |
    | 3 | (a) trap time slope 1.0 +/- 0.2, both | KMP 1.021 +/- 0.134; naive 0.992 +/- 0.040 | Held |
    | 4 | Trap N=56,000: naive about 2.57 M (+/- 3%), KMP about 448,000 (+/- 10%), ratio 5.7 (+/- 15%) | 2,574,929; 447,964; 5.75 | Held |
    | 5 | Length-40 pattern: naive about 1.15 M (+/- 3%), KMP about 84,000 (+/- 10%) | 1,147,220; 83,981 | Held |
    | 6 | Trap time: naive 0.5 s (x/÷ 3), KMP 0.15 s (x/÷ 3), ratio 3.5 (x/÷ 2) | 0.197 s; 0.054 s; 3.65 | Held, both times near the lower limit |
    | 7 | Both reproduce all 132 pattern counts; 42 are zero | 132 of 132; 42 zero; agree=True on all 22 cases | Held |
    | 8a | DP time slope 2.0 +/- 0.3 | 2.138 +/- 0.088 (R2 0.9995) | Held |
    | 8b | DP cells at n=1000 about 1.0 M (+/- 5%) | 1,002,001 | Held |
    | 8c | DP time at n=1000 about 0.4 s (x/÷ 3) | 0.196 s | Held |
    | 8d | DP peak memory at n=1000 about 8 MB (x/÷ 2) | 28.1 MB | Missed (upper limit 16 MB) |
    | 9a | Memo completes at 63, 125, 250; RecursionError at 500, 1000 | As predicted | Held |
    | 9b | Memo cells equal DP cells (0.1%); calls about 3 x cells (+/- 10%) | Cells equal; calls/cells 2.91, 2.95, 2.98 | Held |
    | 9c | Memo time about 3 x DP at n=250 (x/÷ 2) | 7.74 x | Missed (upper limit 6) |
    | 10 | Distance <= edit_bound; scripts valid; memo equals DP where it completes | 22 of 22 within bound (equal 13, below 9); script_ok on all 22; memo agrees on the 15 cases with a memo quality row and in the tests | Held (the 7 larger cases have no memo row) |
    | 11a | Huffman and fixed-length time slopes 1.0 +/- 0.2 | Huffman 0.782 +/- 0.306 (R2 0.9565); fixed 0.974 +/- 0.055 | Missed for Huffman, held for fixed-length |
    | 11b | Huffman / fixed time ratio at N=100,000 about 1.0 (x/÷ 1.5) | 2.81 | Missed |
    | 12 | Heap comparisons + moves within 20% across N, about 900 (x/÷ 2) | 1,223; 1,214; 1,192; 1,197; 1,181 | Held |
    | 13a | Pooled Huffman / fixed bits about 0.80 (+/- 0.07) | 0.829 at N=100,000 (0.829 to 0.839 over sizes) | Held |
    | 13b | 2-49 ratio 1.00 (bits = 56,624) | 1.00; 56,624 bits | Held |
    | 13c | Ratio <= 1 on every case; prefix-free, Kraft sum 1, reference length, round trip | Largest 1.00 (2-49); prefix_free and roundtrip True on all rows; Module E tests pass (47 of 47) | Held |
  - **What I got wrong and why:**
    - Search times on ordinary text were about 4x below my guess: about 0.08 to 0.09 us per comparison against the 0.3 us I assumed. The trap times were also low (naive 0.08 us, KMP 0.12 us per comparison). This is the opposite direction to Modules B and C.
    - DP memory was 28.1 MB, about 28 bytes per cell, not 8. I likely counted only the 8-byte list reference per cell and not the integer objects that Python allocates for values above 256 (hypothesis, not tested).
    - The memo was 7.74x slower than the DP at n=250, not 3x. I appear to have taken the call count (about 3 per cell) as the time ratio, but a Python function call with a cache lookup costs more than one DP cell update (hypothesis). Its peak memory at n=250 was also 13x the DP's (6.75 MB against 0.52 MB).
    - Huffman took 2.81x as long as fixed-length, not the same time. Both examine all N symbols and their total operations are close (101,256 against 100,038), so equal operation counts did not mean equal time. A likely cause is that counting frequencies costs more per symbol than finding the alphabet (hypothesis, not profiled).
    - Huffman's slope (0.782) fell below 0.8. Its times are small (1.1 to 8.7 ms) and the first two sizes are almost equal (1.12 and 1.18 ms), so fixed overhead or timing noise at small N is the likely cause (hypothesis). The CI (+/- 0.306) still includes 1.0.
  - **Theory vs measurement clash:**
    - Trap search: naive did 5.75x KMP's matching comparisons but was only 3.65x slower, so a KMP comparison costs more time than a naive one (about 0.12 us against 0.08 us).
    - Ordinary search: operations were nearly equal (1.01) and naive was 1.13x slower. The gap is small compared with the timing spread at some sizes.
    - Edit distance: memo calls + cells are about 4x the DP's cells at n=250, but its time is 7.74x. At n=500 and 1000 it does not finish at all: the O(np) bound says nothing about recursion depth n + p.
    - Huffman: heap work stays flat (1,181 to 1,223) while the symbol count grows with N, so the O(s log s) tree building is negligible here and total time follows the O(N) count.
    - Extrapolation from four sizes to the fifth erred by 5.7% (KMP) and 12.4% (naive) on ordinary text, 19.5% and 7.0% on the trap, 11.9% (edit DP), 23.6% (Huffman) and 5.1% (fixed-length).

### Entry 6: Module F (network planning) Kruskal with union-find vs Prim with heap, scaling with V and density, and the sample maps on the seven campaign days
- commit 07a774cd135cd1de875b89db421818c943026ea7 (HEAD -> main)
-  Module F: wrote my predictions for this module in prediction log
- Author: hasnain-afkar <i242557@isb.nu.edu.pk>
- Date:   Sat Nov 28 19:53:25 2026 +0500

   
- **Experiment:** Minimum-cost cable layout over the locations reachable from the HQ (location 0) after the day's closures. Roads are ordered by (cable, road_no), a total order, so the layout is unique and both algorithms must return the same set of roads. Networks are not pooled.
  - **Scaling, E = 3V:** random connected graphs from seed 84 + V (random spanning tree plus extra roads, as in Module B), V = 250, 500, 1000, 2000, 4000, E = 3V, cable uniform integer 1 to 100, no closures.
  - **Scaling, sparse:** same V and seeds, E = round(1.15 V). Sample tiers L and X have E/V from 1.05 to 1.42, median 1.15, so this is the shape of the real maps. E = 3V is the proposal's upper bound.
  - **Quality, no timing:** all 22 sample cases on all 7 campaign days. Closures: day 1 none; days 2 to 5 waves 0 to 3 (wave i mod number of waves); days 6 and 7 the union of all waves. 154 case-days.
  - **Primary:** Kruskal. First the reachable component by BFS (ascending ids) and its open roads; then sort them by (cable, road_no) with the project's own merge sort; union-find with union by size and path halving; stop once V_r - 1 roads are accepted (V_r = reachable locations).
  - **Baseline:** Prim with a binary heap and lazy deletion, started at the HQ. Heap key (cable, road_no, location); stops once V_r - 1 roads are accepted.
  - **Time:** 1 warm-up, median of 5, IQR; peak memory by tracemalloc for one extra run.
  - **Operation counts:**
    - Kruskal: `pre` = adjacency entries built (2 per open road) + BFS (locations visited + edges examined) + sort (key comparisons + element placements); `select` = edges examined + find steps (parent pointers followed) + unions.
    - Prim: `pre` = adjacency entries built; `select` = edges examined + heap pushes + heap pops (heap comparisons and moves in the note).
    - total = pre + select.
- **Expected winner:** Prim with heap on time and on total operations at both densities. Kruskal's selection pass (`select`) should be slightly cheaper than Prim's; its sort is what costs. This goes against the proposal's primary choice (Kruskal), so a clash is likely and will be reported.
- **Numerical prediction (with tolerance):**
  1. Time slope vs V: Kruskal 1.15 (+/- 0.25), Prim 1.1 (+/- 0.25), in both series.
  2. E = 3V, V = 4000 (E = 12,000): Kruskal about 130 ms, Prim about 40 ms (each x/÷ 3); Kruskal / Prim time about 3 (x/÷ 2.5).
  3. Sparse, V = 4000 (E = 4,600): Kruskal about 45 ms, Prim about 14 ms (each x/÷ 3); Kruskal / Prim time about 3 (x/÷ 2.5).
  4. E = 3V, V = 4000, Prim: adjacency entries exactly 24,000; edges examined within 1% of 24,000; pushes about 12,000 (-2%/+0%); pops about 11,500 (+/- 12%).
  5. E = 3V, V = 4000, Kruskal:
     - sort operations about 315,000 (+/- 10%);
     - unions exactly 3,999;
     - edges examined about 11,500, that is 0.96 E (0.90 E to 1.00 E);
     - find steps about 1.7 per edge examined, about 19,500 (x/÷ 2), and between 1 and 3 per edge at every size with max/min below 1.5.
  6. E = 3V, V = 4000: Kruskal total / Prim total operations about 5.6 (x/÷ 1.5); `select` only, Kruskal / Prim about 0.75 (x/÷ 1.5). Sparse, V = 4000: sort operations about 107,000 (+/- 10%); total ratio about 5 (x/÷ 1.5).
  7. Early exit: Kruskal edges examined / roads in the component is 0.96 (0.90 to 1.00) at E = 3V and at least 0.99 (0.97 to 1.00) at E = 1.15 V. On day 1 of every tier L and X sample case it is at least 0.97.
  8. Peak memory at V = 4000, E = 3V: Kruskal about 4 MB, Prim about 3 MB (each x/÷ 3), ratio about 1.3 (x/÷ 2).
  9. Quality: on every one of the 154 case-days both algorithms return the identical set of roads and the same cable cost; the layout has exactly V_r - 1 roads and connects every reachable location (no tolerance). The same holds on every scaling input.
  10. Edge cases: the HQ is alone (V_r = 1, no roads, cost 0) on 6 of 154 case-days: 3-16 days 3, 6, 7 and 1-46 days 4, 6, 7. Both algorithms return an empty layout there without error (no tolerance). On day 1 every sample map is fully reachable (V_r = V) on 22 of 22 cases.
  11. Day 1, tier L and X sample cases: Kruskal total / Prim total operations between 3 and 8 on every case; MST cable cost is 65% to 97% of the total cable of all roads of the case.
- **Reasoning:**
  - The two algorithms differ in what they pay per edge. Kruskal's own merge sort costs about 22 to 26 comparisons plus placements per edge. In Module C the sort cost about 22 operations per window at 0.28 microseconds each, which gives about 315,000 operations for 12,000 edges. Prim does about 4 operations per edge, and in Module B the heap code cost about 0.74 microseconds per operation (edges examined + pushes + pops). That is why I expect Prim to win by about 3x in time and about 5x in total operations, even though both are O(E log E) or O(E log V) on paper. The proposal justified Kruskal by "sorting edges is cheap"; I now doubt that for a pure-Python sort.
  - Prim pushes every road exactly once, when its first end enters the tree, so pushes are about E and edges examined are 2E. Pops stop when the heaviest road of the layout is reached.
  - Kruskal's early exit saves little. The last road accepted is the one that connects the last isolated location. At E = 3V only about 27 of 4,000 locations hang by one road, so the heaviest accepted road sits near the 96th percentile of cable costs. At E = 1.15 V about 1,100 locations hang by one road, so the percentile is about 99.9%.
  - Union-find with union by size and path halving keeps finds almost flat, so I expect a small, constant number of parent steps per edge. This is my least certain structural number.
  - The sample maps are near-trees (E/V 1.00 to 2.43, median 1.15 on tiers L and X), so most roads are in the layout. Closures often cut the map: on 3-16 and 1-46 the HQ is cut off from every other location on some days, so the empty layout is a real case, not a corner case.
  - The absolute times assume 0.28 microseconds per sort operation and 0.74 microseconds per heap operation from Modules C and B; Module E's simple loops ran faster than I assumed (0.08 microseconds), so absolute times are the most likely misses, and the ratios should be better predicted than the times.

- **After the run:**
- **Commit after run:** (paste `git log -1` here after you commit results_F.csv, fit_F.txt and the tests)
  - **Measured vs predicted:**
    | # | Prediction | Measured | Verdict |
    |---|---|---|---|
    | 1a | E = 3V time slope: Kruskal 1.15 +/- 0.25, Prim 1.1 +/- 0.25 | Kruskal 1.131 +/- 0.076 (95% CI), R2 0.9986; Prim 1.157 +/- 0.063, R2 0.9991 | Held |
    | 1b | Sparse time slope: Kruskal 1.15 +/- 0.25, Prim 1.1 +/- 0.25 | Kruskal 1.063 +/- 0.135, R2 0.9953; Prim 1.130 +/- 0.016, R2 0.9999 | Held |
    | 2a | E = 3V, V = 4000: Kruskal about 130 ms (x/÷ 3) | 71.7 ms | Held, lower half |
    | 2b | E = 3V, V = 4000: Prim about 40 ms (x/÷ 3) | 86.1 ms | Held, upper half |
    | 2c | E = 3V, V = 4000: Kruskal / Prim time about 3 (x/÷ 2.5) | 0.83 | Missed (lower limit 1.2) |
    | 3a | Sparse, V = 4000: Kruskal about 45 ms (x/÷ 3) | 23.2 ms | Held, lower half |
    | 3b | Sparse, V = 4000: Prim about 14 ms (x/÷ 3) | 28.2 ms | Held, upper half |
    | 3c | Sparse, V = 4000: Kruskal / Prim time about 3 (x/÷ 2.5) | 0.82 | Missed (lower limit 1.2) |
    | 4a | Prim adjacency entries exactly 24,000 | 24,000 | Held |
    | 4b | Prim edges examined within 1% of 24,000 | 23,999 | Held |
    | 4c | Prim pushes about 12,000 (-2%/+0%) | 12,000 | Held |
    | 4d | Prim pops about 11,500 (+/- 12%) | 11,892 (+3.4%) | Held |
    | 5a | Kruskal sort operations about 315,000 (+/- 10%) | 316,476 (+0.5%) | Held |
    | 5b | Kruskal unions exactly 3,999 | 3,999 | Held |
    | 5c | Kruskal edges examined about 11,500 = 0.96 E (0.90 E to 1.00 E) | 11,892 = 0.991 E | Held, upper end |
    | 5d | Find steps about 19,500 (x/÷ 2) | 19,213 (1.62 per edge examined) | Held |
    | 5e | Find steps per edge examined between 1 and 3 at every size, max/min below 1.5 | 1.53 to 1.62 over the five sizes, max/min 1.06 | Held |
    | 6a | E = 3V, V = 4000: Kruskal total / Prim total operations about 5.6 (x/÷ 1.5) | 403,580 / 71,891 = 5.61 | Held |
    | 6b | E = 3V, V = 4000: `select` only, Kruskal / Prim about 0.75 (x/÷ 1.5) | 35,104 / 47,891 = 0.73 | Held |
    | 6c | Sparse, V = 4000: sort operations about 107,000 (+/- 10%) | 112,145 (+4.8%) | Held |
    | 6d | Sparse, V = 4000: total ratio about 5 (x/÷ 1.5) | 147,211 / 27,593 = 5.34 | Held |
    | 7a | Kruskal edges examined / roads in component 0.96 (0.90 to 1.00) at E = 3V | 0.824 (V=250), 0.882 (500), 0.982 (1000), 0.982 (2000), 0.991 (4000) | Held for V >= 1000, missed at V = 250 and 500 |
    | 7b | Same ratio at least 0.99 (0.97 to 1.00) at E = 1.15 V | 0.997 to 1.000 over the five sizes | Held |
    | 7c | Day 1 of every tier L and X sample case: ratio at least 0.97 | 0.991 to 1.000 over the 7 cases | Held |
    | 8a | Peak memory V = 4000, E = 3V: Kruskal about 4 MB (x/÷ 3) | 3.99 MB | Held |
    | 8b | Prim about 3 MB (x/÷ 3) | 2.90 MB | Held |
    | 8c | Kruskal / Prim memory about 1.3 (x/÷ 2) | 1.38 (sparse: 1.43) | Held |
    | 9 | Both algorithms return the identical road set and cost on all 154 case-days and every scaling input; V_r - 1 roads; every reachable location connected | 154 of 154 identical, status OK on every row, 0 invalid layouts; all five E = 3V and all five sparse sizes agree; `test_sample_cases_all_days` and `test_random_against_bruteforce` pass | Held |
    | 10a | HQ alone (V_r = 1) on 6 of 154 case-days: 3-16 days 3, 6, 7 and 1-46 days 4, 6, 7; both return an empty layout without error | Exactly those 6 case-days, layout_roads = 0 and cost = 0 for both algorithms; `test_hq_alone_on_day_6_gives_empty_layout` passes | Held |
    | 10b | Day 1: every sample map fully reachable (22 of 22) | 22 of 22 (`test_day1_every_sample_map_fully_reachable` passes) | Held |
    | 11a | Day 1, tier L and X: Kruskal total / Prim total between 3 and 8 on every case | 4.34 to 5.01 | Held |
    | 11b | Day 1, tier L and X: MST cable cost is 65% to 97% of the total cable of the case | 53.3% to 92.2% | Missed (lower end 12 points below) |
  - **What I got wrong and why:**
    - Prim did not win on time. I predicted Kruskal / Prim of about 3 in both series; measured 0.83 (E = 3V) and 0.82 (sparse), so Kruskal was about 18% faster at V = 4000. The direction is the same at every E = 3V size (ratios 0.87, 0.88, 0.83, 0.80, 0.83). On the sparse series Kruskal was faster at four of five sizes (0.95, 0.97, 0.92, 0.82); at V = 500 Prim was faster (ratio 1.10). The gap at V = 4000 (E = 3V: 14.4 ms) is smaller than the IQR of either run (17.4 ms and 17.6 ms), so the order is clear only because it repeats across sizes.
    - I compared unlike counts. My Prim count (edges + pushes + pops = 71,891) leaves out heap key comparisons, which are in `note` as `heap_cmp` (303,735 at V = 4000, about 12.7 per push or pop), while Kruskal's count includes the sort's comparisons and placements. If the heap comparisons are added, Prim is 375,626 against Kruskal's 403,580, a ratio of 1.07 (sparse: 129,697 against 147,211, 1.14). That removes most of the 5.6x gap, but Prim is still about 1.2x slower in time, so it does not remove the whole clash. This reading is consistent with the figures; I did not profile it.
    - Absolute times were off in opposite directions. Kruskal took 71.7 ms against my 130 ms (0.55x) and 23.2 ms against 45 ms (0.51x). The whole Kruskal run cost 0.178 microseconds per counted operation, so the sort cost at most 0.23 microseconds per operation against the 0.28 I took from Module C. Prim took 86.1 ms against my 40 ms (2.2x) and 28.2 ms against 14 ms (2.0x): 1.20 microseconds per counted operation against the 0.74 I took from Module B. The heap comparisons that I did not count are the likely reason (hypothesis, not profiled).
    - The early exit saves less than I estimated at small V, and more at large V. At E = 3V the share of roads Kruskal examines was 0.824 at V = 250 and 0.882 at V = 500, below my range of 0.90 to 1.00, and 0.982 to 0.991 for V = 1000 to 4000, above my point estimate of 0.96. I reasoned from V = 4000 only. A likely cause is that the last accepted road is set by the location whose cheapest road is dearest, and the maximum over more locations sits at a higher percentile (hypothesis, not tested with other seeds).
    - The MST cable share on day 1 of tiers L and X was 53.3% to 92.2%, not 65% to 97%. My range came from the share of roads in the layout, (V - 1) / E, which is 70% to 95% on these maps. The layout takes the cheaper roads, so its cable share is lower than its road share. The log prints only the minimum and maximum, so I cannot say which case has the 53.3% (hypothesis: one of the densest maps, 7-47 or 2-41, whose layouts hold about 70% of the roads).
    - Smaller deviations, all inside tolerance: pops were 3.4% above my estimate (11,892 against 11,500), and find steps per edge were 1.62 against my 1.7.
  - **Theory vs measurement clash:**
    - Operation counts say Prim wins (Kruskal does 5.61x its operations at E = 3V and 5.34x on sparse maps); measured time says Kruskal wins by about 1.2x. This is the same kind of clash as in Modules B and C, here caused partly by how the two counts are defined (heap comparisons are reported but not in the Prim total). Both Prim pops and Kruskal edges examined stop at the same heaviest layout road (618, 1,323, 2,945, 5,891, 11,892 at the five E = 3V sizes), so the two algorithms do the same amount of useful work and differ only in cost per step.
    - Proposal choice: the proposal named Kruskal as the primary. Wall-clock time supports that choice (Kruskal faster in 9 of 10 size and density pairs), operation counts do not, and the time gap is within the timing spread at V = 4000. Decision: keep Kruskal as the primary and Prim as the baseline, report both measures, and do not claim a clear winner. (Confirm this before it goes into the README and the report.)
    - Extrapolation from four sizes to V = 4000 erred by 0.7% (Kruskal) and 6.1% (Prim) at E = 3V, and by 16.3% (Kruskal) and 2.9% (Prim) on sparse maps. Timing noise is large at these sizes: the IQR was 47% of the median for sparse Kruskal at V = 4000 (10.9 ms on 23.2 ms), 46% for Prim at V = 2000 with E = 3V (18.1 ms on 39.1 ms) and 24% for Kruskal at V = 4000 with E = 3V. Noise is the likely cause of the 16.3% and of the wide slope interval for sparse Kruskal (+/- 0.135); this is a hypothesis, and more repeats on a quieter machine would test it.
  - **Reachability observations:**
    - Where the reachable component is much smaller than the map, building the adjacency lists dominates both algorithms, so their totals nearly coincide: 1-34 day 4 has 3 of 117 locations reachable and totals of 254 (Kruskal) and 247 (Prim); 1-40 day 3 has 2 of 710 and totals 1,244 and 1,241. The ratio of about 5 holds only when most of the map is reachable.
    - The HQ is alone on 6 case-days (3-16 days 3, 6, 7; 1-46 days 4, 6, 7), as predicted. Both algorithms return an empty layout of cost 0 there, and the campaign should treat that as "no cable needed", not as an error.
    - Day 6 and 7 closures (union of all waves) cut the reachable set sharply on the large cases (day 6: 4-48 reaches 151 of 2,055 locations, 7-47 reaches 51 of 1,861, 1-40 reaches 2 of 710, 1-46 reaches 1 of 1,575), so the layout shrinks once the flood closes the roads.