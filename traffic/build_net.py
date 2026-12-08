#!/usr/bin/env python3
"""Build a SUMO network from yorkville_sample.json road polylines.

Using the sidecar (not a fresh OSM download) guarantees SUMO coordinates match
the viewer exactly:   sumo_x = viewer_x   sumo_y = -viewer_z
"""
import json, math, subprocess, sys, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "net"
OUT.mkdir(exist_ok=True)
SNAP = 2.0           # metres: merge nearby polyline endpoints
MIN_SERVICE_LEN = 50 # drop short driveways

d = json.load(open(ROOT / "yorkville_sample.json"))
SPEED = {"tertiary": 15.6, "residential": 11.2, "service": 6.7}  # m/s (35/25/15 mph)
PRIO = {"tertiary": 3, "residential": 2, "service": 1}

def key(p): return (round(p[0] / SNAP), round(p[1] / SNAP))

def plen(pts): return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))

roads = [r for r in d["roads"]
         if r["class"] != "service" or plen(r["points"]) >= MIN_SERVICE_LEN]
cnt = collections.Counter()
for r in roads:
    for p in r["points"]: cnt[key(p)] += 1
    cnt[key(r["points"][0])] += 1; cnt[key(r["points"][-1])] += 1  # endpoints are always nodes

nodes = {}
def node(p):
    k = key(p)
    if k not in nodes: nodes[k] = (f"n{len(nodes)}", p[0], -p[1])
    return nodes[k][0]

edges = []
for ri, r in enumerate(roads):
    pts = r["points"]
    seg = [pts[0]]
    for p in pts[1:]:
        seg.append(p)
        if cnt[key(p)] > 1 or p is pts[-1]:
            a, b = node(seg[0]), node(seg[-1])
            if a != b and plen(seg) > 3:
                shape = " ".join(f"{q[0]:.2f},{-q[1]:.2f}" for q in seg)
                edges.append((f"e{len(edges)}", a, b, r, shape))
            seg = [p]

with open(OUT / "net.nod.xml", "w") as f:
    f.write("<nodes>\n")
    for nid, x, y in nodes.values():
        f.write(f'  <node id="{nid}" x="{x:.2f}" y="{y:.2f}"/>\n')
    f.write("</nodes>\n")
with open(OUT / "net.edg.xml", "w") as f:
    f.write("<edges>\n")
    for eid, a, b, r, shape in edges:
        c = r["class"]
        nm = f' name="{r["name"].replace(chr(34), "")}"' if r.get("name") else ''
        common = f'priority="{PRIO[c]}" numLanes="1" speed="{SPEED[c]}"{nm}'
        f.write(f'  <edge id="{eid}" from="{a}" to="{b}" {common} shape="{shape}"/>\n')
        if not r.get("oneway"):   # two-way road: add the opposite direction
            rev = " ".join(reversed(shape.split(" ")))
            f.write(f'  <edge id="-{eid}" from="{b}" to="{a}" {common} shape="{rev}"/>\n')
    f.write("</edges>\n")

import os
SUMO_BIN = Path(os.environ.get("SUMO_BIN_DIR", "/Volumes/Untitled/sumo_work/deps/sumo/bin"))
subprocess.run([str(SUMO_BIN / "netconvert"),
    "--node-files", str(OUT / "net.nod.xml"), "--edge-files", str(OUT / "net.edg.xml"),
    "-o", str(OUT / "net.net.xml"),
    "--no-turnarounds.except-deadend", "--junctions.corner-detail", "5", "--no-warnings",
    "--offset.disable-normalization", "true"], check=True)
print(f"{len(nodes)} nodes, {len(edges)} edges -> {OUT/'net.net.xml'}")
