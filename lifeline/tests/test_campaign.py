"""Campaign coordinator (Section 7.4): plays seven days on one case of the master dataset.

Each day, in this order (Section 7.4):
  1. apply the day's changes (storm, shortage, dangerous area, ... see EVENTS)
  2. check whether the destination is reachable; if not the trip is skipped
  3. choose the route                         Module B  (Dijkstra; baselines Bellman-Ford, fewest roads)
  4. load the truck (days 1 to 6, trip made)  Module A  (DP; baseline ratio greedy)
  5. choose the rescue windows                Module C  (weighted DP; baselines earliest-finish, value greedy)
  6. process the alarm stream                 Module D  (heap; baselines linear scan, first-come-first-served)
  7. lay the cable network                    Module F  (Kruskal; baseline Prim)
Steps 5 to 7 do not depend on the trip. Every step records its input, its decision, the
constraints it checked and the baseline result, so the report can show them side by side.

An invalid or infeasible step never crashes the run: module input errors are caught, recorded on
that day (status ERROR) and the campaign goes on. A failed constraint check marks the day FAIL.

Run:
  uv run python src/campaign.py --case 1-40                 readable output for one case
  uv run python src/campaign.py --suite                     the five cases of the report
  uv run python src/campaign.py --scenario                  the deliberately difficult scenario
  uv run python src/campaign.py --case 1-40 --json results/campaign
"""
import argparse
import json
import sys
from pathlib import Path

from modules.routing import (case_graph, dijkstra, bellman_ford, bfs, route, walk,
                             RoutingInputError)
from modules.knapsack import (knapsack_dp, knapsack_greedy, crate_arrays, KnapsackInputError)
from modules.scheduling import (windows_from_df, available, weighted_dp, earliest_finish,
                                greedy_value, SchedulingInputError)
from modules.alarm_queue import (alarms_from_df, add_day_alarms, heap_queue, linear_scan,
                                 AlarmInputError)
from modules.network import kruskal, prim, case_inputs, NetworkInputError

EVENTS = {1: "Normal", 2: "Storm", 3: "Food shortage", 4: "Dangerous area",
          5: "Medical emergency", 6: "Flood", 7: "Evacuation"}
# value multipliers by crate category (Section 7.4); value = floor(base * factor)
MULTIPLIERS = {2: {3: 2}, 3: {0: 2}, 5: {2: 3}}
NO_LOADING_DAYS = {7}
HIGH_PRIORITY = 9                     # alarms of priority >= 9 are reported separately
DEFAULT_SUITE = ["1-07", "2-28", "1-20", "1-40", "4-48"]   # includes tier L (1-40) and a trap (4-48)
CAPACITY_KEYS = ("capacity", "truck_capacity", "truck_cap", "cap", "w")
STEP_ERRORS = (RoutingInputError, KnapsackInputError, SchedulingInputError, AlarmInputError,
               NetworkInputError)


class CampaignError(ValueError):
    """The campaign cannot run (bad case) or a step reached an impossible state."""


# ---- case checks ----------------------------------------------------------------------
def truck_capacity(meta):
    """Truck capacity from the case row (sheet cases). The column name is looked up by name."""
    lower = {str(k).lower(): v for k, v in meta.items()}
    keys = [k for k in CAPACITY_KEYS if k in lower] or [k for k in lower if "cap" in k]
    if not keys:
        raise CampaignError(f"no truck capacity in the case row; columns are {sorted(lower)}")
    try:
        value = int(float(lower[keys[0]]))
    except (TypeError, ValueError):
        raise CampaignError(f"truck capacity {lower[keys[0]]!r} is not a number") from None
    if value < 0:
        raise CampaignError(f"truck capacity {value} is negative")
    return value


def check_case(case):
    for table in ("locations", "roads", "waves", "crates", "windows", "incidents"):
        if table not in case:
            raise CampaignError(f"case {case.get('case_id')!r} has no table {table!r}")
    meta = case.get("meta", {})
    for k in ("target_0", "target_1", "target_2"):
        if k not in meta:
            raise CampaignError(f"case {case.get('case_id')!r} has no {k}")
    return truck_capacity(meta)


def tier_of(case_id):
    k = int(str(case_id).split("-")[1])
    return "S" if k < 20 else "M" if k < 40 else "L" if k < 46 else "X"


# ---- helpers --------------------------------------------------------------------------
def _trip_possible(dist, target):
    return 0 <= target < len(dist) and dist[target] is not None


def _compatible(windows):
    """Pairwise compatible: touching windows (finish == next start) are fine."""
    ws = sorted(windows, key=lambda w: (w[1], w[2]))
    return all(a[2] <= b[1] for a, b in zip(ws, ws[1:]))


def _waits(order, ticks, arrival, ids=None):
    sel = [(a, t) for a, t in zip(order, ticks) if ids is None or a in ids]
    return [t - arrival[a] for a, t in sel]


def _mean(xs):
    return round(sum(xs) / len(xs), 3) if xs else 0.0


def fifo_release(alarms):
    """Simple policy for comparison: first come, first served, one alarm per tick."""
    order, ticks, t = [], [], 0
    for aid, tick, _ in sorted(alarms, key=lambda a: (a[1], a[0])):
        t = max(t, tick)
        order.append(aid)
        ticks.append(t)
        t += 1
    return order, ticks


# ---- the seven steps ------------------------------------------------------------------
def _route_step(case, day, check):
    adj, target, closed = case_graph(case, day)
    dj, bf, fw = dijkstra(adj, 0), bellman_ford(adj, 0), bfs(adj, 0)
    reach = sum(d is not None for d in dj.dist)
    out = {"target": target, "locations": len(adj), "closed_roads": len(closed),
           "reachable_locations": reach, "dijkstra_ops": dj.ops["total"],
           "bellman_ford_ops": bf.ops["total"]}
    check("Dijkstra and Bellman-Ford agree on every location", dj.dist == bf.dist)
    check("BFS and Dijkstra reach the same locations",
          [h is None for h in fw.hops] == [d is None for d in dj.dist])
    if not _trip_possible(dj.dist, target):
        out.update(trip=False, reason=f"destination {target} unreachable "
                                      f"({reach} of {len(adj)} locations reachable)")
        return out
    path = route(dj.parent, dj.dist, 0, target)
    if path is None:
        raise CampaignError(f"destination {target} reported reachable but no route was found")
    cost, roads = walk(adj, path)
    check("route cost equals the reported cost", cost == dj.dist[target])
    check("route uses no closed road", not set(roads) & set(closed))
    check("Bellman-Ford finds the same cost", bf.dist[target] == cost)
    fp = route(fw.parent, fw.hops, 0, target)
    fewest = walk(adj, fp)[0] if fp else None
    check("no route is cheaper than the cheapest", fewest is None or fewest >= cost)
    out.update(trip=True, path=path, roads=roads, hops=len(path) - 1, cost=cost,
               bellman_ford_cost=bf.dist[target], fewest_roads_cost=fewest,
               fewest_roads_hops=None if fp is None else len(fp) - 1)
    return out


def _load_step(case, day, capacity, trip, check):
    if day in NO_LOADING_DAYS:
        return {"made": False, "reason": "evacuation: no loading"}
    if not trip:
        return {"made": False, "reason": "trip skipped, nothing is loaded"}
    df = case["crates"]
    weights, values = crate_arrays(df, MULTIPLIERS.get(day))
    ids = sorted(int(x) for x in df["crate_id"])
    dp, gr = knapsack_dp(weights, values, capacity), knapsack_greedy(weights, values, capacity)
    check("load weight is within the truck capacity", dp.weight <= capacity)
    check("loaded value equals the sum of the chosen crates",
          dp.value == sum(values[i] for i in dp.chosen))
    check("the DP value is never below the greedy value", dp.value >= gr.value)
    return {"made": True, "crates": len(weights), "capacity": capacity,
            "multipliers": MULTIPLIERS.get(day, {}),
            "chosen_crates": [ids[i] for i in dp.chosen], "weight": dp.weight, "value": dp.value,
            "greedy_value": gr.value, "greedy_weight": gr.weight,
            "dp_ops": dp.ops, "greedy_ops": gr.ops}


def _windows_step(case, day, check):
    ws = windows_from_df(case["windows"])
    av = available(ws, day)
    wmap = {w[0]: w for w in av}
    dp, ef, vg = weighted_dp(av), earliest_finish(av), greedy_value(av)
    check("chosen windows are available today", all(i in wmap for i in dp.chosen))
    check("chosen windows are pairwise compatible", _compatible([wmap[i] for i in dp.chosen]))
    check("window value equals the sum of the chosen windows",
          dp.value == sum(wmap[i][3] for i in dp.chosen))
    check("no algorithm beats the DP on value", dp.value >= vg.value and dp.value >= ef.value)
    check("no algorithm beats earliest-finish on count",
          ef.count >= dp.count and ef.count >= vg.count)
    return {"windows": len(ws), "available": len(av), "unavailable": len(ws) - len(av),
            "chosen": dp.chosen, "count": dp.count, "value": dp.value,
            "earliest_finish_count": ef.count, "earliest_finish_value": ef.value,
            "greedy_value": vg.value, "greedy_count": vg.count,
            "dp_ops": dp.ops["total"], "greedy_ops": vg.ops["total"]}


def _alarm_step(case, day, check):
    base = alarms_from_df(case["incidents"])
    alarms = add_day_alarms(base, day)
    added = [a for a in alarms if a not in base]
    arrival = {a[0]: a[1] for a in alarms}
    hq, ls = heap_queue(alarms), linear_scan(alarms)
    check("heap and linear scan release the same order", hq.order == ls.order and hq.ticks == ls.ticks)
    check("every alarm is released exactly once", sorted(hq.order) == sorted(arrival))
    check("one alarm per tick, none before its arrival",
          all(b > a for a, b in zip(hq.ticks, hq.ticks[1:]))
          and all(t >= arrival[a] for a, t in zip(hq.order, hq.ticks)))
    waits = _waits(hq.order, hq.ticks, arrival)
    high = {a[0] for a in alarms if a[2] >= HIGH_PRIORITY}
    f_order, f_ticks = fifo_release(alarms)
    out = {"alarms": len(alarms), "added": added, "peak_backlog": hq.peak,
           "mean_wait": _mean(waits), "max_wait": max(waits, default=0),
           "high_priority": len(high),
           "high_priority_mean_wait": _mean(_waits(hq.order, hq.ticks, arrival, high)),
           "fifo_high_priority_mean_wait": _mean(_waits(f_order, f_ticks, arrival, high)),
           "fifo_mean_wait": _mean(_waits(f_order, f_ticks, arrival)),
           "heap_ops": hq.ops["total"], "scan_ops": ls.ops["total"]}
    for a in added:
        out["added_alarm"] = {"alarm_id": a[0], "priority": a[2],
                              "released_at": hq.ticks[hq.order.index(a[0])],
                              "fifo_released_at": f_ticks[f_order.index(a[0])]}
    return out


def _cable_step(case, day, check):
    n, roads, closed = case_inputs(case, day)
    k = kruskal(n, roads, 0, closed)
    p = prim(n, roads, 0, closed, k.reachable)
    by_no = {r[0]: r for r in roads}
    check("Kruskal and Prim return the same layout", k.roads == p.roads and k.cost == p.cost)
    check("layout has one road fewer than the reachable locations", len(k.roads) == k.reachable - 1)
    check("layout uses no closed road", not set(k.roads) & set(closed))
    check("cable cost equals the sum of the chosen roads",
          k.cost == sum(by_no[rn][3] for rn in k.roads))
    return {"locations": n, "linked": k.reachable, "roads": len(k.roads), "cost": k.cost,
            "prim_cost": p.cost, "kruskal_ops": k.ops["total"], "prim_ops": p.ops["total"]}


# ---- one day, one campaign ------------------------------------------------------------
def play_day(case, day, capacity=None):
    """Play one day on a loaded case (loader.load_case dict). Returns the day's record."""
    if day not in EVENTS:
        raise CampaignError(f"day must be 1..7, got {day!r}")
    capacity = check_case(case) if capacity is None else capacity
    rec = {"case_id": case["case_id"], "day": day, "event": EVENTS[day], "checks": [], "errors": []}

    def check(name, ok):
        rec["checks"].append({"check": name, "ok": bool(ok)})

    def guard(step, fn, *args):
        try:
            return fn(*args)
        except (*STEP_ERRORS, CampaignError) as e:
            rec["errors"].append(f"{step}: {e}")
            return {"error": str(e)}

    rec["route"] = guard("route", _route_step, case, day, check)
    trip = bool(rec["route"].get("trip"))
    rec["load"] = guard("load", _load_step, case, day, capacity, trip, check)
    rec["windows"] = guard("windows", _windows_step, case, day, check)
    rec["alarms"] = guard("alarms", _alarm_step, case, day, check)
    rec["cable"] = guard("cable", _cable_step, case, day, check)
    failed = [c["check"] for c in rec["checks"] if not c["ok"]]
    rec["failed_checks"] = failed
    rec["status"] = "ERROR" if rec["errors"] else "FAIL" if failed else "OK"
    return rec


def _totals(days):
    t = {"days": len(days), "days_ok": sum(d["status"] == "OK" for d in days),
         "trips_made": 0, "trips_skipped": 0, "route_cost": 0, "fewest_roads_extra_cost": 0,
         "load_value": 0, "load_value_greedy": 0, "window_value": 0, "window_value_greedy": 0,
         "window_count": 0, "window_count_greedy": 0, "alarms": 0, "high_priority_wait": 0.0,
         "fifo_high_priority_wait": 0.0, "cable_cost": 0, "checks": 0, "checks_failed": 0}
    for d in days:
        r, l, w, a, c = d["route"], d["load"], d["windows"], d["alarms"], d["cable"]
        if r.get("trip"):
            t["trips_made"] += 1
            t["route_cost"] += r["cost"]
            t["fewest_roads_extra_cost"] += (r["fewest_roads_cost"] or r["cost"]) - r["cost"]
        else:
            t["trips_skipped"] += 1
        if l.get("made"):
            t["load_value"] += l["value"]
            t["load_value_greedy"] += l["greedy_value"]
        if "value" in w:
            t["window_value"] += w["value"]
            t["window_value_greedy"] += w["greedy_value"]
            t["window_count"] += w["count"]
            t["window_count_greedy"] += w["greedy_count"]
        if "alarms" in a:
            t["alarms"] += a["alarms"]
            t["high_priority_wait"] += a["high_priority_mean_wait"]
            t["fifo_high_priority_wait"] += a["fifo_high_priority_mean_wait"]
        if "cost" in c:
            t["cable_cost"] += c["cost"]
        t["checks"] += len(d["checks"])
        t["checks_failed"] += len(d["failed_checks"])
    t["high_priority_wait"] = round(t["high_priority_wait"], 3)
    t["fifo_high_priority_wait"] = round(t["fifo_high_priority_wait"], 3)
    return t


def play_campaign(case, days=range(1, 8)):
    """Play the days on one loaded case and return {case_id, tier, capacity, days, totals}."""
    capacity = check_case(case)
    recs = [play_day(case, d, capacity) for d in days]
    return {"case_id": case["case_id"], "tier": tier_of(case["case_id"]), "capacity": capacity,
            "days": recs, "totals": _totals(recs)}


# ---- readable output ------------------------------------------------------------------
def format_day(rec):
    r, l, w, a, c = rec["route"], rec["load"], rec["windows"], rec["alarms"], rec["cable"]
    out = [f"Day {rec['day']}  {rec['event']:<18} case {rec['case_id']}   [{rec['status']}]"]
    if "error" in r:
        out.append(f"  route   : ERROR {r['error']}")
    elif r["trip"]:
        extra = ""
        if r["fewest_roads_cost"] is not None:
            extra = f"; fewest-roads route {r['fewest_roads_cost']} ({r['fewest_roads_cost'] - r['cost']:+d})"
        out.append(f"  route   : HQ -> {r['target']} cost {r['cost']} over {r['hops']} roads{extra}; "
                   f"{r['closed_roads']} roads closed, {r['reachable_locations']}/{r['locations']} reachable")
    else:
        out.append(f"  route   : {r['reason']} -> trip skipped")
    if "error" in l:
        out.append(f"  load    : ERROR {l['error']}")
    elif l["made"]:
        out.append(f"  load    : {len(l['chosen_crates'])} of {l['crates']} crates, weight {l['weight']}/"
                   f"{l['capacity']}, value {l['value']} (ratio greedy {l['greedy_value']}, "
                   f"{l['value'] - l['greedy_value']:+d})")
    else:
        out.append(f"  load    : none ({l['reason']})")
    if "error" in w:
        out.append(f"  windows : ERROR {w['error']}")
    else:
        out.append(f"  windows : {w['count']} staffed, value {w['value']} (value greedy "
                   f"{w['greedy_value']}, {w['value'] - w['greedy_value']:+d}); max count "
                   f"{w['earliest_finish_count']} (value greedy {w['greedy_count']}); "
                   f"{w['unavailable']} of {w['windows']} unavailable today")
    if "error" in a:
        out.append(f"  alarms  : ERROR {a['error']}")
    else:
        line = (f"  alarms  : {a['alarms']} released, mean wait {a['mean_wait']}, max {a['max_wait']}, "
                f"peak backlog {a['peak_backlog']}; priority>={HIGH_PRIORITY} mean wait "
                f"{a['high_priority_mean_wait']} (first-come {a['fifo_high_priority_mean_wait']})")
        if "added_alarm" in a:
            x = a["added_alarm"]
            line += (f"; added alarm {x['alarm_id']} (p{x['priority']}) released at tick "
                     f"{x['released_at']} (first-come {x['fifo_released_at']})")
        out.append(line)
    if "error" in c:
        out.append(f"  cable   : ERROR {c['error']}")
    else:
        out.append(f"  cable   : {c['linked']}/{c['locations']} locations linked, {c['roads']} roads, "
                   f"cost {c['cost']} (Prim {c['prim_cost']})")
    ok = sum(x["ok"] for x in rec["checks"])
    out.append(f"  checks  : {ok} of {len(rec['checks'])} passed")
    for name in rec["failed_checks"]:
        out.append(f"            FAILED: {name}")
    for e in rec["errors"]:
        out.append(f"            ERROR: {e}")
    return "\n".join(out)


def format_campaign(camp):
    t = camp["totals"]
    head = (f"=== Campaign on case {camp['case_id']} (tier {camp['tier']}, truck capacity "
            f"{camp['capacity']}) ===")
    body = [format_day(d) for d in camp["days"]]
    tail = (f"--- totals: {t['days_ok']}/{t['days']} days OK, trips made {t['trips_made']} "
            f"(skipped {t['trips_skipped']}), route cost {t['route_cost']} (fewest-roads would add "
            f"{t['fewest_roads_extra_cost']}); load value {t['load_value']} (ratio greedy "
            f"{t['load_value_greedy']}); window value {t['window_value']} (value greedy "
            f"{t['window_value_greedy']}); window count {t['window_count']} (value greedy "
            f"{t['window_count_greedy']}); cable cost {t['cable_cost']}; checks {t['checks'] - t['checks_failed']}"
            f"/{t['checks']} passed ---")
    return "\n\n".join([head, *body, tail])


def format_suite(camps):
    rows = ["case   tier  days_ok  trips  route_cost  load(dp/greedy)  windows(dp/greedy)  cable_cost"]
    for c in camps:
        t = c["totals"]
        rows.append(f"{c['case_id']:<6} {c['tier']:<5} {t['days_ok']}/{t['days']:<6} "
                    f"{t['trips_made']}/{t['days']:<4} {t['route_cost']:<11} "
                    f"{t['load_value']}/{t['load_value_greedy']:<13} "
                    f"{t['window_value']}/{t['window_value_greedy']:<15} {t['cable_cost']}")
    return "\n".join(rows)


# ---- the deliberately difficult scenario ------------------------------------------------
def scenario(loader):
    """Two cases where a simple choice goes wrong (see the report, campaign section)."""
    out = ["=== Difficult scenario ===", ""]
    camp = play_campaign(loader.load_case("4-48"))
    out.append("Case 4-48 (shortest-looks-cheapest trap). Fewest roads is not cheapest, and the flood "
               "days cut the destination off:")
    for d in camp["days"]:
        r = d["route"]
        if r.get("trip"):
            out.append(f"  day {d['day']}: cheapest {r['cost']}, fewest-roads {r['fewest_roads_cost']} "
                       f"({r['fewest_roads_cost'] / r['cost']:.2f}x), {r['hops']} roads")
        else:
            out.append(f"  day {d['day']}: {r.get('reason', r.get('error'))} -> trip skipped, no crates loaded")
    out += ["", "Case 7-47 (best-looking-crate trap). Ratio greedy blocks the better combination:"]
    camp2 = play_campaign(loader.load_case("7-47"))
    for d in camp2["days"]:
        l = d["load"]
        if l.get("made"):
            out.append(f"  day {d['day']}: DP value {l['value']}, ratio greedy {l['greedy_value']} "
                       f"({l['greedy_value'] / l['value']:.0%}), capacity {l['capacity']}")
        else:
            out.append(f"  day {d['day']}: no load ({l.get('reason', l.get('error'))})")
    out += ["", "Handled: reachability is checked before routing and loading, so an unreachable "
            "destination skips the trip with a stated reason; the DP is exact on the loading; the "
            "route is the cheapest, not the shortest.",
            "Remaining limitation: a skipped trip delivers nothing, even if part of the way could be "
            "driven or another destination reached; the DP costs O(n W) and would be slow for a very "
            "large truck; alarms, windows and cable still run on skipped days."]
    return "\n".join(out)


# ---- command line ---------------------------------------------------------------------
def _parse_days(text):
    if "-" in text:
        a, b = text.split("-")
        return range(int(a), int(b) + 1)
    return [int(x) for x in text.split(",")]


def main(argv=None):
    ap = argparse.ArgumentParser(description="LIFELINE seven-day campaign")
    ap.add_argument("--case", action="append", help="case id such as 1-40 (repeatable)")
    ap.add_argument("--days", default="1-7", help="days, e.g. 1-7 or 2,5")
    ap.add_argument("--suite", action="store_true", help=f"run {', '.join(DEFAULT_SUITE)}")
    ap.add_argument("--scenario", action="store_true", help="the deliberately difficult scenario")
    ap.add_argument("--json", metavar="DIR", help="also write campaign_<case>.json files into DIR")
    ap.add_argument("--summary", action="store_true", help="print only the one-line-per-case table")
    args = ap.parse_args(argv)

    import loader                                    # needs the cached sample (src/build_cache.py)
    try:
        if args.scenario:
            print(scenario(loader))
            return 0
        cases = DEFAULT_SUITE if args.suite else (args.case or ["1-40"])
        camps = []
        for cid in cases:
            camp = play_campaign(loader.load_case(cid), _parse_days(args.days))
            camps.append(camp)
            if not args.summary:
                print(format_campaign(camp) + "\n")
            if args.json:
                Path(args.json).mkdir(parents=True, exist_ok=True)
                (Path(args.json) / f"campaign_{cid}.json").write_text(
                    json.dumps(camp, indent=1, default=str), encoding="utf-8")
        if len(camps) > 1 or args.summary:
            print(format_suite(camps))
        return 0 if all(c["totals"]["days_ok"] == c["totals"]["days"] for c in camps) else 1
    except (CampaignError, KeyError) as e:
        print(f"campaign cannot run: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())