#!/usr/bin/env python3
"""Guided G29 test window: big on-screen instructions, live bars, auto-advances.

    .venv-traffic/bin/python traffic/wheel_test.py

Writes the result to /tmp/g29_test.json. Esc closes the window.
"""
import json, os, sys, time
os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
import pygame

pygame.init(); pygame.joystick.init()
if pygame.joystick.get_count() == 0:
    sys.exit("No wheel found: plug in the G29, base switch on PS3")
j = pygame.joystick.Joystick(0); j.init()
screen = pygame.display.set_mode((900, 560)); pygame.display.set_caption("G29 guided test")
big = pygame.font.SysFont("helvetica", 46, bold=True); mid = pygame.font.SysFont("helvetica", 26); small = pygame.font.SysFont("menlo", 18)
clock = pygame.time.Clock()

STEPS = [  # (title, axis, direction, threshold, key)
    ("Turn the wheel ALL THE WAY LEFT and hold", 0, -1, 0.85, "steer_left"),
    ("Turn the wheel ALL THE WAY RIGHT and hold", 0, +1, 0.85, "steer_right"),
    ("Press the ACCELERATOR all the way down and hold", 2, -1, 0.85, "accelerator"),
    ("Press the BRAKE all the way down and hold", 3, -1, 0.85, "brake"),
    ("Press the CLUTCH all the way down and hold", 1, -1, 0.85, "clutch"),
]
rest = None; results = {}; step = 0; held_since = None; done_at = None; ext = None; flash_until = 0

def draw_bar(label, v, y, lo=-1, hi=1):
    pygame.draw.rect(screen, (50, 55, 62), (260, y, 560, 26), border_radius=6)
    frac = (v - lo) / (hi - lo)
    pygame.draw.rect(screen, (74, 222, 128), (260, y, int(560 * max(0, min(1, frac))), 26), border_radius=6)
    pygame.draw.line(screen, (255, 255, 255), (260 + 280, y), (260 + 280, y + 26), 2)
    screen.blit(small.render(f"{label}", True, (200, 210, 220)), (40, y + 2))
    screen.blit(small.render(f"{v:+.2f}", True, (255, 255, 255)), (830, y + 2))

running = True
while running:
    for e in pygame.event.get():
        if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE): running = False
    v = [j.get_axis(i) for i in range(min(4, j.get_numaxes()))]
    if rest is None: rest = v[:]
    screen.fill((16, 20, 28))
    now = time.time()
    if step < len(STEPS):
        title, axis, d, thr, key = STEPS[step]
        screen.blit(mid.render(f"Step {step + 1} of {len(STEPS)}", True, (140, 160, 180)), (40, 30))
        screen.blit(big.render(title, True, (255, 255, 255)), (40, 70))
        val = v[axis]
        ext = val if ext is None else (min(ext, val) if d < 0 else max(ext, val))
        hit = (val * d) > thr if axis == 0 else val < -thr
        if hit:
            held_since = held_since or now
            screen.blit(mid.render("Got it, keep holding...", True, (74, 222, 128)), (40, 150))
            if now - held_since > 0.8:
                results[key] = round(ext, 3); step += 1; held_since = None; ext = None; flash_until = now + 1.2
        else:
            held_since = None
            screen.blit(mid.render("Waiting for you...", True, (250, 204, 21)), (40, 150))
    else:
        screen.blit(big.render("All done! You can close this.", True, (74, 222, 128)), (40, 70))
        done_at = done_at or now
        if "written" not in results:
            results["rest"] = [round(r, 3) for r in rest]; results["written"] = True
            json.dump(results, open("/tmp/g29_test.json", "w"), indent=1)
    if now < flash_until: pygame.draw.rect(screen, (74, 222, 128), (0, 0, 900, 10))
    for i, name in enumerate(["Steering (0)", "Clutch (1)", "Accelerator (2)", "Brake (3)"]):
        if i < len(v): draw_bar(name, v[i], 250 + i * 48)
    y = 450
    for k, val in results.items():
        if k not in ("written", "rest"):
            screen.blit(small.render(f"done: {k} = {val}", True, (140, 160, 180)), (40, y)); y += 22
    pygame.display.flip(); clock.tick(60)
pygame.quit()
