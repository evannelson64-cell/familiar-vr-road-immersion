#!/usr/bin/env python3
"""
SUMO -> WebSocket bridge.

Runs SUMO headless (via TraCI) and streams every simulated vehicle's pose to
any connected browser at ~10 Hz.  The browser (index.html) renders these as AI
traffic on top of the Ìlú world.

Coordinate frame
----------------
SUMO here is a *cartesian* plain-XML network built from the Yorkville polylines:
    sumo x = world east   (metres)
    sumo y = world north  (metres)
and the world is x = east, z = south, so the browser does:
    worldX = sumoX - centerX
    worldZ = -sumoY - centerZ
    yaw    = -angleRad          (see index.html: forward = (-sin y, -cos y))

Usage
-----
    bridgevenv/bin/python bridge/sumo_bridge.py \
        --sumo deps/sumo/bin/sumo \
        --config net/sumo.sumocfg \
        --port 8765
"""

import argparse
import asyncio
import json
import math
import os
import secrets
import sys

import websockets

try:
    import traci
    import traci.constants as tc
except ImportError:  # pragma: no cover
    traci = None


CLIENTS = {}          # ws -> {"id": str, "pose": [x, z, yaw, speed] | None}
TOKEN = None          # set from --token / TRAFFIC_TOKEN; None = no auth
RADIUS = 500.0        # only stream cars this close to a player that sent a pose
EGO_REMOVE = set()    # ego vehicle ids waiting for removal from SUMO
EGO_IDS = set()
EGO_ROUTES = set()    # helper routes we created, so we only remove real ones


def vehicle_subscriptions():
    return [
        tc.VAR_POSITION,
        tc.VAR_ANGLE,
        tc.VAR_SPEED,
        tc.VAR_ROAD_ID,
        tc.VAR_TYPE,
    ]


async def broadcast(payload):
    """Send the state to each client, only the vehicles near that client's pose."""
    if not CLIENTS:
        return
    sends = []
    for ws, c in list(CLIENTS.items()):
        if c["role"] == "wheel":
            continue
        pose = c["pose"]
        if pose:
            px, py = pose[0], -pose[1]          # viewer z (south) -> SUMO y (north)
            vs = [v for v in payload["vehicles"]
                  if math.hypot(v["x"] - px, v["y"] - py) < RADIUS]
        else:
            vs = payload["vehicles"]
        msg = json.dumps({**payload, "n": len(vs), "vehicles": vs}, separators=(",", ":"))
        sends.append(ws.send(msg))
    await asyncio.gather(*sends, return_exceptions=True)


async def handler(ws):
    if TOKEN:
        try:
            hello = json.loads(await asyncio.wait_for(ws.recv(), 5))
            if not secrets.compare_digest(str(hello.get("hello", "")), TOKEN):
                await ws.close(4001, "bad token")
                return
        except Exception:
            return
    c = {"id": secrets.token_hex(3), "pose": None, "role": "player"}
    CLIENTS[ws] = c
    print(f"[bridge] client connected ({len(CLIENTS)} total)")
    try:
        await ws.send(json.dumps({"type": "hello", "version": 1}))
        async for msg in ws:
            try:
                m = json.loads(msg)
            except Exception:
                continue
            if m.get("role") == "wheel":      # a steering-wheel reader, not a viewer
                c["role"] = "wheel"
                continue
            w = m.get("w")
            if c["role"] == "wheel" and isinstance(w, list) and len(w) == 4 and all(isinstance(q, (int, float)) for q in w):
                out = json.dumps({"type": "wheel", "s": w[0], "t": w[1], "b": w[2], "btn": int(w[3])}, separators=(",", ":"))
                await asyncio.gather(*(o.send(out) for o, oc in list(CLIENTS.items()) if oc["role"] != "wheel"),
                                     return_exceptions=True)
                continue
            p = m.get("p")
            if isinstance(p, list) and len(p) == 4 and all(isinstance(q, (int, float)) for q in p):
                c["pose"] = p
    except websockets.exceptions.ConnectionClosed:
        pass   # tunnel/browser dropped; finally below removes the client
    finally:
        CLIENTS.pop(ws, None)
        EGO_REMOVE.add(f"ego_{c['id']}")
        print(f"[bridge] client gone ({len(CLIENTS)} total)")


def update_egos():
    """Mirror each connected player into SUMO as an 'ego' vehicle so AI cars react to them."""
    for eid in list(EGO_REMOVE):
        if eid in EGO_IDS:
            try:
                traci.vehicle.remove(eid)
            except traci.exceptions.TraCIException:
                pass
            EGO_IDS.discard(eid)
        # Drop the helper route too, so a later player with the same id can reuse it.
        route_id = f"r_{eid}"
        if route_id in EGO_ROUTES:
            try:
                traci.route.remove(route_id)
            except traci.exceptions.TraCIException:
                pass
            EGO_ROUTES.discard(route_id)
        EGO_REMOVE.discard(eid)
    live = set(traci.vehicle.getIDList())
    for c in CLIENTS.values():
        if not c["pose"]:
            continue
        x, z, yaw, spd = c["pose"]
        eid = f"ego_{c['id']}"
        if eid not in live:
            if "ego" not in traci.vehicletype.getIDList():
                traci.vehicletype.copy("DEFAULT_VEHTYPE", "ego")
                traci.vehicletype.setLength("ego", 4.3)
                traci.vehicletype.setWidth("ego", 1.9)
            route_id = f"r_{eid}"
            # The ego can reach the end of its short route and be removed by
            # SUMO while the route stays behind. Re-adding that route id raises
            # "Could not add route", so only create it once and remember it.
            if route_id not in EGO_ROUTES:
                try:
                    edge = next(e for e in traci.edge.getIDList() if not e.startswith(":"))
                    traci.route.add(route_id, [edge])
                    EGO_ROUTES.add(route_id)
                except (StopIteration, traci.exceptions.TraCIException):
                    pass
            try:
                traci.vehicle.add(eid, route_id, typeID="ego")
            except traci.exceptions.TraCIException:
                continue   # route missing/invalid; retry on the next step
            traci.vehicle.setSpeedMode(eid, 0)
            traci.vehicle.setLaneChangeMode(eid, 0)
            EGO_IDS.add(eid)
        # keepRoute=0 snaps to the nearest road. (keepRoute=2, off-network, crashes SUMO 1.29.)
        try:
            traci.vehicle.moveToXY(eid, "", 0, x, -z, (-math.degrees(yaw)) % 360, keepRoute=0)
        except traci.exceptions.TraCIException:
            pass
        try:
            traci.vehicle.setSpeed(eid, max(0.0, spd))
        except traci.exceptions.TraCIException:
            pass


def scale_vehicle_types(scale):
    """Speed up (or slow) every AI vehicle type by a uniform factor.

    The routes file caps cars at maxSpeed 13.9 m/s with speedFactor 0.9, so
    raising only one of the two would clamp on faster roads. Scaling both keeps
    the effective desired speed 1.8x the original everywhere. Only types
    defined by the traffic routes are touched: SUMO's built-in DEFAULT_* types
    (bikes, pedestrians, etc.) and the player's synthetic 'ego' stay unchanged.
    """
    if not scale or abs(scale - 1.0) < 1e-6:
        return
    try:
        types = [t for t in traci.vehicletype.getIDList()
                 if t != "ego" and not t.startswith("DEFAULT_")]
    except Exception:
        types = []
    for tid in types:
        try:
            max_speed = traci.vehicletype.getMaxSpeed(tid)
            factor = traci.vehicletype.getSpeedFactor(tid)
            traci.vehicletype.setMaxSpeed(tid, max_speed * scale)
            traci.vehicletype.setSpeedFactor(tid, factor * scale)
            print(f"[bridge] traffic speed x{scale:g} on '{tid}': "
                  f"maxSpeed {max_speed:.2f}->{max_speed * scale:.2f} m/s, "
                  f"speedFactor {factor:.2f}->{factor * scale:.2f}")
        except traci.exceptions.TraCIException as err:
            print(f"[bridge] traffic speed scale failed on '{tid}': {err}", file=sys.stderr)
    if not types:
        print("[bridge] traffic speed scale: no vehicle types found yet", file=sys.stderr)


def start_sumo(args):
    if traci is None:
        print("[bridge] traci not importable", file=sys.stderr)
        sys.exit(1)
    cmd = [args.sumo, "-c", args.config, "--no-step-log", "true"]
    if args.seed is not None:
        cmd += ["--seed", str(args.seed)]
    if args.step_length:
        cmd += ["--step-length", str(args.step_length)]
    print("[bridge] launching:", " ".join(cmd))
    traci.start(cmd)
    scale_vehicle_types(args.traffic_speed_scale)


def warm_up(args):
    """Fast-forward so there is traffic the moment a client connects."""
    if args.warmup > 0:
        target = float(args.warmup)
        print(f"[bridge] warming up to t={target:.0f}s …")
        while traci.simulation.getTime() < target:
            traci.simulationStep()
        print(f"[bridge] warm-up done: {len(traci.vehicle.getIDList())} vehicles")


def restart_sumo(args):
    """Start a fresh SUMO run once the finite route file has drained."""
    EGO_IDS.clear()
    EGO_ROUTES.clear()
    EGO_REMOVE.clear()
    try:
        traci.close()
    except Exception:
        pass
    start_sumo(args)
    warm_up(args)


async def simulate(args):
    """Step SUMO and broadcast; pace to real time."""
    loop = asyncio.get_running_loop()
    step_len = float(args.step_length or 0.1)

    warm_up(args)

    while True:
        # The Yorkville route file only covers the first hour of sim time.
        # Instead of holding an empty map for the rest of the session, start
        # a fresh SUMO run so AI traffic keeps flowing during long drives.
        if (not args.stop_when_empty
                and traci.simulation.getMinExpectedNumber() == 0
                and traci.simulation.getTime() > 5):
            print(f"[bridge] simulation drained at t={traci.simulation.getTime():.0f}s; restarting fresh traffic")
            restart_sumo(args)

        t0 = loop.time()
        update_egos()
        traci.simulationStep()
        sim_time = traci.simulation.getTime()

        vehicles = []
        for vid in traci.vehicle.getIDList():
            if vid in EGO_IDS:
                continue   # the player is drawn by the viewer itself
            # subscribe lazily then read the cached results on later steps
            x, y = traci.vehicle.getPosition(vid)
            ang = traci.vehicle.getAngle(vid)
            spd = traci.vehicle.getSpeed(vid)
            vehicles.append({
                "id": vid,
                "x": round(x, 3),
                "y": round(y, 3),
                "a": round(ang, 2),
                "v": round(spd, 3),
                "e": traci.vehicle.getRoadID(vid),
                "k": traci.vehicle.getTypeID(vid),
            })

        signals = []
        try:
            for tls in traci.trafficlight.getIDList():
                signals.append({"id": tls, "s": traci.trafficlight.getRedYellowGreenState(tls)})
        except Exception:
            pass

        await broadcast({
            "type": "state",
            "t": round(sim_time, 2),
            "n": len(vehicles),
            "vehicles": vehicles,
            "signals": signals,
        })

        # Stop when SUMO has no more vehicles *and* the sim ended.
        if args.stop_when_empty and traci.simulation.getMinExpectedNumber() == 0 and sim_time > 5:
            print("[bridge] simulation empty; holding last frame")
            await asyncio.sleep(1.0)
            continue

        elapsed = loop.time() - t0
        await asyncio.sleep(max(0.0, step_len - elapsed))


# ---------------------------------------------------------------------------
# Mock mode: no SUMO needed. Drives fake cars along the real Yorkville
# polylines so the browser integration (frame, orientation, HUD) can be tested
# while the engine builds.
# ---------------------------------------------------------------------------
def load_mock_roads(sample_path, center, count):
    data = json.load(open(sample_path))
    roads = [r["points"] for r in data["roads"] if len(r.get("points", [])) >= 2]
    cx, cz = center

    def mid_dist(pts):
        mx = sum(p[0] for p in pts) / len(pts)
        mz = sum(p[1] for p in pts) / len(pts)
        return math.hypot(mx - cx, mz - cz)

    roads.sort(key=mid_dist)
    return roads[: max(count * 2, count)]


def polyline_point(pts, s):
    rem = s
    for k in range(len(pts) - 1):
        ax, az = pts[k]
        bx, bz = pts[k + 1]
        seg = math.hypot(bx - ax, bz - az)
        if rem <= seg or k == len(pts) - 2:
            t = rem / seg if seg else 0.0
            return (ax + (bx - ax) * t, az + (bz - az) * t,
                    math.atan2(bx - ax, bz - az))
        rem -= seg
    return pts[-1][0], pts[-1][1], 0.0


async def simulate_mock(args):
    roads = load_mock_roads(args.sample, (-1708.0, 671.0), args.mock)
    cars = []
    for i in range(args.mock):
        road = roads[i % len(roads)]
        cars.append({"id": f"mock_{i}", "road": road, "s": (i * 37.0) % 200.0,
                     "v": 6.0 + (i % 5)})
    t = 0.0
    dt = 0.1
    while True:
        t += dt
        vehicles = []
        for car in cars:
            pts = car["road"]
            total = sum(math.hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1])
                        for k in range(len(pts) - 1))
            car["s"] = (car["s"] + car["v"] * dt) % max(total, 1.0)
            x, z, yaw = polyline_point(pts, car["s"])
            # world heading forward = (sin, cos); SUMO angle is clockwise from
            # north, and world z is south, so angle = 180 - degrees(yaw).
            ang = (180.0 - math.degrees(yaw)) % 360.0
            vehicles.append({"id": car["id"], "x": round(x, 3), "y": round(-z, 3),
                             "a": round(ang, 2), "v": car["v"], "e": "mock", "k": "mock"})
        await broadcast({"type": "state", "t": round(t, 2), "n": len(vehicles),
                         "vehicles": vehicles, "signals": []})
        await asyncio.sleep(dt)


async def main_async(args):
    if args.mock:
        print(f"[bridge] MOCK mode: {args.mock} fake vehicles, no SUMO")
        server = await websockets.serve(handler, args.host, args.port, max_size=None)
        print(f"[bridge] websocket listening on ws://{args.host}:{args.port}")
        try:
            await simulate_mock(args)
        finally:
            server.close()
            await server.wait_closed()
        return
    start_sumo(args)
    server = await websockets.serve(handler, args.host, args.port, max_size=None)
    print(f"[bridge] websocket listening on ws://{args.host}:{args.port}")
    try:
        await simulate(args)
    finally:
        server.close()
        await server.wait_closed()
        try:
            traci.close()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sumo", default=os.environ.get(
        "SUMO_BIN", "/Volumes/Untitled/sumo_work/deps/sumo/bin/sumo"))
    ap.add_argument("--config", default=os.environ.get(
        "SUMO_CONFIG", "/Volumes/Untitled/sumo_work/net/sumo.sumocfg"))
    ap.add_argument("--host", default="127.0.0.1",
                    help="use 0.0.0.0 only for LAN testing; tunnels connect via localhost")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--step-length", type=float, default=0.1)
    ap.add_argument("--traffic-speed-scale", type=float, default=1.8,
                    help="multiply AI vehicle desired speeds (default 1.8x)")
    ap.add_argument("--warmup", type=float, default=120.0,
                    help="fast-forward this many sim seconds before streaming")
    ap.add_argument("--stop-when-empty", action="store_true")
    ap.add_argument("--mock", type=int, default=0,
                    help="run N fake vehicles without SUMO (integration testing)")
    ap.add_argument("--sample", default=os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "yorkville_sample.json"))
    ap.add_argument("--token", default=os.environ.get("TRAFFIC_TOKEN"),
                    help="require clients to send {\"hello\": TOKEN} first")
    args = ap.parse_args()
    global TOKEN
    TOKEN = args.token
    try:
        asyncio.run(main_async(args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
