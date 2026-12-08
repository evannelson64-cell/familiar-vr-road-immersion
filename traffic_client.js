// Live traffic client: receives vehicle states from traffic/bridge.py over WSS,
// draws them as instanced cars, and sends the player's pose back so SUMO
// traffic reacts to the player.
//
// Config (first match wins): ?bridge=wss://host  &token=XYZ  (saved to localStorage,
// then removed from the address bar), else localStorage, else DEFAULT_BRIDGE.
// ?bridge=off disables traffic.
const DEFAULT_BRIDGE = '';   // e.g. 'wss://evans-macbook-pro.tailXXXX.ts.net'
const MAX_CARS = 128;
const COLORS = [0xb8bcc2, 0x2f6f9e, 0x9e2f2f, 0x2f2f33, 0xe8e8e8, 0x4f7f55, 0xc9a227, 0x6b4f9e];

export function initTraffic({ THREE, scene, state, car, hud }) {
  const qs = new URLSearchParams(location.search);
  if (qs.has('bridge')) localStorage.setItem('trafficBridge', qs.get('bridge'));
  if (qs.has('token')) localStorage.setItem('trafficToken', qs.get('token'));
  if (qs.has('bridge') || qs.has('token')) {
    qs.delete('bridge'); qs.delete('token');
    history.replaceState(null, '', location.pathname + (qs.toString() ? `?${qs}` : ''));
  }
  const url = localStorage.getItem('trafficBridge') || DEFAULT_BRIDGE;
  const token = localStorage.getItem('trafficToken') || '';
  const api = { cars: new Map(), connected: false, update() {}, collide() {} };
  if (!url || url === 'off') return api;

  const bodyGeo = new THREE.BoxGeometry(1, 0.6, 1);   // scaled per car (width, length)
  const cabGeo = new THREE.BoxGeometry(0.82, 0.5, 0.5);
  const body = new THREE.InstancedMesh(bodyGeo, new THREE.MeshStandardMaterial({ roughness: 0.55, metalness: 0.15 }), MAX_CARS);
  const cab = new THREE.InstancedMesh(cabGeo, new THREE.MeshStandardMaterial({ color: 0x162733, roughness: 0.25 }), MAX_CARS);
  for (const m of [body, cab]) { m.frustumCulled = false; m.count = 0; scene.add(m); }

  const cars = api.cars;     // id -> {x,z,yaw, tx,tz,tyaw, t0, dur, type, len, speed}
  let ws = null; let retry = 1000; let lastSend = 0; let lastMsg = 0;
  const m4 = new THREE.Matrix4(); const q = new THREE.Quaternion(); const s = new THREE.Vector3();
  const p = new THREE.Vector3(); const up = new THREE.Vector3(0, 1, 0); const col = new THREE.Color();
  const wrap = (a) => { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; };
  const colorFor = (id) => { let h = 0; for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) | 0; return COLORS[Math.abs(h) % COLORS.length]; };

  function connect() {
    ws = new WebSocket(url);
    ws.onopen = () => { ws.send(JSON.stringify({ hello: token })); retry = 1000; api.connected = true; hud?.('Traffic: connected'); };
    ws.onmessage = (ev) => {
      let msg; try { msg = JSON.parse(ev.data); } catch { return; }
      const now = performance.now(); const dur = lastMsg ? Math.min(now - lastMsg, 400) : 100; lastMsg = now;
      const seen = new Set();
      for (const [id, x, y, ang, speed, type, len] of msg.v) {
        seen.add(id);
        // SUMO (x east, y north, clockwise-from-north degrees) -> viewer (x, z=-y, yaw=-angle)
        const tx = x - state.offset.x; const tz = -y - state.offset.z; const tyaw = -ang * Math.PI / 180;
        let c = cars.get(id);
        if (!c) { c = { x: tx, z: tz, yaw: tyaw, color: colorFor(id) }; cars.set(id, c); }
        c.sx = c.x; c.sz = c.z; c.syaw = c.yaw; c.tx = tx; c.tz = tz; c.tyaw = tyaw;
        c.t0 = now; c.dur = dur; c.type = type; c.len = len; c.speed = speed;
      }
      for (const id of cars.keys()) if (!seen.has(id)) cars.delete(id);
    };
    ws.onclose = () => {
      api.connected = false; cars.clear(); body.count = cab.count = 0;
      hud?.('Traffic: reconnecting…');
      setTimeout(connect, retry); retry = Math.min(retry * 1.7, 10000);
    };
    ws.onerror = () => ws.close();
  }
  connect();

  api.update = () => {
    const now = performance.now();
    let i = 0;
    for (const [id, c] of cars) {
      if (i >= MAX_CARS) break;
      const f = Math.min(1, (now - c.t0) / c.dur);
      c.x = c.sx + (c.tx - c.sx) * f; c.z = c.sz + (c.tz - c.sz) * f;
      c.yaw = c.syaw + wrap(c.tyaw - c.syaw) * f;
      const y = state.height ? state.height.at(c.x, c.z) : 0;
      const len = c.len || 4.5; const wid = len > 5 ? 2.0 : 1.85;
      q.setFromAxisAngle(up, c.yaw);
      p.set(c.x, y + 0.55, c.z); s.set(wid, 1, len);
      m4.compose(p, q, s); body.setMatrixAt(i, m4); body.setColorAt(i, col.setHex(c.color));
      p.set(c.x, y + 1.1, c.z).addScaledVector(new THREE.Vector3(-Math.sin(c.yaw), 0, -Math.cos(c.yaw)), -len * 0.05);
      s.set(wid, 1, len * 0.45);
      m4.compose(p, q, s); cab.setMatrixAt(i, m4);
      i++;
    }
    body.count = cab.count = i;
    body.instanceMatrix.needsUpdate = cab.instanceMatrix.needsUpdate = true;
    if (body.instanceColor) body.instanceColor.needsUpdate = true;
    // send player pose (viewer coords + model offset = SUMO-aligned absolute coords)
    if (api.connected && ws.readyState === 1 && state.mode === 'drive' && now - lastSend > 100) {
      lastSend = now;
      ws.send(JSON.stringify({ p: [+(car.x + state.offset.x).toFixed(2), +(car.z + state.offset.z).toFixed(2), +car.yaw.toFixed(3), +car.speed.toFixed(2)] }));
    }
    if (api.connected) hud?.(`Traffic: ${cars.size} cars`);
  };

  /** Circle-vs-circle push-out between the player's car and AI cars. */
  api.collide = () => {
    for (const c of cars.values()) {
      const dx = car.x - c.x; const dz = car.z - c.z; const d = Math.hypot(dx, dz); const min = 2.4;
      if (d < min && d > 0.01) {
        car.x += (dx / d) * (min - d); car.z += (dz / d) * (min - d);
        const rel = Math.abs(car.speed - (c.speed || 0));
        car.speed *= 0.6; if (rel > 1) car.speed = Math.max(car.speed, 0);
      }
    }
  };
  return api;
}
