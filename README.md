# Familiar VR Road Immersion

A browser-based 3D sample of a neighborhood in **Yorkville, Illinois**, built with
[Ìlú](https://github.com/productreelabs/ilu) from OpenStreetMap and open satellite
data. The public build omits the exact street address and the Esri comparison
image; the map itself is centered on the same neighborhood.

Version **v0.5.7** adds a playable **mock delivery mode**: a full three-bag
order at Tuma Street Kitchen, walking to and from the car, magnetic
back-seat bag slots, a
highlighted real house footprint with a floating address, a north-up minimap,
and payout confirmation. It also replaces the map's baked low-poly trees with
**two instanced medium-poly variations** (broadleaf and conifer), and moves the
cockpit speed display down onto the centre dash in front of the centre air vents
so it no longer covers the windscreen.

Previous releases: **v0.5.6** raised AI traffic pace 1.8× and made steering
physics 1.5× more responsive without changing the visual wheel; **v0.5.5** and
**v0.5.4** fixed AI car orientation and clipped traffic roofs; **v0.5.3**
replaced the placeholder AI traffic boxes with five realistic CC0 vehicle models
(saloon, hatchback, SUV, pickup and van); and **v0.4.0** replaced the blocky car
and cockpit with detailed CC0 models (a modern electric hatchback outside and a
charcoal cabin inside). The working v0.5.2 baseline is frozen on the
`stable-working` branch and the
[`v0.5.2` release](https://github.com/evannelson64-cell/familiar-vr-road-immersion/releases/tag/v0.5.2).

## Open the preview

```bash
./serve.sh
```

Then open **<http://localhost:8000/>**. The viewer needs a local server (not a
`file://` URL) because it fetches the model at runtime. To let a headset on your
LAN reach it, run `HOST=0.0.0.0 ./serve.sh` and use your computer's LAN address.

### One-click startup on this Mac

`./launch.sh` starts everything in one shot and is safe to run again:

1. local viewer server on `http://localhost:8000`,
2. the SUMO traffic bridge on `ws://127.0.0.1:8765` (with a persisted token in
   `.traffic_token`),
3. the Logitech G29 reader (it waits for the wheel if it is unplugged),
4. the stable **Tailscale Funnel** public URL for the Quest,
5. Chrome in a dedicated app window already in drive mode.

The same script is wrapped as **`~/Desktop/Yorkville Drive.app`** (double-click
the desktop icon) and a copy in `~/Applications` for Spotlight (`⌘Space` →
“Yorkville”), Launchpad or Raycast — no Dock icon needed and no Terminal window.

Because macOS blocks applets launched from the Desktop from executing scripts
inside `Documents`, `./install_app.sh` copies the viewer, traffic scripts,
Python environment, a matching launcher and a self-contained copy of SUMO +
the Yorkville network into **`~/YorkvilleVR/`** and points both apps at that
copy. After that the desktop app does not need the external drive mounted. The
external drive only has to be mounted when re-running `./install_app.sh` to
refresh the copy. Re-run it after changing `index.html`, assets, traffic scripts
or the launcher so the desktop app gets the update. The bridge token is shared
between the repo and the runtime copy, so the Quest bookmark keeps working.
Logs and PID files live in `~/YorkvilleVR/.run/` (gitignored in the repo's own
`.run/` for direct `./launch.sh` runs), and `quest-link.txt` there always has
the current Quest URL.

Re-running `launch.sh` / the desktop app reuses a bridge only when it answers
with live vehicles. A bridge that is listening but stale or streaming zero cars
is restarted automatically, so the shortcut never silently reuses an empty
simulation. The bridge also restarts SUMO from the start of the route file when
its finite ~1 hour traffic schedule drains, so long sessions keep AI traffic.

Stop the background services with `./stop.sh` (it also stops the runtime copy)
or `~/YorkvilleVR/stop.sh`. Direct repo runs (`./launch.sh` / `./run_traffic.sh`)
still use the SUMO toolchain on `/Volumes/Untitled`, and the G29 needs its base
switch on **PS3**.

## What you can do

### Desktop

- **Orbit** — drag to rotate, right-drag to pan, scroll to zoom.
- **Overview** — three-quarter aerial view of the whole sample.
- **Top-down** — plan view for checking the road and building layout.
- **Street level** — stands on Tuma Road beside the house.
- **Drive** — gets into a car parked on Tuma Road, facing north.

An orange pin marks the house on Tuma Road.

### Driving controls

| Key | Action |
| --- | --- |
| `W` / `↑` | Accelerate |
| `S` / `↓` | Brake, then reverse at a standstill |
| `A` / `D` / `←` / `→` | Steer left / right |
| `E` | Interact with a delivery prompt |
| `F` | Get back in the car (on foot in delivery) |
| `Space` | Handbrake |
| `R` | Reset the car to the spawn point |
| `C` | Toggle chase / hood camera |
| `Esc` | Exit drive mode |

The car follows the terrain, pitches and rolls over hills, and collides with
buildings, water, and tree trunks. The chase camera pulls in automatically when a
building or tree would block the view.

A standard gamepad also works: left stick steers, right trigger accelerates, left
trigger brakes.

### Mock delivery mode

Press **Start delivery** in the right-hand panel, or open the viewer with
`?mode=delivery`. The panel on the left shows the order number, how many of
the three bags are loaded or at the door, the customer address, the current
objective, the distance to it, and a
north-up minimap; a cyan ribbon on the road marks the route and a beacon marks
the current target.

1. A fake iPad mounted in the middle of the dash shows a DoorDash-style
   **incoming order**: payout, pickup, drop-off address, distance, region,
   and a 60-second countdown. Tap the pop-out **ACCEPT** / **DECLINE**
   buttons under the screen with a controller ray + trigger (`A`/`B` in VR,
   `E`/`X`/panel buttons on desktop); declining brings a different house
   and payout. Nothing routes until you accept.
2. Drive slowly into the orange **PARK HERE** ring at **Tuma Street Kitchen** —
   you step out automatically, facing the counter.
3. Walk to the pickup counter (left stick in VR, `WASD` on desktop). All three
   numbered bags are part of the order, with floating numbers and handles
   below eye height. Squeeze either grip near a handle to grab it magnetically
   (desktop: `E`). Bags can be grabbed in any order.
4. Carry each bag to the car and release the grip near the three white
   back-seat rectangles — it snaps into the nearest free slot, any bag in any
   slot — the bag's bottom rectangle sits exactly on the car's rectangle
   and settles onto it, and loaded bags stay visible in the back seat
   (including behind you in VR). The panel counts `1/3`, `2/3`, `3/3` loaded. When the back seat is
   full, a one-second "Thank you — pickup complete" message shows and you are
   automatically put back in the driver's seat for driving mode. **Get in
   car** (panel button, `B` in VR, `F` on desktop) also always works manually,
   snapping a carried bag into a slot on the way in; **Exit car** is always
   clickable while driving a delivery.
5. Follow the route ribbon to the highlighted house. Each order picks a
   random real house footprint from across the map's named residential
   streets (recent houses are not repeated), outlined in the order colour,
   with its specific house number floating above it and on a porch plaque,
   and a front-door marker on the road-facing wall inferred from the
   footprint geometry. Pull up anywhere near the house and slow down —
   arrival is forgiving, no exact ring to hit — and you step out into
   walking mode automatically. The tablet comes with you, floating at your
   side: press **VERIFY** on it, then tap the big eye-level house number
   (calm guide pillar over it) with a controller ray + trigger — pointing
   roughly at it counts, magnetic-cone style (`E`/`A` when close, panel
   choices as a fallback). Signs turn to face you yaw-only, owl-head style,
   with no tilt or wobble, and highlight animations pulse gently. The bags stay
   locked until the number matches the app.
6. Walk to the back seat, grab the bags one at a time in any order, and
   release each near one of the three white square rectangles on the front
   porch — it seats itself bottom-aligned inside the square, same magnetic
   snap as the back seat, any bag in any square (release the grip, or
   press `E`). The panel counts `1/3`, `2/3`, `3/3` at the door; when all
   three are placed, "Thank you — order complete" shows with the payout
   added to your shift earnings on the phone, the highlight turns green, and
   **New order** brings the next offer.

On foot on desktop, `W`/`S` (or `↑`/`↓`) walk, `A`/`D` strafe, `←`/`→` turn,
and dragging the pointer looks around. In VR while on foot, the left stick
walks/strafes, the right stick turns, either grip squeezes to grab/release a
bag handle, `A` interacts with the delivery prompt, and `B` gets back in the
car. Hold `X` / `Y` on foot to raise/lower your head height slowly like an
adjustable chair (saved between sessions; in the car they keep their driving
functions). Press the **left joystick straight in** (thumbstick click) in VR to pop up a menu mirroring every
web button — Drive, Start/End delivery, Overview, Top-down, Street level,
Reset car, pin toggle, Exit drive, Exit/Get in car, Accept/Decline, Verify
house number, New order — point a controller ray at a button and pull the
trigger to tap it; pressing it again (or Close) clears it away. A small
"press LEFT joystick for menu" hint is always visible in VR, and a big
**START DELIVERY** button sits on the dash in-headset so a shift can begin
without touching web mode first. The three porch rectangles are visible
from the moment you drive up to the house. A small delivery HUD is
attached to the headset rig in VR.

### Meta Quest / WebXR

With a headset connected over HTTPS or `localhost`, an **Enter VR (Quest)** button
appears in the top-right button panel. Entering VR starts drive mode automatically
and swaps the external car for a cockpit view with a hood, dashboard, steering
wheel, and a live speed display on the dash.

| Quest control | Action |
| --- | --- |
| Squeeze both grips on the wheel rim and turn | Steer hands-on-wheel |
| Right trigger | Accelerate |
| Left trigger | Brake / reverse |
| Left or right thumbstick ← / → | Steer (fallback when no hand is on the wheel) |
| Right thumbstick ↑ / ↓ | Accelerate / brake (fallback when triggers are not used) |
| `Y` (left controller) | Re-seat around your head and clear the seat trim |
| `B` (right controller) | Reset the car to the spawn point; on foot in delivery, get back in the car |
| `A` (right controller) | Interact when a delivery prompt is showing; otherwise switch between the G29 wheel and the Quest controllers |
| Hold `X` + left stick | Slide the seat sideways / fore-aft to line the virtual wheel up with the real G29 |
| Hold `X` + right stick ↑ / ↓ | Raise / lower the seat |
| Left stick (on foot in delivery) | Walk / strafe |
| Right stick ← / → (on foot in delivery) | Turn |

The thumbstick fallback means the car is still drivable while seated or if the
wheel is hard to reach. The cockpit is built inside the viewer, so there is no
second page to load. On a Quest, open the GitHub Pages URL in the Meta Quest
Browser. VR requires a secure context (`https://` or `localhost`); plain `http://`
on a LAN address will show a desktop-only warning instead of the VR button.

### Logitech G29 steering wheel

`traffic/wheel_client.py` reads a G29 plugged into the Mac (base switch on
**PS3**) and streams steering, throttle, brake and buttons to the bridge at
60 Hz. The viewer uses it in place of the keyboard, gamepad and Quest
controllers whenever wheel data arrives. Nothing changes when the wheel is
unplugged, switched off, or silent for 600 ms: the old controls take over
automatically.

- **Toggle:** `A` on the right Quest controller inside VR, or `G` on the
  desktop, switches back and forth between the G29 and the normal controls.
  Pressing `A` again returns to the wheel.
- **Virtual wheel:** while the G29 is driving, the cockpit wheel turns by exactly
  the physical wheel's angle over its **900° lock-to-lock** range, so straight
  ahead is straight up and full lock matches your hands. The Quest hands-on-wheel
  mode keeps its smaller 270° lock, so controller arms stay comfortable.
- **Seat trim:** hold `X` on the left controller plus the left stick to slide the
  seat sideways/fore-aft and the right stick up/down until the virtual wheel sits
  where the real G29 is. `Y` clears the trim. The offset is saved in
  `localStorage` and only applies while the G29 is driving.
- **Dash badge:** the cockpit speed display shows `G29 WHEEL`,
  `CONTROLLERS` or `KEYBOARD` so you always know which input is driving.
- **Test / calibrate:** `traffic/wheel_test.py` opens a guided full-screen
  window that asks you to hold full left, full right, accelerator, brake, and
  clutch, then writes rest and extreme values to `/tmp/g29_test.json`.
- **No force feedback** yet; the wheel is input-only.

Requires a venv with `pygame`, `websockets` and SUMO's `traci` on
`PYTHONPATH` (`.venv-traffic`, gitignored).

> **Live SUMO traffic + G29 on a headset (GitHub Pages HTTPS):** GitHub Pages
> only serves static HTTPS files; it cannot connect to the Mac's localhost. The
> page therefore opens an outbound `wss://` WebSocket to the stable **Tailscale
> Funnel** hostname `wss://evans-macbook-pro.tail9029bd.ts.net`, which Tailscale
> proxies to `ws://127.0.0.1:8765` on the Mac. SUMO traffic and G29 wheel frames
> both flow through that one socket. This is why `./launch.sh` / the Desktop app
> starts the Funnel as well as the bridge and wheel reader.
>
> The Pages build has the stable funnel host and token built in as defaults, so
> the plain bookmark below now works directly on the Quest — no query string or
> one-time setup link is needed:
>
> ```text
> https://evannelson64-cell.github.io/familiar-vr-road-immersion/
> ```
>
> Open it, press **Enter VR**, and drive. Start **Yorkville Drive** on the Mac
> first; the HUD reads `SUMO traffic: 13 vehicles · G29 wheel` once connected.
> Old bookmarks carrying a dead Cloudflare quick-tunnel hostname are cleaned up
> and switched to the stable funnel automatically. The page also still accepts
> an explicit `?bridge=wss://other-host&token=…` override, saves it once and
> strips both parameters from the address bar so future bookmarks stay clean.
>
> A Cloudflare quick tunnel remains an alternative, but its hostname changes
> whenever `cloudflared` restarts:
>
> ```bash
> cloudflared tunnel --url http://127.0.0.1:8765 --no-autoupdate --protocol http2
> ```
>
> The query parameter accepts `wss://`, `https://`, or a bare hostname, so any
> other TLS reverse proxy in front of the bridge works too. The Quest does not
> need Tailscale installed.

## What was built

| File | What it is |
| --- | --- |
| `yorkville_sample.glb` | The model: 31 MB, glTF 2.0 binary |
| `yorkville_sample.json` | Sidecar: origin, road names, 7,865 tree positions |
| `index.html` | Custom three.js viewer: orbit presets, driving, WebXR cockpit |
| `assets/car/electric-car-clean.glb` | Detailed CC0 electric hatchback used in drive/VR mode (16,970 tris) |
| `assets/car/modern-car-interior-charcoal.glb` | Detailed CC0 cabin with steering wheel and dash (VR only) |
| `assets/car/preview.html` | Stand-alone model viewer for checking the car and cabin assets |
| `assets/traffic/*.glb` | Five CC0 AI traffic vehicles: saloon, hatchback, SUV, pickup and van (~28k–31k tris each) |
| `assets/traffic/preview.html` | Alignment preview: every nose touches SUMO's front-bumper line at z = 0 |
| `assets/traffic/LICENSE-models.txt` | CC0 licence, pinned source URLs and AI-origin disclosure for the traffic models |
| `preview-final.png` | Overview screenshot |
| `preview-top.png`, `preview-street.png` | Other desktop presets |
| `preview-drive.png` | Desktop chase-camera driving |
| `xr-drive.png` | Emulated Quest 2 cockpit while driving |
| `.nojekyll` | Tells GitHub Pages to serve the files as-is |
| `build.sh` | Rebuilds the model from source data |
| `serve.sh` | Starts the local preview server |

The current model contains **542 buildings**, **365 roads**, **7,865 trees**, and
**397,131 triangles** across 12 meshes.

The viewer also paints lane markings at load time from the active map sidecar's
OSM road data (class, lanes, width and oneway), draped on the baked road mesh so
they follow the hills:

- two-way public roads get double solid yellow centre lines,
- multi-lane one-way roads get dashed white lane dividers,
- wider through roads (tertiary and above) also get white edge lines,
- service lanes, camp roads and parking aisles stay unmarked,
- signalized junctions get white stop bars and ladder crosswalks.

Junctions are reconstructed from the road geometry itself. The six busiest
junctions (ranked by road hierarchy, then distance to the address) get
three-lens traffic-signal props on mast arms. The lenses cycle red/yellow/green
on a fixed 18.4 s phase; they are props for now and do not control traffic yet.

### Detailed car and cabin

Drive mode and the VR cockpit use two free **CC0** models from
[Grab3D](https://grab3d.com/), so no attribution is required (the licences are
still kept beside the files):

- **Exterior** — `electric-car.glb`, a light-blue electric hatchback
  (17,770 tris). The copy actually loaded is `electric-car-clean.glb`: the
  source ships with a crude pale placeholder cabin (floating seat and headliner
  slabs visible through the glass), and `clean_car.py` removes those 36
  components / 800 tris. Every body panel, lamp, wheel and window is untouched.
  The model is rotated to face the sim's forward axis, scaled to ≈4.3 m long and
  its tyres dropped onto the road. Its four wheels are reparented into steer and
  spin pivots so they turn and roll with the physics.
- **Interior** — `modern-car-interior-light.glb` (20,470 tris, 1K textures) is
  recoloured lavender→charcoal into `modern-car-interior-charcoal.glb` by
  `recolor_interior.py`. The cabin is VR-only and replaces the procedural
  dashboard; its steering wheel tracks the G29 angle and a red 12 o'clock marker
  keeps the angle readable. The live speed display sits on a small panel low on
  the centre stack, in front of the centre air vents, instead of across the
  windscreen or the model's centre touchscreen. The procedural fallback cockpit
  puts the same display on top of the centre dash below the windscreen line.

Both loads are best-effort: if either file is missing, the original procedural
car and cockpit stay in place so the simulator is always drivable.
`assets/car/preview.html` shows both models side by side for inspection.

### Medium-poly trees

The map GLB's baked low-poly `trees` mesh is hidden at load and replaced at
runtime by two procedural, vertex-coloured tree geometries built in
`index.html`:

- **Broadleaf** (~422 triangles): a tapered trunk with three limbs and four
  faceted leaf clusters in varied greens (about 70% of trees).
- **Conifer** (~228 triangles): a trunk and five stacked cone tiers (about 30%).

Two `InstancedMesh` pools render the nearest 720 trees within 420 m, reusing the
sidecar's 7,865 real canopy positions and heights. The pools refresh as the
camera, car or walking player moves, use one `MeshLambertMaterial` per variant
(two draw calls total), and exclude the area around the restaurant kiosk and
parking pad. Tree trunks still collide with the car through the existing
`TreeField`.

### AI traffic vehicles

The five AI traffic models come from the CC0 **“Car Park and Road Vehicle Fleet”**
pack by [3DAssets.dev](https://3dassets.dev/packs/car-park-and-road-vehicle-fleet)
(licence and pinned asset IDs are in `assets/traffic/LICENSE-models.txt`):

| File | Body style | Length | Triangles |
| --- | --- | --- | --- |
| `saloon.glb` | Four-door saloon | 4.82 m | 30,280 |
| `hatchback.glb` | Five-door hatchback | 4.34 m | 30,524 |
| `suv.glb` | Mid-size SUV | 4.78 m | 30,620 |
| `pickup.glb` | Double-cab pickup | 5.39 m | 30,380 |
| `van.glb` | Car-derived van | 4.39 m | 27,960 |

How they are aligned and kept VR-friendly:

- **Nose direction** — the source models point nose +Z; the viewer rotates each
  by 180° so the nose points along the viewer/world forward axis (−Z), matching
  SUMO's heading conversion (`yaw = −angle`).
- **Road placement** — each model is centred on its own bounding footprint and
  dropped so its tyres rest at ground `y = 0`. Its own measured half-length then
  shifts the mesh behind SUMO's front-bumper pose, so nose, tail and lane position
  agree with the simulated vehicle. Pitch follows the sampled terrain under the
  front and rear axles. (TraCI `getPosition` was verified against the lane
  centreline to be the front-bumper centre.)
- **Wheels and lights** — the four named wheel pivots spin at `speed / radius`;
  headlamps and tail lamps get a small emissive glow so they read at dusk.
- **Draw calls and transparency** — the non-wheel meshes are merged by material
  once per body style (≈16 draw calls per car instead of ~24+), and the source
  transmission glass is replaced with a cheap alpha-blended standard material.
  This removes three.js's extra full-scene transmission pass, which otherwise
  doubles the whole frame's draw calls and triangles.
- **Detail budget** — the viewer renders the nearest 20 SUMO vehicles in full
  detail; SUMO still simulates every vehicle in the bridge's 500 m radius and the
  HUD counts them all. If a model fails to load, the old box placeholder remains.
- **Model swapping** — `TRAFFIC_MODELS` and `TRAFFIC_PAINTS` at the top of the
  traffic section in `index.html` control the random body/paint selection
  (saloon 28%, hatchback 20%, SUV 28%, pickup 14%, van 10%).
- **Traffic pace** — on startup the bridge scales the routes' `car` vehicle type
  max speed and speed factor by 2.4× (`--traffic-speed-scale 2.4`, wired into
  `launch.sh`). Only route-defined AI types are changed; SUMO defaults and the
  player's `ego` type stay untouched.
- **Steering response** — `CAR.steerGain = 1.5` multiplies the physics yaw
  response only; the visual steering wheel and front-wheel angle keep their
  original mapping.

Run `assets/traffic/preview.html` through the local server
(`./serve.sh`, then `http://localhost:8000/assets/traffic/preview.html`) to see
all five aligned against the red SUMO front-bumper line.

## Rebuilding

```bash
./build.sh
```

Build command that produced this snapshot:

```bash
.venv/bin/ilu build \
  --bbox 41.63990,-88.43051,41.65427,-88.41128 \
  --style plain --real --max-trees 12000 \
  --json yorkville_sample.json \
  -o yorkville_sample.glb
```

`--bbox` is **south,west,north,east**. The box is 1600 m × 1600 m (4× the area
of the original 800 m sample), centred on the neighborhood.

The script creates `.venv` if needed, installs `ilu==0.1.1`, downloads the same
OSM/terrain/land-cover/canopy data, and rewrites `yorkville_sample.glb` and
`.json`. Downloads are cached in `~/.cache/ilu`.

To expand the drivable area, widen `--bbox` in `build.sh` (same centre, larger
south-west/north-east corners), rebuild the GLB + sidecar, then re-run
`/Volumes/Untitled/sumo_work/net/build_net.sh` and `make_local_routes.py` so the
SUMO network and demand cover the same bounding box. Keep
`--offset.disable-normalization true` in `netconvert` so the SUMO and viewer
coordinates stay registered. The GLB and traffic schedules are independent
artifacts, so the map can grow without changing viewer code.

## Hosting on GitHub Pages

The repository is public, so GitHub Pages is available on the free plan. The site
is served from the `main` branch at the repository root:

<https://evannelson64-cell.github.io/familiar-vr-road-immersion/>

`.nojekyll` is committed so the 31 MB GLB is served without Jekyll processing.

To enable or redeploy Pages from the command line:

```bash
gh api -X POST repos/evannelson64-cell/familiar-vr-road-immersion/pages \
  -f 'source[branch]=main' -f 'source[path]=/'
```

Equivalently, open **Settings → Pages** in the repository, choose **Deploy from a
branch**, select `main` and `/ (root)`, and save.

For a quick local check on the headset, `HOST=0.0.0.0 ./serve.sh` works on the
same Wi-Fi, but WebXR will be unavailable because the page is not HTTPS. Use the
Pages URL on the headset for VR.

## Build notes

The original one-line address build failed because Ìlú's positional `place`
argument expects an **exact OSM place name**, not a street address; Overpass
rejected the query after six tries:

```
ilu: every Overpass server was busy or unreachable after 6 tries (...).
```

The coordinates for the neighborhood were geocoded separately and passed through
`--bbox` instead.

## How it compares to reality

The layout is recognizable from satellite imagery:

- the dense curved-street subdivision and pond to the north-west,
- the large open field in the middle,
- Tuma Road running north–south through the centre,
- scattered houses in the woods east of Tuma Road,
- the Fox River along the south and north-east edges.

Building footprints and roads come straight from OpenStreetMap, so their placement
is as good as OSM's data. The baked model's placeholder trees are conifer-shaped,
so the viewer hides them at runtime and draws two medium-poly variations instead
(broadleaf ~70%, conifer ~30%), which reads closer to Illinois' mostly deciduous
tree cover.

## About the baked look

Ìlú's `--real` bake is **per-vertex sun + sky shading**, plus a soft contact shadow
at the foot of each building. It does **not** cast ray-traced sun shadows, so there
are no long tree/building shadows on the ground. The result is clean and readable,
with shaded roof planes and a softly graded terrain, but flatter than the
"baked sunlight and soft shadow" description suggests. It looks like a tidy
architectural massing model, not a cardboard box.

If you want real cast shadows later, rebuild with `--no-bake` and use a viewer with
a shadow-casting directional light (the GLB then uses lit materials instead of
`KHR_materials_unlit`).

## Repo notes

Each working milestone is an annotated git tag, so it can always be restored:

```bash
git tag -n                 # list checkpoints
git reset --hard v0.4.0    # return the working tree to that checkpoint
```

`v0.4.0` adds the detailed car and cabin; `v0.3.1` adds lane markings and the
exact G29 wheel angle; `v0.3.0` is the G29-in-VR build without markings;
`v0.2.0` is the first driving/VR build.

The known-good shortcut/VR baseline is also pinned as release **`v0.5.2`** and
branch **`stable-working`** (commit `9d7ee52`). Restore it at any time with:

```bash
git checkout stable-working   # inspect/run the frozen baseline
git reset --hard v0.5.2       # or reset the current branch to it
```

`stable-working` is not a separate copy of the launcher: `./install_app.sh`
rebuilds `~/Desktop/Yorkville Drive.app` and `~/YorkvilleVR` from whatever
checkout is current, so check out the branch first and re-run that script if you
need to roll the desktop shortcut back too.

The public build omits the exact street address and the Esri satellite comparison
image. The model still contains the same neighborhood geometry; keep the credits
below with it if you redistribute or rebuild the scene.

## SUMO AI traffic (rules-of-the-road)

The viewer can render **live AI traffic simulated by SUMO**. Cars obey lanes,
junction right-of-way and car-following because the positions come from the
simulation, not from scripted motion.

```
Yorkville polylines ──► SUMO plain XML ──► netconvert ──► sumo
                                                           │ TraCI
                                                    bridge (Python)
                                                           │ WebSocket
                                             index.html (three.js / WebXR)
```

The whole SUMO toolchain lives outside this repo on the external drive
(`/Volumes/Untitled/sumo_work`, see its `README.md` for build details).

1. Build the network (Tier A) and demand:

   ```bash
   cd /Volumes/Untitled/sumo_work/net
   ./build_net.sh              # out/yorkville.net.xml
   python3 make_local_routes.py # out/routes.rou.xml (traffic near the spawn)
   ```

   `make_local_routes.py` keeps trips within ~700 m of the Tuma Road spawn
   (period 5 s ≈ 18-20 concurrent cars). `make_routes.sh` is the whole-map
   variant. `--offset.disable-normalization` in `build_net.sh` is essential:
   without it `netconvert` shifts the coordinates and SUMO no longer lines up
   with the GLB.

2. Start the bridge (SUMO runs headless + streams over WebSocket):

   ```bash
   cd /Volumes/Untitled/sumo_work
   ./bridgevenv/bin/python bridge/sumo_bridge.py --port 8765 --warmup 180
   ```

   `--warmup 180` fast-forwards 3 simulated minutes so traffic is already
   flowing when the page connects.

   Or test the browser layer with fake cars, no SUMO:

   ```bash
   ./bridgevenv/bin/python bridge/sumo_bridge.py --mock 12 --port 8765
   ```

3. `./serve.sh` and open <http://localhost:8000/>. The HUD shows
   `SUMO traffic: N vehicles` when the bridge is connected, or
   `offline (run the bridge to enable)` otherwise.

WebSockets cannot connect from an `https://` page (such as GitHub Pages) to a
plain `ws://localhost` server, so live traffic requires the local server.

## Credits

- Map data © OpenStreetMap contributors, ODbL.
- Elevation: Copernicus DEM GLO-30, © DLR e.V. 2010–2014 and © Airbus DS 2014–2018.
- Land cover: ESA WorldCover 2021 (CC BY 4.0), contains modified Copernicus Sentinel data.
- Tree heights: Meta Data for Good, Global Canopy Height Map v2 (DINOv3), CC BY 4.0.
- Car and cabin models: [Grab3D](https://grab3d.com/), CC0 1.0 (see
  `assets/car/LICENSE-car.txt` and `LICENSE-interior.txt`). The imported models
  were geometry-scaled/rotated and, for the cabin, texture-recoloured; the
  exterior's placeholder interior was removed.
- Road texture: [Poly Haven "Asphalt 02"](https://polyhaven.com/a/asphalt_02)
  by Rob Tuytel, CC0 (resized to 512×512 and embedded in `index.html`).
- Grass texture: [ambientCG "Grass004"](https://ambientcg.com/view?id=Grass004),
  CC0 (resized to 512×512 and embedded in `index.html`).
- Grocery-bag kraft paper: [ambientCG "Cardboard002"](https://ambientcg.com/view?id=Cardboard002),
  CC0 (resized to 512×512, colour-balanced, embedded in `index.html`; the
  printed "Tuma Joe's Market" design is drawn over it in canvas).
- Grocery photos: [ambientCG "3D Bread 011"](https://ambientcg.com/view?id=3DBread011)
  crust, ["3D Lemon 001"](https://ambientcg.com/view?id=3DLemon001) peel
  (hue-shifted to orange), and ["Leaf001"](https://ambientcg.com/view?id=Leaf001)
  with its opacity mask, all CC0 (cropped/resized and embedded in
  `index.html`; milk-carton and cereal-box printing is drawn in canvas).

## Live traffic with a token (Tailscale Funnel)

`traffic/sumo_bridge.py` is the bridge from `sumo_work/bridge`, now in the repo with
three additions: `--token` (clients must send `{"hello": TOKEN}` first), a player
**ego vehicle** (the viewer sends its pose at 10 Hz so AI cars brake for you), and
per-player filtering (only cars within 500 m are streamed). `./launch.sh` is the
easiest way to start it: it brings up the Funnel, the bridge, the G29 wheel
reader and the local viewer. The GitHub Pages build already defaults to the
stable funnel host and token, so the plain Pages bookmark works on the Quest;
`.run/quest-link.txt` still contains an explicit `?bridge=wss://<host>&token=…`
link for convenience. (`./run_traffic.sh` is the older console-only alternative.)
The page stores query overrides in `localStorage`, removes them from the address
bar, ignores stale Cloudflare quick-tunnel URLs saved on the headset, and
automatically falls back to the stable funnel if it sees an expired one. Needs a
Python venv with `websockets` and `traci` on `PYTHONPATH`
(`.venv-traffic`, gitignored) and the external drive mounted for direct repo
runs (the Desktop app uses its self-contained copy in `~/YorkvilleVR`). The
Quest does not need Tailscale installed.


Walking is brisk (about 5 m/s in VR). The parked car always sits level —
terrain tilt eases flat when stopped/on foot. At the house an **ADDRESS
OK** context window pops up in VR showing the order address and house
number; bags cannot be set down until you tap OK (or tap/point at the
number itself), then you're good to drop the bags on the porch rectangles.


Grabbed bags swing like a pendulum (damped-spring sim driven by hand
movement) and settle. Address verification is a deliberate mini-puzzle:
a panel shows the order address and three house numbers (one match, two
distractors) — tap the matching number to unlock the bags. Pointing at
the house alone never verifies, so it cannot happen by accident.


Only the delivery house gets a nicer low-poly model (CC0 casa_sobrado (two-storey) from
kayquer's Low Poly City Kit, loaded from CDN, scaled/oriented onto the
real footprint; all other geometry untouched, map house remains if the
CDN is unreachable). Grabbed bags use real pendulum physics: a verlet
point mass on a 0.42 m string pinned at the grip, driven by gravity and
hand acceleration — a weight dangling from your fingers, no sine waves.


The hero house wears warm glowing windows, a porch lamp, path and bushes.
Porch drop-off rectangles sit proud of the highest terrain corner, render
through geometry, and have glowing corner posts, so they are always
visible above ground.


Bag pendulum includes quadratic wind resistance, so fast swings bleed
energy like a real bag catching air. Porch landing pads sit clear of the
house/bushes toward the street and magnetically snap bags from up to
about 6 m — geometry never blocks the snap.


Hero house is now the CC0 Modern Two-Story House (18.5k tris, textured,
Mint CDN) with its verified front-door/garage face (+Z) yawed toward the
road/driveway, plus porch lamp, path, driveway and bushes. Stacked on
the wind-resistance + magnetic-pads changes.


Porch pads float about 1.5 ft above ground. The address sign is a small
plaque on the house (no giant floating sign/pillar); verification puzzle
unchanged. The floating right-side instruction HUD is removed — the dash
tablet is the only delivery UI in VR.


Completing a delivery fires a double confetti cannon at the porch, banks
the payout into a persistent 🏦 BANK total (localStorage, counts up on
the tablet), and shows an exaggerated money celebration message.


Order-completion detection is hardened: releasing a verified bag near any
free pad (5.5 m) or the porch (8 m) always snaps it onto a pad, and a
per-frame safety net finishes the order (confetti + bank) whenever all
three bags are counted on the porch.


Celebration is now 5x confetti (1,200 pieces per volley, shared
geometry/materials) plus 320 green $100 bills fluttering down, a big
joke banner over the porch, and 28 rotating canned money jokes.


Confetti now spreads over a ~12 m area (bills over 14 m) instead of one
dense point. The joke banner shows a big green +$ payout and bank total,
and 90 gold coins burst around the porch then vacuum into a floating
piggy bank.


The tinted windshield glass is removed from the cabin, the sky and
lighting are brighter, and all three drop-off pads share one perfectly
level height.


Graphics "fun light" pass: Day / Golden hour / Dusk presets (web button and
VR menu, remembered between sessions) with a gradient sky dome, sun glow,
horizon fog, ACES tone mapping and a per-preset tint on the unlit world.
Asphalt and grass now use real CC0 photo textures (Poly Haven Asphalt 02,
ambientCG Grass004; see Credits) embedded in the page and mapped by ground
position — roads at a 7.5 m repeat, lawns (land plus the base terrain, which
is most of the visible grass) at 3.5 m, grass photo saturation/contrast
boosted so it does not read flat olive — plus instanced low-poly grass tufts
that sway in the wind and only grow on lawn (never through roads, sidewalks
or houses).

Car extras: engine sound from real CC0 interior recordings of one ordinary
car (Honda CR-V, AndrewAlexander via Freesound: car_idle_loop 369053,
car_atspeed_loop 369045, car_accelerate 369048, car_ignition 369056;
6 s idle/cruise loops, loop-crossfaded, level-matched, low-passed for a
muffled driver-seat perspective, embedded in the page) crossfaded by RPM
through a calm 5-gear automatic model with gentle pitch tracking, real
recorded ignition, subtle intake/wind noise, and a master compressor
(mute in web panel + VR menu, remembered); max throttle 1.5x
(accel 13.5 m/s^2, top speed 30 m/s); opening driver door (V key, web/VR
menu button, left-hand squeeze near the handle in VR, auto open/close on
exit/enter car, latch + thunk sound); turn signals (Q/E, VR
right-stick-click cycle, VR menu, exterior + dash blinkers, click sound,
auto-cancel after a turn) with a guided Turn Signal Wizard (web panel +
VR menu: press button for left, press for right, then a final
save-configuration dialogue with big checkmark/X — checkmark saves to
localStorage for every session, X/Esc discards and keeps the previous
setup) plus individual press-to-bind G29/gamepad calibration in the web
panel's "Turn signals · G29" section AND in the VR menu (defaults pad
buttons 4/5). G29 buttons already arrive via
the existing bridge: `traffic/wheel_client.py` sends a button bitmask,
`traffic/sumo_bridge.py` relays it, and the page reads `wheelIn.btn` — no
bridge change needed, just `launch.sh` running on the Mac (wheel in PS3
mode); the panel shows live G29 connection status. The always-on
navigation dash screen (and the cabin model's dash-screen glow) is
removed; the TumaDash tablet stays.
