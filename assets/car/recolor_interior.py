#!/usr/bin/env python3
"""Derive a charcoal-cabin edition of the CC0 Grab3D modern car interior.

Only the two base-colour textures are touched: lavender body/trim pixels are
blended toward a dark slate, while the cognac leather, grey dash, mint ambient
light and screens keep their original colours. The GLB is rebuilt from its
existing buffer views so every accessor stays valid.
"""
import io
import json
import struct
import sys

import numpy as np
from PIL import Image

SRC = "modern-car-interior-light.glb"
DST = "modern-car-interior-charcoal.glb"
TARGETS = {
    "modern-car-interior_body_basecolor",
    "modern-car-interior_steering_wheel_basecolor",
}


def load_glb(path):
    data = open(path, "rb").read()
    magic, version, _ = struct.unpack("<III", data[:12])
    assert magic == 0x46546C67 and version == 2
    off = 12
    gltf = None
    binary = None
    while off < len(data):
        length, kind = struct.unpack("<II", data[off:off + 8])
        chunk = data[off + 8:off + 8 + length]
        if kind == 0x4E4F534A:
            gltf = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942:
            binary = chunk
        off += 8 + length
    return gltf, binary


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def hsv_planes(rgb):
    mx = rgb.max(axis=2)
    mn = rgb.min(axis=2)
    delta = mx - mn
    sat = np.where(mx > 0, delta / np.maximum(mx, 1e-6), 0.0)
    hue = np.zeros_like(mx)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mask = delta > 1e-6
    i = (mx == r) & mask
    hue[i] = ((g[i] - b[i]) / delta[i]) % 6
    i = (mx == g) & mask
    hue[i] = ((b[i] - r[i]) / delta[i]) + 2
    i = (mx == b) & mask
    hue[i] = ((r[i] - g[i]) / delta[i]) + 4
    return hue * 60.0, sat, mx


def recolor(blob):
    image = Image.open(io.BytesIO(blob)).convert("RGB")
    rgb = np.asarray(image).astype(np.float32) / 255.0
    hue, sat, val = hsv_planes(rgb)

    hue_w = np.clip(1.0 - np.abs(hue - 266.0) / 30.0, 0.0, 1.0)
    sat_w = smoothstep(0.06, 0.16, sat) * (1.0 - smoothstep(0.60, 0.76, sat))
    val_w = smoothstep(0.22, 0.34, val)
    weight = (hue_w * sat_w * val_w)[..., None]

    shade = (0.58 + val * 0.82)[..., None]
    slate = np.array([0.135, 0.155, 0.175], dtype=np.float32) * shade
    out = np.clip((rgb * (1.0 - weight) + slate * weight) * 255.0, 0, 255).astype(np.uint8)

    buf = io.BytesIO()
    Image.fromarray(out).save(buf, format="JPEG", quality=92, optimize=True)
    changed = int((weight[..., 0] > 0.35).sum())
    return buf.getvalue(), changed


def main():
    gltf, binary = load_glb(SRC)
    replaced = {}
    for index, image in enumerate(gltf["images"]):
        name = image.get("name", "")
        if name not in TARGETS:
            continue
        view = gltf["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        blob = binary[start:start + view["byteLength"]]
        new_blob, changed = recolor(blob)
        replaced[image["bufferView"]] = new_blob
        print(f"{name}: {len(blob)} -> {len(new_blob)} bytes, {changed} pixels")

    if not replaced:
        raise SystemExit("no target textures found")

    # Rebuild the binary chunk in bufferView order, keeping each view's bytes
    # and updating every byteOffset/byteLength. Accessor offsets are relative
    # to their view, so they stay correct.
    out = bytearray()
    for index, view in enumerate(gltf["bufferViews"]):
        start = view.get("byteOffset", 0)
        blob = replaced.get(index, binary[start:start + view["byteLength"]])
        while len(out) % 4:
            out.append(0)
        view["byteOffset"] = len(out)
        view["byteLength"] = len(blob)
        out.extend(blob)
    while len(out) % 4:
        out.append(0)
    gltf["buffers"][0]["byteLength"] = len(out)

    json_chunk = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_chunk += b" " * ((4 - len(json_chunk) % 4) % 4)
    bin_chunk = bytes(out) + b"\x00" * ((4 - len(out) % 4) % 4)
    total = 12 + 8 + len(json_chunk) + 8 + len(bin_chunk)
    with open(DST, "wb") as fh:
        fh.write(struct.pack("<III", 0x46546C67, 2, total))
        fh.write(struct.pack("<II", len(json_chunk), 0x4E4F534A))
        fh.write(json_chunk)
        fh.write(struct.pack("<II", len(bin_chunk), 0x004E4942))
        fh.write(bin_chunk)
    print(f"wrote {DST}: {total} bytes")


if __name__ == "__main__":
    main()
