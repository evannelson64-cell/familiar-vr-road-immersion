#!/usr/bin/env python3
"""Live traffic bridge: SUMO (TraCI) <-> WebSocket <-> Quest/desktop viewer.

Protocol (JSON, 10 Hz each way)
  client -> server  first message: {"hello": TOKEN}
                    then:          {"p": [x, z, yawRad, speed]}   (viewer 'absolute' coords, see index.html)
  server -> client  {"t": simTime, "v": [[id, x, y, angleDeg, speed, type, length], ...]}
                    x,y are SUMO coords (east, north); angle is degrees clockwise from north.

Backends:  --backend sumo  (real SUMO, needs `sumo` + `traci`)
           --backend fake  (no SUMO: dumb cars gliding along road polylines, for testing the plumbing)
"""
import argparse, asyncio, json, math, os, random, secrets, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NET = Path(__file__).resolve().parent / "net" / "net.net.xml"
DT = 0.1
RADIUS = 350.0   # only stream cars this close to the player
TARGET = 35      # cars kept alive in the sim

class FakeSim:
    """Cars follow sidecar polylines at a constant speed. Plumbing test only."""
    def __init__(self):
        d = json.load(open(ROOT / "yorkville_sample.json"))
        self.roads = [r["points"] for r in d["roads"] if r["class"] != "service" and len(r["points"]) > 1]
        self.cars = []
        for i in range(TARGET):
            self.cars.append({"id": f"f{i}", "r": random.choice(self.roads), "s": random.random() * 100,
                              "v": random.uniform(6, 13), "type": i % 4})
        self.t = 0.0
    def step(self, egos):
        self.t += DT
        out = []
        for c in self.cars:
            pts = c["r"]; seglen = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
            total = sum(seglen)
            c["s"] = (c["s"] + c["v"] * DT) % total
            s = c["s"]
            for (a, b), L in zip(zip(pts, pts[1:]), seglen):
                if s <= L:
                    f = s / L if L else 0
                    x = a[0] + (b[0] - a[0]) * f; z = a[1] + (b[1] - a[1]) * f
                    ang = math.degrees(math.atan2(b[0] - a[0], -(b[1] - a[1]))) % 360
                    out.append([c["id"], x, -z, ang, c["v"], c["type"], 4.5]); break
                s -= L
        return out

class SumoSim:
    TYPES = ["car", "suv", "van", "small"]
    def __init__(self, gui=False):
        import traci, sumolib
        self.traci, self.sumolib = traci, sumolib
        if not NET.exists(): sys.exit(f"{NET} missing - run traffic/build_net.py first")
        self.net = sumolib.net.readNet(str(NET))
        traci.start([os.environ.get("SUMO_BIN", "/Volumes/Untitled/sumo_work/deps/sumo/bin/sumo"), "-n", str(NET),
                     "--step-length", str(DT), "--collision.action", "warn", "--no-warnings",
                     "--default.emergencydecel", "9", "--start", "--quit-on-end"])
        for name, length, accel, vmax, w in [("car", 4.5, 2.6, 15, 1.8), ("suv", 4.9, 2.2, 14, 1.95),
                                             ("van", 5.4, 1.8, 13, 2.0), ("small", 3.8, 2.8, 14, 1.7)]:
            traci.vehicletype.copy("DEFAULT_VEHTYPE", name)
            traci.vehicletype.setLength(name, length); traci.vehicletype.setAccel(name, accel)
            traci.vehicletype.setMaxSpeed(name, vmax); traci.vehicletype.setWidth(name, w)
            traci.vehicletype.setImperfection(name, 0.4); traci.vehicletype.setSpeedFactor(name, 1.0)
            traci.vehicletype.setTau(name, 1.2)
        traci.vehicletype.copy("DEFAULT_VEHTYPE", "ego")
        traci.vehicletype.setLength("ego", 4.3); traci.vehicletype.setWidth("ego", 1.9)
        self.edges = [e.getID() for e in self.net.getEdges() if e.allows("passenger")]
        self.n = 0; self.ego_ids = set(); self._mids = {}
    def _mid(self, eid):
        if eid not in self._mids:
            sh = self.net.getEdge(eid).getShape(); self._mids[eid] = sh[len(sh) // 2][:2]
        return self._mids[eid]
    def _spawn(self, center):
        tr = self.traci
        for _ in range(20):
            a = random.choice(self.edges)
            if center:
                if not 150 < math.dist(self._mid(a), center) < 320: continue
                near = [e for e in self.edges if math.dist(self._mid(e), center) < 700]
                b = random.choice(near)
            else:
                b = random.choice(self.edges)
            if a == b: continue
            r = tr.simulation.findRoute(a, b)
            if r.edges and len(r.edges) > 2:
                vid = f"v{self.n}"; self.n += 1
                tr.route.add(f"r_{vid}", r.edges)
                tr.vehicle.add(vid, f"r_{vid}", typeID=random.choice(self.TYPES), departSpeed="max")
                return
    def step(self, egos):
        tr = self.traci
        for cid, (x, z, yaw, spd) in egos.items():
            eid = f"ego_{cid}"
            if eid not in tr.vehicle.getIDList():
                tr.route.add(f"r_{eid}", [self.edges[0]])
                tr.vehicle.add(eid, f"r_{eid}", typeID="ego")
                tr.vehicle.setSpeedMode(eid, 0); tr.vehicle.setLaneChangeMode(eid, 0)
                self.ego_ids.add(eid)
            tr.vehicle.moveToXY(eid, "", 0, x, -z, (-math.degrees(yaw)) % 360, keepRoute=2)
            tr.vehicle.setSpeed(eid, max(0.0, spd))
        tr.simulationStep()
        centers = [(x, -z) for (x, z, _, _) in egos.values()]
        ids = [v for v in tr.vehicle.getIDList() if v not in self.ego_ids]
        if centers:   # despawn cars nobody can see
            for v in list(ids):
                if min(math.dist(tr.vehicle.getPosition(v), c) for c in centers) > 500:
                    tr.vehicle.remove(v); ids.remove(v)
        live = tr.simulation.getMinExpectedNumber() - len(self.ego_ids)   # includes cars waiting to depart
        for _ in range(max(0, TARGET - live)): self._spawn(random.choice(centers) if centers else None)
        out = []
        for v in ids:
            x, y = tr.vehicle.getPosition(v)
            out.append([v, x, y, tr.vehicle.getAngle(v), tr.vehicle.getSpeed(v),
                        self.TYPES.index(tr.vehicle.getTypeID(v)), tr.vehicle.getLength(v)])
        return out

async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["sumo", "fake"], default="sumo")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--token", default=os.environ.get("TRAFFIC_TOKEN"))
    ap.add_argument("--gui", action="store_true")
    a = ap.parse_args()
    token = a.token or secrets.token_urlsafe(9)
    print(f"[bridge] token: {token}")
    sim = SumoSim(a.gui) if a.backend == "sumo" else FakeSim()
    import websockets
    clients = {}   # ws -> {"pose": ...}

    async def handler(ws):
        try:
            hello = json.loads(await asyncio.wait_for(ws.recv(), 5))
            if not secrets.compare_digest(str(hello.get("hello", "")), token):
                await ws.close(4001, "bad token"); return
        except Exception:
            return
        clients[ws] = {"pose": None, "id": secrets.token_hex(3)}
        print(f"[bridge] client connected ({len(clients)})")
        try:
            async for msg in ws:
                try: p = json.loads(msg).get("p")
                except Exception: continue
                if p and len(p) == 4 and all(isinstance(q, (int, float)) for q in p):
                    clients[ws]["pose"] = p
        finally:
            c = clients.pop(ws, None)
            if c and a.backend == "sumo":
                eid = f"ego_{c['id']}"
                if eid in sim.ego_ids:
                    sim.traci.vehicle.remove(eid); sim.ego_ids.discard(eid)
            print(f"[bridge] client left ({len(clients)})")

    async with websockets.serve(handler, "127.0.0.1", a.port, max_size=4096):
        print(f"[bridge] listening on ws://127.0.0.1:{a.port}  backend={a.backend}")
        nxt = time.monotonic()
        while True:
            egos = {c["id"]: c["pose"] for c in clients.values() if c["pose"]}
            vehicles = sim.step(egos) if (clients or a.backend == "fake") else []
            t = getattr(sim, "t", 0)
            for ws, c in list(clients.items()):
                p = c["pose"]
                if p:
                    near = [v for v in vehicles if math.hypot(v[1] - p[0], v[2] + p[1]) < RADIUS]
                else:
                    near = vehicles
                try:
                    await ws.send(json.dumps({"t": round(t, 2), "v": [[v[0], round(v[1], 2), round(v[2], 2),
                                  round(v[3], 1), round(v[4], 2), v[5], v[6]] for v in near]}, separators=(",", ":")))
                except Exception: pass
            nxt += DT
            await asyncio.sleep(max(0, nxt - time.monotonic()))
            if nxt < time.monotonic() - 1: nxt = time.monotonic()

if __name__ == "__main__":
    try: asyncio.run(main())
    except KeyboardInterrupt: pass
