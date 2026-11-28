"""Bonus: web interface for the LIFELINE engine (Flask, one page).

Shows, for any sample case: the seven-day campaign (route, load, windows, alarms, cable with the
baseline of each step beside it and the constraints checked), a map of the day's routes and cable
layout, and a comparison of all suite cases. It calls the same functions as the tests and the
command line (campaign.py), so nothing is implemented twice.

Run (from the lifeline/ folder, after the data steps in the README):
  uv run python src/app.py            then open http://127.0.0.1:5000
  uv run python src/app.py --port 8080
The server only listens on this computer (127.0.0.1) and keeps no state on disk.
"""
import argparse
import json
import math
from functools import lru_cache
from pathlib import Path

from flask import Flask, Response, abort, send_from_directory

import campaign as cp
import loader
from modules.routing import case_graph, dijkstra, route
from modules.network import kruskal, case_inputs

WEB = Path(__file__).resolve().parent / "web"
app = Flask(__name__, static_folder=None)


def reply(obj, status=200):
    """JSON with python ints/strings only (numpy values fall back to str/int via default)."""
    def default(o):
        try:
            return int(o)
        except (TypeError, ValueError):
            return str(o)
    return Response(json.dumps(obj, default=default), status=status, mimetype="application/json")


@lru_cache(maxsize=None)
def known_cases():
    return tuple(str(c) for c in loader.sample_cases()["case_id"])


@lru_cache(maxsize=8)
def get_case(case_id):
    return loader.load_case(case_id)


@lru_cache(maxsize=16)
def get_campaign(case_id):
    return cp.play_campaign(get_case(case_id))


def need_case(case_id):
    if case_id not in known_cases():
        abort(404, description=f"case {case_id!r} is not in the sample")
    return get_case(case_id)


def need_day(day):
    if day not in cp.EVENTS:
        abort(404, description="day must be 1..7")
    return day


# ---- map layout ------------------------------------------------------------------------
def radial_layout(adj, source=0):
    """Positions for the cheapest-route tree from the HQ: radius = number of roads from the HQ
    (scaled to 0..0.95), the angle range of a subtree is proportional to its number of leaves.
    Unreachable locations are spread on an outer ring. Returns (xy list, reach list, parent)."""
    n = len(adj)
    dj = dijkstra(adj, source)
    kids = [[] for _ in range(n)]
    for v in range(n):
        if v != source and dj.dist[v] is not None and dj.parent[v] >= 0:
            kids[dj.parent[v]].append(v)
    order, stack, depth = [], [source], {source: 0}
    while stack:
        u = stack.pop()
        order.append(u)
        for v in sorted(kids[u], reverse=True):
            depth[v] = depth[u] + 1
            stack.append(v)
    leaves = {}
    for u in reversed(order):
        leaves[u] = max(1, sum(leaves[v] for v in kids[u])) if kids[u] else 1
    top = max(depth.values()) or 1
    xy = [None] * n
    todo = [(source, 0.0, 2 * math.pi)]
    while todo:
        u, a0, a1 = todo.pop()
        r = depth[u] / top * 0.95
        mid = (a0 + a1) / 2
        xy[u] = (round(r * math.cos(mid), 4), round(r * math.sin(mid), 4))
        cur = a0
        for v in sorted(kids[u]):
            span = (a1 - a0) * leaves[v] / leaves[u]
            todo.append((v, cur, cur + span))
            cur += span
    lost = [v for v in range(n) if xy[v] is None]
    for i, v in enumerate(lost):
        ang = 2 * math.pi * i / len(lost)
        xy[v] = (round(1.08 * math.cos(ang), 4), round(1.08 * math.sin(ang), 4))
    return xy, [d is not None for d in dj.dist], dj


def day_map(case, day):
    adj, target, closed = case_graph(case, day)
    xy, reach, dj = radial_layout(adj)
    n, roads, closed2 = case_inputs(case, day)
    ends = {r[0]: (r[1], r[2]) for r in roads}
    lay = kruskal(n, roads, 0, closed2)
    path = route(dj.parent, dj.dist, 0, target) if reach[target] else None
    loc = case["locations"].sort_values("loc_id")
    return {"day": day, "event": cp.EVENTS[day], "target": target, "n": n, "xy": xy, "reach": reach,
            "types": [str(t) for t in loc["type"]] if "type" in loc else [],
            "tree": [[dj.parent[v], v] for v in range(n) if reach[v] and v != 0],
            "cable": [list(ends[rn]) for rn in lay.roads],
            "closed": [list(ends[rn]) for rn in sorted(closed2) if rn in ends],
            "route": path}


# ---- routes ----------------------------------------------------------------------------
@app.route("/")
def index():
    return send_from_directory(WEB, "index.html")


@app.route("/api/cases")
def api_cases():
    return reply([{"case_id": c, "tier": cp.tier_of(c), "suite": c in cp.DEFAULT_SUITE}
                  for c in known_cases()])


@app.route("/api/case/<case_id>/campaign")
def api_campaign(case_id):
    need_case(case_id)
    return reply(get_campaign(case_id))


@app.route("/api/case/<case_id>/day/<int:day>/map")
def api_map(case_id, day):
    return reply(day_map(need_case(case_id), need_day(day)))


@app.route("/api/suite")
def api_suite():
    rows = []
    for cid in cp.DEFAULT_SUITE:
        if cid in known_cases():
            c = get_campaign(cid)
            rows.append({"case_id": cid, "tier": c["tier"], "capacity": c["capacity"], **c["totals"]})
    return reply(rows)


@app.route("/api/scenario")
def api_scenario():
    return reply({"text": cp.scenario(loader)})


@app.errorhandler(404)
def not_found(e):
    return reply({"error": getattr(e, "description", "not found")}, 404)


def main():
    ap = argparse.ArgumentParser(description="LIFELINE web interface")
    ap.add_argument("--port", type=int, default=5000)
    args = ap.parse_args()
    app.run(host="127.0.0.1", port=args.port, debug=False)


if __name__ == "__main__":
    main()