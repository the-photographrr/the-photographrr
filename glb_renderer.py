"""Isometric z-buffered GLB (binary glTF 2.0) renderer using numpy and Pillow."""

import base64
import io
import json
import math
import struct
from pathlib import Path

import numpy as np
from PIL import Image

ANGLE = math.radians(30)
COS_A = math.cos(ANGLE)
SIN_A = math.sin(ANGLE)

_DTYPE_MAP = {
    5120: np.int8,
    5121: np.uint8,
    5122: np.int16,
    5123: np.uint16,
    5125: np.uint32,
    5126: np.float32,
}
_COMP_COUNT = {
    "SCALAR": 1,
    "VEC2": 2,
    "VEC3": 3,
    "VEC4": 4,
    "MAT4": 16,
}


def _quat_to_mat4(q: list[float]) -> np.ndarray:
    x, y, z, w = q
    m = np.eye(4, dtype=np.float64)
    m[0, 0] = 1 - 2 * (y * y + z * z)
    m[0, 1] = 2 * (x * y - z * w)
    m[0, 2] = 2 * (x * z + y * w)
    m[1, 0] = 2 * (x * y + z * w)
    m[1, 1] = 1 - 2 * (x * x + z * z)
    m[1, 2] = 2 * (y * z - x * w)
    m[2, 0] = 2 * (x * z - y * w)
    m[2, 1] = 2 * (y * z + x * w)
    m[2, 2] = 1 - 2 * (x * x + y * y)
    return m


def _node_matrix(node: dict) -> np.ndarray:
    if "matrix" in node:
        return np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
    t = node.get("translation", [0.0, 0.0, 0.0])
    r = node.get("rotation", [0.0, 0.0, 0.0, 1.0])
    s = node.get("scale", [1.0, 1.0, 1.0])
    T = np.eye(4, dtype=np.float64)
    T[:3, 3] = t
    R = _quat_to_mat4(r)
    S = np.diag([s[0], s[1], s[2], 1.0])
    return T @ R @ S


def _read_accessor(gltf: dict, bin_blob: bytes, acc_idx: int) -> np.ndarray:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    dtype = _DTYPE_MAP[acc["componentType"]]
    n_comp = _COMP_COUNT[acc["type"]]
    count = acc["count"]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 0)
    elem_size = np.dtype(dtype).itemsize * n_comp

    if stride and stride != elem_size:
        raw = np.frombuffer(bin_blob, dtype=np.uint8, count=count * stride, offset=offset)
        raw = raw.reshape(count, stride)[:, :elem_size]
        arr = np.frombuffer(raw.tobytes(), dtype=dtype).reshape(count, n_comp)
    else:
        arr = np.frombuffer(bin_blob, dtype=dtype, count=count * n_comp, offset=offset).reshape(count, n_comp)
    return arr.astype(np.float64) if dtype == np.float32 else arr


def _load_images(gltf: dict, bin_blob: bytes) -> list[np.ndarray | None]:
    imgs: list[np.ndarray | None] = []
    for img_def in gltf.get("images", []):
        if "bufferView" in img_def:
            bv = gltf["bufferViews"][img_def["bufferView"]]
            off = bv.get("byteOffset", 0)
            data = bin_blob[off : off + bv["byteLength"]]
            pil_img = Image.open(io.BytesIO(data)).convert("RGBA")
            imgs.append(np.asarray(pil_img, dtype=np.float32) / 255.0)
        else:
            imgs.append(None)
    return imgs


def load_glb_primitives(path: str | Path) -> list[dict]:
    """Load all mesh primitives from a .glb file with world-space transforms and textures."""
    with open(path, "rb") as f:
        magic, _ver, _length = struct.unpack("<III", f.read(12))
        if magic != 0x46546C67:
            raise ValueError(f"Not a valid GLB file: {path}")
        c0_len, _c0_type = struct.unpack("<II", f.read(8))
        gltf = json.loads(f.read(c0_len))
        bin_blob = b""
        remaining = f.read()
        if len(remaining) >= 8:
            c1_len, c1_type = struct.unpack("<II", remaining[:8])
            if c1_type == 0x004E4942:
                bin_blob = remaining[8 : 8 + c1_len]

    images = _load_images(gltf, bin_blob)
    textures = gltf.get("textures", [])
    materials = gltf.get("materials", [])
    nodes = gltf.get("nodes", [])
    meshes = gltf.get("meshes", [])

    primitives: list[dict] = []

    def walk(node_idx: int, parent_mat: np.ndarray) -> None:
        node = nodes[node_idx]
        world_mat = parent_mat @ _node_matrix(node)
        if "mesh" in node:
            mesh = meshes[node["mesh"]]
            for prim in mesh.get("primitives", []):
                if prim.get("mode", 4) != 4:
                    continue
                attrs = prim["attributes"]
                pos = _read_accessor(gltf, bin_blob, attrs["POSITION"])
                ones = np.ones((len(pos), 1), dtype=np.float64)
                pos_w = (pos @ world_mat[:3, :3].T) + world_mat[:3, 3]

                uv = _read_accessor(gltf, bin_blob, attrs["TEXCOORD_0"]) if "TEXCOORD_0" in attrs else None
                if "indices" in prim:
                    idx = _read_accessor(gltf, bin_blob, prim["indices"]).reshape(-1).astype(np.int32)
                else:
                    idx = np.arange(len(pos_w), dtype=np.int32)

                base_color = np.array([0.8, 0.85, 0.9, 1.0], dtype=np.float32)
                tex_img = None
                emissive_factor = np.array([0.0, 0.0, 0.0], dtype=np.float32)
                emissive_tex = None
                alpha_mode = "OPAQUE"
                if "material" in prim:
                    mat = materials[prim["material"]]
                    alpha_mode = mat.get("alphaMode", "OPAQUE")
                    pbr = mat.get("pbrMetallicRoughness", {})
                    if "baseColorFactor" in pbr:
                        base_color = np.array(pbr["baseColorFactor"], dtype=np.float32)
                    if "baseColorTexture" in pbr:
                        tex_idx = pbr["baseColorTexture"]["index"]
                        src_idx = textures[tex_idx].get("source")
                        if src_idx is not None and src_idx < len(images):
                            tex_img = images[src_idx]
                    if "emissiveFactor" in mat:
                        emissive_factor = np.array(mat["emissiveFactor"], dtype=np.float32)
                    if "emissiveTexture" in mat:
                        et_idx = mat["emissiveTexture"]["index"]
                        src_idx = textures[et_idx].get("source")
                        if src_idx is not None and src_idx < len(images):
                            emissive_tex = images[src_idx]

                # Skip transparent glass overlays (e.g. Screen_Glass) so emissive screens underneath show through
                if alpha_mode == "BLEND" or base_color[3] < 0.5:
                    continue

                primitives.append(
                    {
                        "pos": pos_w,
                        "uv": uv,
                        "idx": idx.reshape(-1, 3),
                        "color": base_color,
                        "tex": tex_img,
                        "emissive_factor": emissive_factor,
                        "emissive_tex": emissive_tex,
                    }
                )
        for child in node.get("children", []):
            walk(child, world_mat)

    scene_idx = gltf.get("scene", 0)
    roots = gltf.get("scenes", [{}])[scene_idx].get("nodes", [])
    for r in roots:
        walk(r, np.eye(4, dtype=np.float64))

    return primitives


def _subdivide_prim(pts: np.ndarray, tris: np.ndarray, uv: np.ndarray | None, levels: int = 3) -> tuple[np.ndarray, np.ndarray, np.ndarray | None]:
    """Subdivide triangles so UV textures (like monitor screens) render with full detail."""
    v0 = pts[tris[:, 0]]
    v1 = pts[tris[:, 1]]
    v2 = pts[tris[:, 2]]
    if uv is not None:
        uv0 = uv[tris[:, 0]]
        uv1 = uv[tris[:, 1]]
        uv2 = uv[tris[:, 2]]
    else:
        uv0 = uv1 = uv2 = None

    for _ in range(levels):
        m01 = (v0 + v1) * 0.5
        m12 = (v1 + v2) * 0.5
        m20 = (v2 + v0) * 0.5
        v0_n = np.concatenate([v0, m01, m20, m01])
        v1_n = np.concatenate([m01, v1, m12, m12])
        v2_n = np.concatenate([m20, m12, v2, m20])
        v0, v1, v2 = v0_n, v1_n, v2_n
        if uv0 is not None:
            u01 = (uv0 + uv1) * 0.5
            u12 = (uv1 + uv2) * 0.5
            u20 = (uv2 + uv0) * 0.5
            uv0 = np.concatenate([uv0, u01, u20, u01])
            uv1 = np.concatenate([u01, uv1, u12, u12])
            uv2 = np.concatenate([u20, u12, uv2, u20])

    n = len(v0)
    new_pts = np.concatenate([v0, v1, v2], axis=0)
    new_tris = np.stack([np.arange(n), np.arange(n, 2 * n), np.arange(2 * n, 3 * n)], axis=1)
    new_uv = np.concatenate([uv0, uv1, uv2], axis=0) if uv0 is not None else None
    return new_pts, new_tris, new_uv


def render_glb_isometric_svg_image(
    glb_path: str | Path,
    room_x: float,
    room_y: float,
    room_z: float,
    target_height: float,
    yaw_deg: float = 0.0,
    title: str = "",
    supersample: int = 2,
    clip_bottom_ratio: float = 0.0,
) -> tuple[str, float]:
    """
    Render a .glb model into an isometric PNG embedded as an SVG <image> tag.
    Returns (svg_element_str, sort_depth).
    """
    prims = load_glb_primitives(glb_path)
    if not prims:
        return "", room_x + room_y

    # Compute overall bounding box in glTF space (Y-up)
    all_pos = np.vstack([p["pos"] for p in prims])
    mn = all_pos.min(axis=0)
    mx = all_pos.max(axis=0)
    center_xz = np.array([(mn[0] + mx[0]) * 0.5, mn[1], (mn[2] + mx[2]) * 0.5])
    model_h = max(mx[1] - mn[1], 1e-5)
    scale = target_height / model_h

    # Rotation around up-axis (yaw) in room space
    yr = math.radians(yaw_deg)
    cy, sy = math.cos(yr), math.sin(yr)

    # Convert glTF (gx, gy, gz) -> room (rx, ry, rz)
    # glTF: +Y up, +Z front -> room: +Z up, -X/-Y front
    tri_list = []
    for p in prims:
        v = (p["pos"] - center_xz) * scale
        # Map glTF (x, y, z) -> local (lx=x, ly=z, lz=y)
        lx, ly, lz = v[:, 0], v[:, 2], v[:, 1]
        rx = lx * cy - ly * sy
        ry = lx * sy + ly * cy
        rz = lz
        pts_room = np.stack([rx, ry, rz], axis=1)

        tris = p["idx"]
        uv_arr = p["uv"]
        if (p["emissive_tex"] is not None or (p["tex"] is not None and len(tris) <= 24)) and uv_arr is not None:
            pts_room, tris, uv_arr = _subdivide_prim(pts_room, tris, uv_arr, levels=5)

        v0 = pts_room[tris[:, 0]]
        v1 = pts_room[tris[:, 1]]
        v2 = pts_room[tris[:, 2]]

        # Face normals & lighting
        e1 = v1 - v0
        e2 = v2 - v0
        normals = np.cross(e1, e2)
        norms = np.linalg.norm(normals, axis=1, keepdims=True)
        normals = np.divide(normals, np.maximum(norms, 1e-8))

        # Studio light from top-front-left
        light = np.array([-0.55, -0.35, 0.76], dtype=np.float64)
        light /= np.linalg.norm(light)
        ndotl = np.abs(normals @ light)  # double-sided friendly shading
        shade = 0.42 + 0.58 * ndotl

        # Sample texture color at triangle centroid UV if textured
        n_tris = len(tris)
        colors = np.tile(p["color"][:3], (n_tris, 1))
        emissive = np.tile(p["emissive_factor"][:3], (n_tris, 1))
        if uv_arr is not None:
            uv_c = (uv_arr[tris[:, 0]] + uv_arr[tris[:, 1]] + uv_arr[tris[:, 2]]) / 3.0
            if p["tex"] is not None:
                th, tw = p["tex"].shape[:2]
                u_px = np.clip((np.mod(uv_c[:, 0], 1.0) * (tw - 1)).astype(np.int32), 0, tw - 1)
                v_px = np.clip((np.mod(uv_c[:, 1], 1.0) * (th - 1)).astype(np.int32), 0, th - 1)
                colors = colors * p["tex"][v_px, u_px, :3]
            if p["emissive_tex"] is not None:
                eth, etw = p["emissive_tex"].shape[:2]
                eu_px = np.clip((np.mod(uv_c[:, 0], 1.0) * (etw - 1)).astype(np.int32), 0, etw - 1)
                ev_px = np.clip((np.mod(uv_c[:, 1], 1.0) * (eth - 1)).astype(np.int32), 0, eth - 1)
                emissive = emissive * p["emissive_tex"][ev_px, eu_px, :3]

        lit_colors = np.clip(colors * shade[:, None] + emissive, 0.0, 1.0)

        # Project all 3 vertices to local 2D isometric coordinates (around base origin 0,0,0)
        # sx = (rx - ry) * COS_A, sy = -(rx + ry) * SIN_A - rz
        sx0 = (v0[:, 0] - v0[:, 1]) * COS_A
        sy0 = -(v0[:, 0] + v0[:, 1]) * SIN_A - v0[:, 2]
        sx1 = (v1[:, 0] - v1[:, 1]) * COS_A
        sy1 = -(v1[:, 0] + v1[:, 1]) * SIN_A - v1[:, 2]
        sx2 = (v2[:, 0] - v2[:, 1]) * COS_A
        sy2 = -(v2[:, 0] + v2[:, 1]) * SIN_A - v2[:, 2]

        # Depth along isometric view ray: larger (rx + ry - rz*0.5) is further back?
        # Wait: in our projection, smaller (rx + ry) and larger rz is closer to camera.
        # View vector points toward (+1, +1, -1) normalized.
        # Distance from camera increases with (rx + ry - rz).
        depth = ((v0[:, 0] + v0[:, 1] - v0[:, 2]) + (v1[:, 0] + v1[:, 1] - v1[:, 2]) + (v2[:, 0] + v2[:, 1] - v2[:, 2])) / 3.0
        if p["emissive_tex"] is not None:
            depth = depth - 35.0
        elif p["tex"] is not None:
            depth = depth - 8.0

        tri_list.append((sx0, sy0, sx1, sy1, sx2, sy2, depth, lit_colors))

    sx0 = np.concatenate([t[0] for t in tri_list])
    sy0 = np.concatenate([t[1] for t in tri_list])
    sx1 = np.concatenate([t[2] for t in tri_list])
    sy1 = np.concatenate([t[3] for t in tri_list])
    sx2 = np.concatenate([t[4] for t in tri_list])
    sy2 = np.concatenate([t[5] for t in tri_list])
    depth = np.concatenate([t[6] for t in tri_list])
    cols = np.vstack([t[7] for t in tri_list])

    # Sort back-to-front (largest depth first)
    order = np.argsort(-depth)
    sx0, sy0, sx1, sy1, sx2, sy2, cols = sx0[order], sy0[order], sx1[order], sy1[order], sx2[order], sy2[order], cols[order]

    min_x = float(min(sx0.min(), sx1.min(), sx2.min()))
    max_x = float(max(sx0.max(), sx1.max(), sx2.max()))
    min_y = float(min(sy0.min(), sy1.min(), sy2.min()))
    max_y = float(max(sy0.max(), sy1.max(), sy2.max()))

    pad = 2.0
    w_pt = max_x - min_x + 2 * pad
    h_pt = max_y - min_y + 2 * pad
    W = max(4, int(math.ceil(w_pt * supersample)))
    H = max(4, int(math.ceil(h_pt * supersample)))

    # Rasterize onto RGBA buffer using PIL ImageDraw in back-to-front painter's order
    from PIL import ImageDraw

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    ox = -min_x + pad
    oy = -min_y + pad
    x0 = (sx0 + ox) * supersample
    y0 = (sy0 + oy) * supersample
    x1 = (sx1 + ox) * supersample
    y1 = (sy1 + oy) * supersample
    x2 = (sx2 + ox) * supersample
    y2 = (sy2 + oy) * supersample
    rgb = (cols * 255).astype(np.uint8)

    for i in range(len(x0)):
        c = (int(rgb[i, 0]), int(rgb[i, 1]), int(rgb[i, 2]), 255)
        draw.polygon([(x0[i], y0[i]), (x1[i], y1[i]), (x2[i], y2[i])], fill=c)

    if supersample > 1:
        out_w = max(2, int(round(w_pt)))
        out_h = max(2, int(round(h_pt)))
        resample = getattr(Image, "Resampling", Image).LANCZOS
        img = img.resize((out_w, out_h), resample)
    else:
        out_w, out_h = W, H

    if 0.0 < clip_bottom_ratio < 0.9:
        keep_h = max(2, int(round(out_h * (1.0 - clip_bottom_ratio))))
        img = img.crop((0, 0, out_w, keep_h))
        oy -= out_h - keep_h
        out_h = keep_h

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    # Anchor at room (room_x, room_y, room_z)
    base_sx = 450 + (room_x - room_y) * COS_A
    base_sy = 448 - (room_x + room_y) * SIN_A - room_z
    img_x = round(base_sx - ox, 2)
    img_y = round(base_sy - oy, 2)

    title_el = f"<title>{title}</title>" if title else ""
    el = (
        f'<g>{title_el}'
        f'<image x="{img_x}" y="{img_y}" width="{out_w}" height="{out_h}" href="data:image/png;base64,{b64}"/>'
        f"</g>"
    )
    return el, room_x + room_y
