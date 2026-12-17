#!/usr/bin/env python3
"""Read a Logitech G29 on this Mac and feed it to the traffic bridge as driving input.

The bridge relays it to the viewer (Quest or desktop), which uses it instead of the
thumbsticks/keyboard while it is fresh.

Wheel must be in PS3 mode (switch on the base) so macOS sees a plain USB HID joystick.
Axis layout observed on this G29: 0 steering, 1 clutch, 2 accelerator, 3 brake.
Pedals rest at +1.0 and go toward -1.0 when pressed.

  traffic/wheel_client.py [--url ws://127.0.0.1:8765] [--debug]
"""
import argparse, asyncio, json, os, signal, sys, time
from pathlib import Path

os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")   # no window, still get input
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame
import websockets

ROOT = Path(__file__).resolve().parent.parent
STEER_AXIS, THROTTLE_AXIS, BRAKE_AXIS = 0, 2, 3
DEADZONE = 0.01
HZ = 60

def pedal(raw):
    """+1 (released) .. -1 (pressed)  ->  0 .. 1"""
    return max(0.0, min(1.0, (1.0 - raw) / 2.0))

def open_wheel():
    pygame.joystick.quit(); pygame.joystick.init()
    for i in range(pygame.joystick.get_count()):
        j = pygame.joystick.Joystick(i)
        if "g29" in j.get_name().lower() or "driving force" in j.get_name().lower() or "wheel" in j.get_name().lower():
            j.init(); return j
    return None

async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="ws://127.0.0.1:8765")
    tokfile = ROOT / ".traffic_token"
    default_token = os.environ.get("TRAFFIC_TOKEN") or (tokfile.read_text().strip() if tokfile.exists() else "")
    ap.add_argument("--token", default=default_token)
    ap.add_argument("--debug", action="store_true", help="print raw axes ~4x/s")
    a = ap.parse_args()
    # Only bring up what the reader needs. pygame.init() also starts the audio
    # mixer, which can SIGABRT in a detached/background session on macOS.
    pygame.display.init()
    pygame.joystick.init()
    # SDL installs signal handlers that can swallow SIGTERM; make stop scripts work.
    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
    wheel = None
    while True:
        try:
            async with websockets.connect(a.url) as ws:
                await ws.send(json.dumps({"hello": a.token}))
                await ws.send(json.dumps({"role": "wheel"}))
                print(f"[wheel] connected to {a.url}", flush=True)
                last_dbg = 0
                while True:
                    if wheel is None:
                        wheel = open_wheel()
                        if wheel is None:
                            print("[wheel] no G29 found - plug it in, base switch on PS3", flush=True)
                            await asyncio.sleep(2); continue
                        print(f"[wheel] reading {wheel.get_name()}", flush=True)
                    pygame.event.pump()
                    if pygame.joystick.get_count() == 0:
                        wheel = None; continue
                    steer = wheel.get_axis(STEER_AXIS)
                    if abs(steer) < DEADZONE: steer = 0.0
                    thr = pedal(wheel.get_axis(THROTTLE_AXIS)); brk = pedal(wheel.get_axis(BRAKE_AXIS))
                    btn = sum(1 << b for b in range(min(24, wheel.get_numbuttons())) if wheel.get_button(b))
                    await ws.send(json.dumps({"w": [round(steer, 4), round(thr, 3), round(brk, 3), btn]}, separators=(",", ":")))
                    if a.debug and time.time() - last_dbg > 0.25:
                        last_dbg = time.time()
                        print("raw", [round(wheel.get_axis(i), 3) for i in range(wheel.get_numaxes())],
                              f"-> steer {steer:+.3f} throttle {thr:.2f} brake {brk:.2f}", flush=True)
                    await asyncio.sleep(1 / HZ)
        except (OSError, websockets.ConnectionClosed) as e:
            print(f"[wheel] bridge unavailable ({e.__class__.__name__}); retrying", flush=True)
            await asyncio.sleep(2)

if __name__ == "__main__":
    try: asyncio.run(main())
    except KeyboardInterrupt: pass
