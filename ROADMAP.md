# Yorkville delivery simulator — feature roadmap

Status after **v0.5.7**: the desktop shortcut, G29 input, WebXR cockpit, SUMO
traffic bridge, detailed CC0 ego car/cabin, lane markings, detailed AI traffic
fleet, medium-poly trees, repositioned centre-dash speed display and the mock
delivery loop (D1–D3 below) are working. **v0.5.2** (`9d7ee52`) is frozen on
`stable-working`.

This document scopes the four requested directions:

1. delivery / DoorDash-style mode (the main goal),
2. pedestrians,
3. traffic-light rendering and control,
4. expanding the map.

---

## 1. Delivery mode

### Player loop

```
Order offered in phone app
  -> accept -> drive to restaurant
  -> park near pickup door -> exit car -> walking mode
  -> walk to counter -> open app -> match order number -> grab bag
  -> carry bag to car -> open trunk -> load bag -> close trunk
  -> drive to customer address using minimap + 3D route guidance
  -> park near highlighted house -> exit car -> walk to porch
  -> leave at door / hand to customer -> optional quick conversation
  -> return to car -> complete delivery (payout + rating) -> next order
```

### Implementation pieces

| Piece | Approach | Reuses / needs |
| --- | --- | --- |
| Order state machine | Explicit states (`offered`, `drive_pickup`, `walk_pickup`, `carry_bag`, `load_bag`, `drive_dropoff`, `walk_dropoff`, `delivered`) in `index.html` with a small save in `localStorage` | New JS module in `index.html` or `delivery.js` |
| Restaurant / customer sites | Pick OSM buildings from the sidecar; expose parking spot, door, counter and porch points as world coordinates | Sidecar building footprints + a small hand-curated site table |
| Restaurant interior | MVP: doorway/window interaction marker at the building. Later: one enterable storefront interior placed at the chosen building or a local portal room | MVP needs no new map geometry |
| Exit / enter car | At low speed, detach camera to a walking pawn at the driver door; re-enter near the door. Desktop: WASD + mouse; VR: thumbstick/teleport + hands; G29 stays drive-only | Existing `solidAt`, `boxIndex`, ground height; new walk controller |
| Pickup interaction | Proximity prompt in world + app overlay. Order number appears on phone and a matching bag label; wrong bags give a gentle retry | Phone UI + bag prop |
| Bag / trunk | Carry bag in hand/attached to player; trunk trigger moves it from hand to a cargo slot on the car | Ego car `userData` + simple prop meshes |
| Routing | A* over the SUMO/OSM road graph from current lane to nearest road point to destination; draw on minimap and as ground arrows/route ribbon | Build graph JSON from the sidecar/SUMO net, or compute in the bridge |
| Minimap | Canvas HUD with local road graph, route polyline, player arrow, destination pin; heading-up or north-up | Sidecar roads scaled to world coords |
| Direction cues | HUD turn arrow + distance, 3D arrows/beacon at turns, destination column visible over houses | New viewer overlay |
| House highlight | Highlight the target building footprint/porch, add a readable house-number sprite and a lit doorstep marker; porch/drop-off placement rule | Sidecar building addresses + small porch slab/door heuristic |
| Phone / app UI | HTML overlay for desktop; in VR attach the same panel as a wrist/off-hand panel or cockpit screen (avoid tiny world-space text) | CSS + plane texture |
| Quick conversation | Proximity-triggered choice UI at the door (Leave at door / Hand it to me / Thanks); text first, optional short voice lines later | Customer anchor at porch; no external service needed |

### Milestones

- **D1 — Route + app shell (1–2 days):** road graph, A* route, minimap,
  destination pin, phone panel with order details.
- **D2 — On-foot + interactions (2–3 days):** exit/enter car, walking
  controller (desktop + VR), proximity prompts, pickup counter and porch
  triggers, highlighted destination.
- **D3 — Complete delivery loop (2–3 days):** order state machine, bag and
  trunk, house-number highlight, drop-off, payout/rating, restart.
- **D4 — Polish (3–5 days):** optional restaurant interior, better porch
  dressing, customer/driver dialogue, audio cues, minimap polish, edge cases.

An end-to-end playable mock MVP (D1–D3) shipped in **v0.5.7**: sidecar road
graph with segment splitting and edge snapping, order/bag matching, walking,
trunk loading, a real house-footprint highlight with address, minimap, route
ribbon/beacon, and desktop + VR controls. D4 polish (restaurant interior,
customer dialogue, audio, better porch dressing) remains open.

---

## 2. Pedestrians

- **Ambient walkers:** 20–30 lightweight CC0 characters (2–4 mesh/animation
  variants) walking sidewalk/path loops generated from OSM footways/paths plus
  a small offset from road edges. Use simple waypoint routes and instanced or
  skinned meshes; avoid full physics.
- **Simulation option:** SUMO can simulate `person`/`personFlow` on sidewalks
  and crossings. The bridge currently only streams `vehicle` data; it can add a
  `persons` array from `traci.person.*` later if we want jaywalking/crossing
  behavior driven by SUMO.
- **Delivery NPCs:** the restaurant worker and customer are fixed interaction
  anchors with idle animations and optional dialogue; they do not need full SUMO
  pedestrian routing.
- **Crossings:** pedestrians should stop at curbs and cross on signal state once
  traffic lights exist; initial version can use scripted crossing points away
  from fast traffic.
- **Collision:** keep walkers non-blocking for the ego car (or add a simple
  avoidance/ghost rule) so the simulator stays comfortable; solid collision is
  needed for the on-foot player against buildings and parked cars.
- **Scope:** 2–4 days for ambient pedestrians; 1–2 additional days to tie them
  to sidewalks, doorways and crossings.

---

## 3. Traffic lights: display and control

The bridge already collects `trafficlight.getRedYellowGreenState()` into a
`signals` array in each state message, but the network currently has no signal
programs and the viewer does not draw signal heads. Work has two halves:

### A. Real signals in SUMO + 3D rendering

1. Mark chosen junctions as `traffic_light` in the SUMO plain-XML network (or
   add real OSM `highway=traffic_signals` nodes through the map pipeline) and let
   `netconvert` generate `<tlLogic>` programs. If the current sample has no
   signals, pick 2–3 main junctions near the delivery route and configure them
   deliberately for the demo.
2. At network build time, export `signals.json` containing, for each TLS id:
   junction position, controlled lane links, approach directions, stop lines and
   phase states. The bridge state string `s` is indexed by controlled link, so
   the viewer can map each lamp to red/amber/green without guessing.
3. In `index.html`, render a signal head at the stop line for each approach
   (pole + housing + three emissive lenses, readable in VR) and update it from
   each `signals` message. Add hanging signals for wide intersections if needed.

### B. Player / operator control

- Add a small command channel on the existing authenticated WebSocket:
  `tls.setPhase`, `tls.setProgram`, `tls.resumeAuto`, with a short timeout so
  an override cannot deadlock traffic.
- Bridge side: call `traci.trafficlight.setPhase`, `setPhaseDuration`,
  `setProgram` and `setRedYellowGreenState` as appropriate; validate ids and
  clamp durations.
- Viewer UI: operator panel or "hold green for my approach" control near the
  intersection; optional delivery priority request when the player's car is
  approaching.
- Later adaptive layer: read lane halting counts / queue lengths in the bridge
  and adjust green splits, or use SUMO's actuated logic with custom parameters.

**Scope:** A (network TLS + export + 3D lamps) 2–3 days; B (manual override +
UI) 1–2 days; adaptive/priority 2–4 days. Traffic lights can ship without
delivery mode and are independent of map expansion.

---

## 4. Expanding the map

The map was generated with **Ìlú** (`ilu==0.1.1`), which pulls OpenStreetMap,
open terrain/land-cover/canopy data, and bakes `yorkville_sample.glb` plus the
`yorkville_sample.json` sidecar. The current command is in `build.sh`:

```bash
.venv/bin/ilu build \
  --bbox 41.63990,-88.43051,41.65427,-88.41128 \
  --style plain --real --max-trees 12000 \
  --json yorkville_sample.json \
  -o yorkville_sample.glb
```

`--bbox` is `south,west,north,east`. The SUMO network is generated from the
same sidecar with `/Volumes/Untitled/sumo_work/net/build_network.py` +
`netconvert` (`--offset.disable-normalization true` is mandatory) and demand
with `make_local_routes.py`.

### Straightforward bbox expansion

1. Widen `--bbox` in `build.sh` around the same centre (or shift it to include
   the main commercial corridor / desired delivery district).
2. Run `./build.sh`; note that GLB size grows with area and tree count (the
   current 1.6 km tile is ~31 MB), so watch initial load time on Quest and GitHub
   Pages.
3. Re-run `build_net.sh` and the route generator so SUMO covers the same sidecar,
   re-check coordinates, and run `./install_app.sh` to update the runtime.
4. Update the local traffic spawn area in `make_local_routes.py` so traffic is
   generated where the player starts.

This is a **single-tile** change: hours, not a rewrite, but load time and VR
memory grow quickly if the tile gets larger than ~2–2.5 km on a side.

### Larger-map / multi-tile expansion

For a 3–5 km+ city area, switch to **tiled streaming**:

- Generate several `ilu` tiles (each with its own GLB + sidecar) and load only
  the tiles within ~1 tile radius of the player; keep SUMO's single network
  covering the whole region.
- Keep a single world coordinate frame (the sidecar origin/center) so SUMO x/y
  and world x/z stay registered across tiles.
- Route players and delivery destinations across tile boundaries with the road
  graph; traffic and routing are global, visuals are local.

That is a larger refactor (several days), best scheduled after delivery mode
proves the core loop on the current map.

---

## Recommended build order

1. **Delivery MVP (D1–D3)** on the current map — it is the point of the project
   and does not depend on lights, pedestrians or a larger map.
2. **Traffic lights A+B** — visible, controllable signals on junctions along
   the delivery route.
3. **Ambient pedestrians** — reuse the walking/NPC anchors from the delivery
   work.
4. **Map expansion** — single-tile widening first; tiled streaming only when
   the delivery loop needs a bigger service area.

Each milestone should get its own git tag and release, leaving
`stable-working` / `v0.5.2` untouched as the last-resort rollback.
