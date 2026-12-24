#!/usr/bin/env python3
"""
One-command expanded-map pipeline for the Yorkville VR simulator.

    python3 expand_map.py                      # 2 km radius (4 km x 4 km) around the house
    python3 expand_map.py --radius 1250        # smaller: ~2.5 km x 2.5 km
    python3 expand_map.py --radius 2000 --max-trees 12000

What it does, in order:
 1. ilu build  --bbox <around ADDRESS>  --style plain --real  (OSM + Copernicus DEM
    elevation + ESA WorldCover land cover + Meta canopy trees)  ->  <name>.glb / <name>.json
 2. build_network.py   (external drive)  road polylines -> SUMO plain-XML nodes/edges
 3. netconvert         junctions joined, traffic lights guessed at major junctions,
                       actuated programs  ->  out/<name>.net.xml
 4. make_local_routes.py  local traffic demand around the Tuma Road spawn
 5. writes net/sumo_<name>.sumocfg (and activates it as sumo.sumocfg with --activate)

The ilu cache is kept on the external drive (XDG_CACHE_HOME) to spare the
internal disk.  The SUMO toolchain lives in /Volumes/Untitled/sumo_work.
"""

import argparse
import math
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ILU_BIN = os.path.join(HERE, ".venv", "bin", "ilu")

SUMO_ROOT = "/Volumes/Untitled/sumo_work"
SUMOLIB_TOOLS = os.path.join(SUMO_ROOT, "src", "sumo-1.29.0", "tools")
NET_DIR = os.path.join(SUMO_ROOT, "net")
OUT_DIR = os.path.join(NET_DIR, "out")
NETCONVERT = os.path.join(SUMO_ROOT, "deps", "sumo", "bin", "netconvert")
CACHE_HOME = os.path.join(SUMO_ROOT, "ilu_cache")

# Must match ADDRESS in index.html (centre of the original 1.6 km sample box).
HOME_LAT, HOME_LON = 41.6470846, -88.4208936
M_PER_DEG_LAT = 111320.0


def log(msg):
    print(f"[expand {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def bbox_for_radius(lat, lon, radius_m):
    """south, west, north, east for a square of half-size radius_m around (lat, lon)."""
    dlat = radius_m / M_PER_DEG_LAT
    dlon = radius_m / (M_PER_DEG_LAT * math.cos(math.radians(lat)))
    return lat - dlat, lon - dlon, lat + dlat, lon + dlon


def run(cmd, env=None, cwd=None):
    log("$ " + " ".join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True, env=env, cwd=cwd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--radius", type=float, default=2000.0,
                    help="metres each way from the house (default 2000 -> 4 km x 4 km)")
    ap.add_argument("--name", default="yorkville_expanded",
                    help="output prefix (glb/json in repo, net/routes on the drive)")
    ap.add_argument("--max-trees", type=int, default=12000)
    ap.add_argument("--no-real", action="store_true",
                    help="skip elevation / land cover / canopy (flat map, no --real)")
    ap.add_argument("--tls-threshold", type=float, default=40.0,
                    help="netconvert --tls.guess.threshold (lower = more lights)")
    ap.add_argument("--no-tls", action="store_true", help="do not create traffic lights")
    ap.add_argument("--spawn-radius", type=float, default=900.0)
    ap.add_argument("--period", type=float, default=4.0)
    ap.add_argument("--skip-ilu", action="store_true",
                    help="reuse existing <name>.glb/.json and only rebuild the SUMO network")
    ap.add_argument("--skip-sumo", action="store_true", help="only run the ilu map build")
    ap.add_argument("--activate", action="store_true",
                    help="also make this map's SUMO config the active net/sumo.sumocfg")
    args = ap.parse_args()

    glb = os.path.join(HERE, args.name + ".glb")
    sidecar = os.path.join(HERE, args.name + ".json")

    # ---- 1. ilu -----------------------------------------------------------------
    if not args.skip_ilu:
        if not os.path.exists(ILU_BIN):
            sys.exit(f"ilu not found at {ILU_BIN} (run install_app.sh / build.sh first)")
        south, west, north, east = bbox_for_radius(HOME_LAT, HOME_LON, args.radius)
        bbox = f"{south:.6f},{west:.6f},{north:.6f},{east:.6f}"
        env = dict(os.environ)
        if os.path.isdir(SUMO_ROOT):
            os.makedirs(CACHE_HOME, exist_ok=True)
            env["XDG_CACHE_HOME"] = CACHE_HOME
        cmd = [ILU_BIN, "build", "--bbox", bbox, "--style", "plain"]
        if not args.no_real:
            cmd.append("--real")
        cmd += ["--max-trees", str(args.max_trees), "--json", sidecar, "-o", glb]
        log(f"bbox {bbox}  ({args.radius * 2:.0f} m square)")
        run(cmd, env=env)
        if not (os.path.exists(glb) and os.path.exists(sidecar)):
            sys.exit("ilu finished but the glb/json outputs are missing")
        log(f"map: {glb} ({os.path.getsize(glb) / 1e6:.1f} MB), {sidecar}")

    if args.skip_sumo:
        return

    # ---- 2. road polylines -> SUMO plain XML -------------------------------------
    for path in (NETCONVERT, os.path.join(NET_DIR, "build_network.py")):
        if not os.path.exists(path):
            sys.exit(f"missing SUMO tool: {path} (is the external drive mounted?)")
    env = dict(os.environ)
    env["PYTHONPATH"] = SUMOLIB_TOOLS + os.pathsep + env.get("PYTHONPATH", "")
    env["SUMO_HOME"] = os.path.join(SUMO_ROOT, "deps", "sumo", "share", "sumo")
    run([sys.executable, "build_network.py", "--input", sidecar,
         "--prefix", args.name, "--out-dir", OUT_DIR], env=env, cwd=NET_DIR)

    # ---- 3. netconvert: topology + traffic lights --------------------------------
    net = os.path.join(OUT_DIR, args.name + ".net.xml")
    cmd = [NETCONVERT,
           "--node-files", os.path.join(OUT_DIR, args.name + ".nod.xml"),
           "--edge-files", os.path.join(OUT_DIR, args.name + ".edg.xml"),
           "--output-file", net,
           "--junctions.join", "true", "--junctions.join-dist", "2.0",
           "--no-turnarounds", "false", "--no-internal-links", "false",
           "--offset.disable-normalization", "true"]
    if not args.no_tls:
        cmd += ["--tls.guess", "true", "--tls.guess.threshold", str(args.tls_threshold),
                "--tls.default-type", "actuated"]
    run(cmd)
    with open(net, encoding="utf-8", errors="replace") as f:
        text = f.read()
    log(f"net: {net} ({os.path.getsize(net) / 1e6:.1f} MB), "
        f"{text.count('<tlLogic')} traffic lights")

    # ---- 4. local traffic demand around the spawn --------------------------------
    trips = os.path.join(OUT_DIR, args.name + ".trips.xml")
    routes = os.path.join(OUT_DIR, "routes_" + args.name.replace("yorkville_", "") + ".rou.xml")
    run([sys.executable, "make_local_routes.py", "--net", net, "--sidecar", sidecar,
         "--radius", str(args.spawn_radius), "--period", str(args.period),
         "--trips", trips, "--routes", routes], env=env, cwd=NET_DIR)

    # ---- 5. SUMO config ----------------------------------------------------------
    cfg_name = "sumo_" + args.name + ".sumocfg"
    cfg = os.path.join(NET_DIR, cfg_name)
    with open(cfg, "w") as f:
        f.write(f'''<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <input>
        <net-file value="out/{args.name}.net.xml"/>
        <route-files value="out/{os.path.basename(routes)}"/>
    </input>
    <time>
        <begin value="0"/>
        <end value="36000"/>
        <step-length value="0.1"/>
    </time>
    <processing>
        <time-to-teleport value="300"/>
        <collision.action value="warn"/>
        <ignore-route-errors value="true"/>
    </processing>
    <report>
        <no-step-log value="true"/>
        <duration-log.statistics value="true"/>
        <verbose value="true"/>
    </report>
</configuration>
''')
    log(f"config: {cfg}")
    if args.activate:
        shutil.copyfile(cfg, os.path.join(NET_DIR, "sumo.sumocfg"))
        log("activated net/sumo.sumocfg")
    log("done. Re-run ./install_app.sh to sync the runtime and viewer.")


if __name__ == "__main__":
    main()
