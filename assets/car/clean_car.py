#!/usr/bin/env python3
"""Strip the crude, floating beige interior shell from the CC0 electric car.

The Grab3D electric-car GLB ships with a placeholder cabin: pale seat/headliner
slabs suspended high inside the glass. We replace that cabin with the separate
charcoal interior, so this script drops only those pale interior components and
leaves every blue body panel, lamp, wheel and window untouched.

The body mesh is split into connected components. A component is removed when
its average base-colour is warm/light (R clearly above B) and its bounds sit
inside the cabin glazing. New index data is appended to the GLB's binary chunk;
all existing buffer views stay byte-for-byte valid.
"""
import io
import json
import struct

import numpy as np
from PIL import Image

SRC = "electric-car.glb"
DST = "electric-car-clean.glb"

# Cabin test: pale components wholly inside this volume are the placeholder.
CABIN_X = 0.68
CABIN_Y = (0.90, 1.46)
CABIN_Z = (-1.30, 0.40)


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


def read_accessor(gltf, binary, index):
    accessor = gltf["accessors"][index]
    view = gltf["bufferViews"][accessor["bufferView"]]
    fmt = {5126: ("f", 4), 5123: ("H", 2), 5125: ("I", 4), 5121: ("B", 1)}[accessor["componentType"]]
    comps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[accessor["type"]]
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    stride = view.get("byteStride", fmt[1] * comps)
    out = np.empty((accessor["count"], comps), dtype=np.float64)
    for i in range(accessor["count"]):
        out[i] = struct.unpack_from("<" + fmt[0] * comps, binary, start + i * stride)
    return out if comps > 1 else out[:, 0]


def component_labels(positions, indices):
    parent = np.arange(len(positions))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for tri in indices.reshape(-1, 3):
        union(tri[0], tri[1])
        union(tri[1], tri[2])
    return np.array([find(i) for i in range(len(positions))])


def body_basecolor(gltf, binary):
    material = gltf["materials"][gltf["meshes"][0]["primitives"][0]["material"]]
    image_index = material["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    image = gltf["images"][gltf["textures"][image_index]["source"]]
    view = gltf["bufferViews"][image["bufferView"]]
    blob = binary[view.get("byteOffset", 0):view.get("byteOffset", 0) + view["byteLength"]]
    return np.asarray(Image.open(io.BytesIO(blob)).convert("RGB")).astype(np.float32) / 255.0


def main():
    gltf, binary = load_glb(SRC)
    mesh = gltf["meshes"][0]
    primitive = mesh["primitives"][0]
    positions = read_accessor(gltf, binary, primitive["attributes"]["POSITION"])
    uvs = read_accessor(gltf, binary, primitive["attributes"]["TEXCOORD_0"])
    indices = read_accessor(gltf, binary, primitive["indices"]).astype(np.int64)
    triangles = indices.reshape(-1, 3)

    texture = body_basecolor(gltf, binary)
    height, width, _ = texture.shape
    px = np.clip((np.clip(uvs[:, 0], 0, 1) * (width - 1)).astype(int), 0, width - 1)
    py = np.clip((np.clip(uvs[:, 1], 0, 1) * (height - 1)).astype(int), 0, height - 1)
    vertex_color = texture[py, px]

    labels = component_labels(positions, indices)
    drop = np.zeros(len(positions), dtype=bool)
    removed = []
    for label in np.unique(labels):
        mask = labels == label
        points = positions[mask]
        low, high = points.min(0), points.max(0)
        average = vertex_color[mask].mean(0)
        warm_light = average[0] > 0.75 and average[0] > average[2]
        inside = (
            low[0] >= -CABIN_X and high[0] <= CABIN_X
            and low[1] >= CABIN_Y[0] and high[1] <= CABIN_Y[1]
            and low[2] >= CABIN_Z[0] and high[2] <= CABIN_Z[1]
        )
        if warm_light and inside:
            drop |= mask
            removed.append((int(mask.sum()), np.round(low, 2), np.round(high, 2), np.round(average * 255).astype(int)))

    keep = ~drop[triangles].any(axis=1)
    kept = triangles[keep].reshape(-1)
    print(f"removed {int(drop.sum())} verts / {len(triangles) - int(keep.sum())} tris "
          f"across {len(removed)} components; kept {int(keep.sum())} tris")
    for item in removed:
        print("  ", item)

    # Append the new index buffer and point the primitive at it.
    component_type = gltf["accessors"][primitive["indices"]]["componentType"]
    dtype = {5123: "<u2", 5125: "<u4"}[component_type]
    payload = kept.astype(dtype).tobytes()
    while len(binary) % 4:
        binary += b"\x00"
    while len(payload) % 4:
        payload += b"\x00"
    offset = len(binary)
    binary += payload
    gltf["bufferViews"].append({
        "buffer": 0,
        "byteOffset": offset,
        "byteLength": len(payload),
        "target": 34963,
    })
    index_view = len(gltf["bufferViews"]) - 1
    accessor = gltf["accessors"][primitive["indices"]]
    accessor["bufferView"] = index_view
    accessor["byteOffset"] = 0
    accessor["count"] = int(kept.size)
    accessor["min"] = [int(kept.min())]
    accessor["max"] = [int(kept.max())]
    gltf["buffers"][0]["byteLength"] = len(binary)

    json_chunk = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_chunk += b" " * ((4 - len(json_chunk) % 4) % 4)
    total = 12 + 8 + len(json_chunk) + 8 + len(binary)
    with open(DST, "wb") as fh:
        fh.write(struct.pack("<III", 0x46546C67, 2, total))
        fh.write(struct.pack("<II", len(json_chunk), 0x4E4F534A))
        fh.write(json_chunk)
        fh.write(struct.pack("<II", len(binary), 0x004E4942))
        fh.write(binary)
    print(f"wrote {DST}: {total} bytes")


if __name__ == "__main__":
    main()
