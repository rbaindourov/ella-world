"""
ELLA World — Headless Blender 5.2 Builder for Studio Relics & 3D Starlight Arcade Clubhouse
===========================================================================================
1. Exports `public/models/ella_studio_relics.glb` from `assets/blender/ella_dungeon_relics_and_items.blend`
   with clean origin-centered, ground-aligned parent nodes (`Relic_Obsidian_Crown`, `Relic_Prism_Wings`,
   `Relic_Shadow_Hood`, `Relic_Star_Lantern`, `Prop_Crystal_Cavern_Vein`, `Prop_Golden_Vault_Chest`,
   `Item_Starlight_Coin`, `Item_Swiftness_Potion`).
2. Compiles `assets/blueprints/starlight_arcade_clubhouse_blueprint.json` into:
   - `assets/blender/starlight_arcade_clubhouse.blend`
   - `public/models/starlight_arcade_clubhouse.glb`
   - `public/models/starlight_arcade_clubhouse.colliders.json`
   featuring a 3-wing indoor hangout (Cocoa Lounge, Ella's Forensics Detective HQ using studio props,
   and a 6-Cabinet Retro Neural-GIF Arcade Hall with dedicated `Arcade_Screen_0..5` UV quad screens).

Usage:
  /home/ella/.local/bin/blender -b -Y --factory-startup --python-exit-code 1 \
      -P /home/ella/projects/ella-world/scripts/build_clubhouse_and_studio_assets.py
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path("/home/ella/projects/ella-world")
RELICS_BLEND = REPO_ROOT / "assets" / "blender" / "ella_dungeon_relics_and_items.blend"
RELICS_GLB = REPO_ROOT / "public" / "models" / "ella_studio_relics.glb"

PROPS_LOOT_GLB = REPO_ROOT / "public" / "models" / "ella_world_props_loot.glb"
FORENSICS_PROPS_BLEND = Path(
    os.environ.get(
        "ELLA_FORENSICS_PROPS_BLEND",
        "/home/ella/.gemini/antigravity/brain/345cfb38-5b9c-47a3-bf92-6f8a080de950/scratch/blender-studio/projects/ella_world/forensics_cast/scene_props_3d.blend",
    )
)

CLUBHOUSE_BP = REPO_ROOT / "assets" / "blueprints" / "starlight_arcade_clubhouse_blueprint.json"
CLUBHOUSE_BLEND = REPO_ROOT / "assets" / "blender" / "starlight_arcade_clubhouse.blend"
CLUBHOUSE_GLB = REPO_ROOT / "public" / "models" / "starlight_arcade_clubhouse.glb"
CLUBHOUSE_COLLIDERS = REPO_ROOT / "public" / "models" / "starlight_arcade_clubhouse.colliders.json"
PREVIEW_DIR = Path(
    os.environ.get(
        "ELLA_PREVIEW_DIR",
        "/home/ella/.gemini/antigravity/brain/345cfb38-5b9c-47a3-bf92-6f8a080de950/scratch/renders",
    )
)


def bl_box_to_three_collider(
    cid: str,
    ctype: str,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
) -> dict:
    min_x, max_x = min(x0, x1), max(x0, x1)
    min_z, max_z = min(-y1, -y0), max(-y1, -y0)
    bot_y, top_y = min(z0, z1), max(z0, z1)
    return {
        "id": cid,
        "type": ctype,
        "minX": round(min_x, 4),
        "maxX": round(max_x, 4),
        "minZ": round(min_z, 4),
        "maxZ": round(max_z, 4),
        "bottomY": round(bot_y, 4),
        "topY": round(top_y, 4),
        "x": round((min_x + max_x) * 0.5, 4),
        "y": round((bot_y + top_y) * 0.5, 4),
        "z": round((min_z + max_z) * 0.5, 4),
        "w": round(max_x - min_x, 4),
        "h": round(top_y - bot_y, 4),
        "d": round(max_z - min_z, 4),
    }


def bl_point_to_three(pt) -> list[float]:
    return [round(float(pt[0]), 4), round(float(pt[2]), 4), round(float(-pt[1]), 4)]


def make_pbr_mat(
    name: str,
    base_rgba: tuple[float, float, float, float],
    roughness: float = 0.5,
    metallic: float = 0.15,
    emit_rgba: tuple[float, float, float, float] | None = None,
    emit_strength: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    if not mat.node_tree:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = base_rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emit_rgba and emit_strength > 0.0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emit_rgba
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def add_beveled_box(
    name: str,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    mat: bpy.types.Material,
    bevel_w: float = 0.03,
    collection: bpy.types.Collection | None = None,
) -> bpy.types.Object:
    cx, cy, cz = (x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5
    sx, sy, sz = max(abs(x1 - x0), 0.02), max(abs(y1 - y0), 0.02), max(abs(z1 - z0), 0.02)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if bevel_w > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=min(bevel_w, sx * 0.2, sy * 0.2, sz * 0.2),
            segments=2,
            affect="EDGES",
        )
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def subtract_intervals(span_start: float, span_end: float, holes: list[tuple[float, float]]) -> list[tuple[float, float]]:
    segments = [(span_start, span_end)]
    for h0, h1 in holes:
        lo, hi = min(h0, h1), max(h0, h1)
        nxt = []
        for s0, s1 in segments:
            if hi <= s0 + 0.02 or lo >= s1 - 0.02:
                nxt.append((s0, s1))
            else:
                if lo > s0 + 0.05:
                    nxt.append((s0, lo))
                if hi < s1 - 0.05:
                    nxt.append((hi, s1))
        segments = nxt
    return segments


def build_segmented_wall(
    wall_id: str,
    axis: str,
    fixed_coord: float,
    span_start: float,
    span_end: float,
    thickness: float,
    z_base: float,
    z_top: float,
    door_holes: list[tuple[float, float, float]],
    wall_mat: bpy.types.Material,
    trim_mat: bpy.types.Material,
    neon_mat: bpy.types.Material,
    col: bpy.types.Collection,
    colliders: list[dict],
) -> None:
    solid_spans = subtract_intervals(span_start, span_end, [(d0, d1) for d0, d1, _ in door_holes])
    half_t = thickness * 0.5
    for idx, (s0, s1) in enumerate(solid_spans):
        seg_name = f"{wall_id}_Seg_{idx:02d}"
        if axis == "x":
            x0, x1, y0, y1 = s0, s1, fixed_coord - half_t, fixed_coord + half_t
        else:
            x0, x1, y0, y1 = fixed_coord - half_t, fixed_coord + half_t, s0, s1
        add_beveled_box(seg_name, x0, x1, y0, y1, z_base, z_top, wall_mat, bevel_w=0.03, collection=col)
        add_beveled_box(f"{seg_name}_Baseboard", x0 - 0.02, x1 + 0.02, y0 - 0.02, y1 + 0.02, z_base, z_base + 0.18, trim_mat, bevel_w=0.015, collection=col)
        add_beveled_box(f"{seg_name}_Crown", x0 - 0.03, x1 + 0.03, y0 - 0.03, y1 + 0.03, z_top - 0.16, z_top, trim_mat, bevel_w=0.015, collection=col)
        if (s1 - s0) >= 1.2:
            add_beveled_box(f"{seg_name}_NeonRail", x0 - 0.012, x1 + 0.012, y0 - 0.012, y1 + 0.012, z_base + 1.45, z_base + 1.52, neon_mat, bevel_w=0.008, collection=col)
        colliders.append(bl_box_to_three_collider(seg_name, "wall", x0, x1, y0, y1, z_base, z_top))

    for d_idx, (d0, d1, d_clear_z) in enumerate(door_holes):
        lo, hi = max(span_start, min(d0, d1)), min(span_end, max(d0, d1))
        if hi - lo <= 0.1:
            continue
        lintel_bot = max(d_clear_z, z_base + 2.85)
        if z_top > lintel_bot + 0.12:
            lname = f"{wall_id}_Lintel_{d_idx:02d}"
            ov = 0.05
            if axis == "x":
                lx0, lx1, ly0, ly1 = lo - ov, hi + ov, fixed_coord - half_t, fixed_coord + half_t
            else:
                lx0, lx1, ly0, ly1 = fixed_coord - half_t, fixed_coord + half_t, lo - ov, hi + ov
            add_beveled_box(lname, lx0, lx1, ly0, ly1, lintel_bot, z_top, wall_mat, bevel_w=0.02, collection=col)
            add_beveled_box(f"{lname}_Arch", lx0 - 0.04, lx1 + 0.04, ly0 - 0.04, ly1 + 0.04, lintel_bot, lintel_bot + 0.16, trim_mat, bevel_w=0.02, collection=col)
            colliders.append(bl_box_to_three_collider(lname, "wall", lx0, lx1, ly0, ly1, lintel_bot, z_top))


def export_studio_relics_glb() -> None:
    """Export all 8 marked ELLA World relics & dungeon items as origin-centered nodes in ella_studio_relics.glb."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.use_scripts_auto_execute = False

    asset_names = [
        "Relic_Obsidian_Crown",
        "Relic_Prism_Wings",
        "Relic_Shadow_Hood",
        "Relic_Star_Lantern",
        "Prop_Crystal_Cavern_Vein",
        "Prop_Golden_Vault_Chest",
        "Item_Starlight_Coin",
        "Item_Swiftness_Potion",
    ]

    for asset_name in asset_names:
        imported: list[bpy.types.Object] = []
        with bpy.data.libraries.load(str(RELICS_BLEND), link=False) as (data_from, data_to):
            if asset_name in data_from.collections:
                data_to.collections = [asset_name]
            elif asset_name in data_from.objects:
                data_to.objects = [asset_name]

        if getattr(data_to, "collections", None):
            for c in data_to.collections:
                if not c:
                    continue
                for o in list(c.objects):
                    if o.type == "MESH":
                        cp = o.copy()
                        cp.data = o.data.copy()
                        bpy.context.scene.collection.objects.link(cp)
                        imported.append(cp)
                bpy.data.collections.remove(c)
        if getattr(data_to, "objects", None):
            for o in data_to.objects:
                if o and o.type == "MESH":
                    bpy.context.scene.collection.objects.link(o)
                    imported.append(o)

        if not imported:
            continue
        bpy.context.view_layer.update()

        mins = Vector((1e9, 1e9, 1e9))
        maxs = Vector((-1e9, -1e9, -1e9))
        for o in imported:
            mw = o.matrix_world
            for v in o.data.vertices:
                wv = mw @ v.co
                mins.x, mins.y, mins.z = min(mins.x, wv.x), min(mins.y, wv.y), min(mins.z, wv.z)
                maxs.x, maxs.y, maxs.z = max(maxs.x, wv.x), max(maxs.y, wv.y), max(maxs.z, wv.z)

        anchor = Vector(((mins.x + maxs.x) * 0.5, (mins.y + maxs.y) * 0.5, mins.z))
        recenter = Matrix.Translation(-anchor)

        root_empty = bpy.data.objects.new(asset_name, None)
        bpy.context.scene.collection.objects.link(root_empty)
        for idx, o in enumerate(imported):
            mw = o.matrix_world.copy()
            o.parent = None
            o.data.transform(recenter @ mw)
            o.matrix_world = Matrix.Identity(4)
            o.name = f"{asset_name}_Part_{idx}"
            o.parent = root_empty
            o.data.update()

    RELICS_GLB.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(RELICS_GLB),
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_cameras=False,
        export_lights=False,
    )
    print(f"[StudioRelics] Exported {RELICS_GLB} ({RELICS_GLB.stat().st_size} bytes)")


def build_arcade_cabinet(
    idx: int,
    game_id: str,
    bx: float,
    by: float,
    yaw_deg: float,
    accent_rgba: tuple[float, float, float, float],
    body_mat: bpy.types.Material,
    silver_mat: bpy.types.Material,
    col: bpy.types.Collection,
    colliders: list[dict],
) -> dict:
    """Build a sculpted 3D Retro Arcade Cabinet + UV-mapped `Arcade_Screen_{idx}` mesh facing the player."""
    accent_mat = make_pbr_mat(
        f"Club_ArcadeAccent_{idx}",
        accent_rgba,
        roughness=0.22,
        metallic=0.25,
        emit_rgba=accent_rgba,
        emit_strength=0.65,
    )
    screen_mat = make_pbr_mat(
        f"Club_ArcadeScreenMat_{idx}",
        (1.0, 1.0, 1.0, 1.0),
        roughness=0.18,
        metallic=0.0,
        emit_rgba=(0.85, 0.92, 1.0, 1.0),
        emit_strength=0.45,
    )

    rot_m = Euler((0.0, 0.0, math.radians(yaw_deg)), "XYZ").to_matrix().to_4x4()
    trans_m = Matrix.Translation(Vector((bx, by, 0.0)))
    xform = trans_m @ rot_m

    def make_local_part(pname: str, x0, x1, y0, y1, z0, z1, pmat, bev=0.02):
        o = add_beveled_box(pname, x0, x1, y0, y1, z0, z1, pmat, bevel_w=bev, collection=col)
        o.data.transform(xform)
        o.data.update()
        return o

    # Cabinet lower pedestal, recessed CRT housing, control deck, side neon T-molding & marquee header
    make_local_part(f"Arcade_Cab_{idx}_Base", -0.52, 0.52, -0.44, 0.44, 0.0, 1.02, body_mat, 0.025)
    make_local_part(f"Arcade_Cab_{idx}_Upper", -0.52, 0.52, -0.44, 0.26, 1.02, 2.08, body_mat, 0.025)
    make_local_part(f"Arcade_Cab_{idx}_Deck", -0.54, 0.54, 0.14, 0.52, 0.94, 1.06, accent_mat, 0.02)
    make_local_part(f"Arcade_Cab_{idx}_Marquee", -0.54, 0.54, -0.18, 0.34, 2.02, 2.26, accent_mat, 0.02)
    make_local_part(f"Arcade_Cab_{idx}_TrimL", -0.55, -0.51, -0.45, 0.45, 0.04, 2.24, accent_mat, 0.01)
    make_local_part(f"Arcade_Cab_{idx}_TrimR", 0.51, 0.55, -0.45, 0.45, 0.04, 2.24, accent_mat, 0.01)
    # Joysticks & arcade buttons on control deck
    for jx in (-0.22, 0.22):
        make_local_part(f"Arcade_Cab_{idx}_Stick_{jx:+.2f}", jx - 0.02, jx + 0.02, 0.32, 0.36, 1.06, 1.18, silver_mat, 0.005)
        make_local_part(f"Arcade_Cab_{idx}_Ball_{jx:+.2f}", jx - 0.045, jx + 0.045, 0.30, 0.38, 1.16, 1.23, accent_mat, 0.015)

    # Dedicated flat 1:1 UV-mapped CRT Screen Quad (`Arcade_Screen_{idx}`, local +Y forward before yaw rotation)
    bm_scr = bmesh.new()
    uv_layer = bm_scr.loops.layers.uv.new("UVMap")
    # Tilted slightly back like an authentic arcade monitor (y=0.28 at bottom z=1.14 -> y=0.16 at top z=1.90)
    v_bl = bm_scr.verts.new((-0.42, 0.28, 1.14))
    v_br = bm_scr.verts.new((0.42, 0.28, 1.14))
    v_tr = bm_scr.verts.new((0.42, 0.16, 1.90))
    v_tl = bm_scr.verts.new((-0.42, 0.16, 1.90))
    face = bm_scr.faces.new((v_bl, v_br, v_tr, v_tl))
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv
    bmesh.ops.transform(bm_scr, matrix=xform, verts=bm_scr.verts)
    bmesh.ops.recalc_face_normals(bm_scr, faces=bm_scr.faces)

    m_scr = bpy.data.meshes.new(f"Arcade_Screen_{idx}_Mesh")
    bm_scr.to_mesh(m_scr)
    bm_scr.free()
    o_scr = bpy.data.objects.new(f"Arcade_Screen_{idx}", m_scr)
    o_scr.data.materials.append(screen_mat)
    col.objects.link(o_scr)

    # Register solid cabinet collider
    colliders.append(
        bl_box_to_three_collider(
            f"Arcade_Cab_{idx}",
            "obstacle",
            bx - 0.58,
            bx + 0.58,
            by - 0.56,
            by + 0.56,
            0.0,
            2.26,
        )
    )

    front_stand = trans_m @ rot_m @ Vector((0.0, 1.15, 0.0))
    return {
        "index": idx,
        "screenNode": f"Arcade_Screen_{idx}",
        "gameId": game_id,
        "position": bl_point_to_three((bx, by, 1.45)),
        "interactPos": bl_point_to_three((front_stand.x, front_stand.y, 0.0)),
    }


def append_forensics_prop(
    prop_name: str,
    instance_id: str,
    target_pos: tuple[float, float, float],
    target_max_dim: float,
    yaw_deg: float,
    col: bpy.types.Collection,
) -> bool:
    if not FORENSICS_PROPS_BLEND.is_file():
        return False
    with bpy.data.libraries.load(str(FORENSICS_PROPS_BLEND), link=False) as (data_from, data_to):
        if prop_name not in data_from.objects:
            return False
        data_to.objects = [prop_name]

    obj = data_to.objects[0] if data_to.objects else None
    if obj is None or obj.type != "MESH":
        return False
    obj.name = instance_id
    col.objects.link(obj)
    bpy.context.view_layer.update()

    mw = obj.matrix_world.copy()
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for v in obj.data.vertices:
        wv = mw @ v.co
        mins.x, mins.y, mins.z = min(mins.x, wv.x), min(mins.y, wv.y), min(mins.z, wv.z)
        maxs.x, maxs.y, maxs.z = max(maxs.x, wv.x), max(maxs.y, wv.y), max(maxs.z, wv.z)

    span = max(maxs.x - mins.x, maxs.y - mins.y, maxs.z - mins.z, 1e-3)
    s_fac = target_max_dim / span
    anchor = Vector(((mins.x + maxs.x) * 0.5, (mins.y + maxs.y) * 0.5, mins.z))

    xform = (
        Matrix.Translation(Vector(target_pos))
        @ Euler((0.0, 0.0, math.radians(yaw_deg)), "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((s_fac, s_fac, s_fac, 1.0))
        @ Matrix.Translation(-anchor)
        @ mw
    )
    obj.parent = None
    obj.data.transform(xform)
    obj.matrix_world = Matrix.Identity(4)
    obj.data.update()

    # Decimate high-poly photogrammetry Forensics props cleanly so total Clubhouse zone stays < 22k tris!
    poly_count = len(obj.data.polygons)
    if poly_count > 850:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        dec = obj.modifiers.new(name="ClubDecimate", type="DECIMATE")
        dec.ratio = max(0.12, min(1.0, 800.0 / float(poly_count)))
        bpy.ops.object.modifier_apply(modifier=dec.name)
        obj.data.update()
    return True


def build_starlight_arcade_clubhouse() -> None:
    spec = json.loads(CLUBHOUSE_BP.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.use_scripts_auto_execute = False

    col = bpy.data.collections.new(spec["collectionName"])
    bpy.context.scene.collection.children.link(col)

    # Cozy Clubhouse PBR Palette
    mat_floor_lounge = make_pbr_mat("Club_WoodParquet", (0.22, 0.14, 0.10, 1.0), roughness=0.42, metallic=0.05)
    mat_floor_forensics = make_pbr_mat("Club_SlateTile", (0.10, 0.13, 0.20, 1.0), roughness=0.38, metallic=0.12)
    mat_floor_arcade = make_pbr_mat("Club_ArcadeCarpet", (0.06, 0.04, 0.14, 1.0), roughness=0.68, metallic=0.08)
    mat_wall_plum = make_pbr_mat("Club_WallPlum", (0.14, 0.09, 0.24, 1.0), roughness=0.58, metallic=0.08)
    mat_rose_gold = make_pbr_mat("Club_RoseGold", (0.88, 0.62, 0.48, 1.0), roughness=0.26, metallic=0.82)
    mat_neon_pink = make_pbr_mat(
        "Club_NeonPink",
        (0.96, 0.28, 0.68, 1.0),
        roughness=0.18,
        metallic=0.05,
        emit_rgba=(0.96, 0.28, 0.68, 1.0),
        emit_strength=0.75,
    )
    mat_neon_cyan = make_pbr_mat(
        "Club_NeonCyan",
        (0.12, 0.76, 0.98, 1.0),
        roughness=0.18,
        metallic=0.05,
        emit_rgba=(0.12, 0.76, 0.98, 1.0),
        emit_strength=0.75,
    )
    mat_cab_dark = make_pbr_mat("Club_CabinetObsidian", (0.045, 0.05, 0.095, 1.0), roughness=0.32, metallic=0.35)
    mat_silver = make_pbr_mat("Club_Chrome", (0.82, 0.86, 0.92, 1.0), roughness=0.18, metallic=0.90)
    mat_sofa_velvet = make_pbr_mat("Club_SofaVelvet", (0.58, 0.18, 0.46, 1.0), roughness=0.65, metallic=0.04)
    mat_rug_pastel = make_pbr_mat("Club_StarRug", (0.34, 0.18, 0.56, 1.0), roughness=0.78, metallic=0.02)
    mat_wood_desk = make_pbr_mat("Club_OakDesk", (0.34, 0.20, 0.11, 1.0), roughness=0.45, metallic=0.05)

    colliders: list[dict] = []
    doorways = spec["doorways"]

    # 1. Rooms & Doorways
    for room in spec["rooms"]:
        rid = room["id"]
        cx, cy = float(room["x"]), float(room["y"])
        w, d = float(room["w"]), float(room["d"])
        fz = float(room.get("floor_z", 0.0))
        wh = float(room.get("wall_h", 4.5))
        wt = float(room.get("wall_t", 0.45))
        theme = room.get("theme", "lounge")

        x0, x1 = cx - w * 0.5, cx + w * 0.5
        y0, y1 = cy - d * 0.5, cy + d * 0.5
        fmat = mat_floor_arcade if theme == "arcade" else (mat_floor_forensics if theme == "forensics" else mat_floor_lounge)
        nmat = mat_neon_cyan if theme in ("arcade", "forensics") else mat_neon_pink

        add_beveled_box(f"{rid}_Floor", x0, x1, y0, y1, fz - 0.45, fz, fmat, bevel_w=0.02, collection=col)
        colliders.append(bl_box_to_three_collider(f"{rid}_Floor", "floor", x0, x1, y0, y1, fz - 0.45, fz))

        walls_cfg = room.get("walls", {})
        tol = wt * 1.4
        if walls_cfg.get("south", True):
            hs = [(dw["x"] - dw["w"] * 0.5, dw["x"] + dw["w"] * 0.5, dw["clear_z"]) for dw in doorways if dw["w"] >= dw["d"] and abs(dw["y"] - y0) <= tol]
            build_segmented_wall(f"{rid}_WallS", "x", y0, x0, x1, wt, fz, fz + wh, hs, mat_wall_plum, mat_rose_gold, nmat, col, colliders)
        if walls_cfg.get("north", True):
            hn = [(dw["x"] - dw["w"] * 0.5, dw["x"] + dw["w"] * 0.5, dw["clear_z"]) for dw in doorways if dw["w"] >= dw["d"] and abs(dw["y"] - y1) <= tol]
            build_segmented_wall(f"{rid}_WallN", "x", y1, x0, x1, wt, fz, fz + wh, hn, mat_wall_plum, mat_rose_gold, nmat, col, colliders)
        if walls_cfg.get("west", True):
            hw = [(dw["y"] - dw["d"] * 0.5, dw["y"] + dw["d"] * 0.5, dw["clear_z"]) for dw in doorways if dw["d"] > dw["w"] and abs(dw["x"] - x0) <= tol]
            build_segmented_wall(f"{rid}_WallW", "y", x0, y0, y1, wt, fz, fz + wh, hw, mat_wall_plum, mat_rose_gold, nmat, col, colliders)
        if walls_cfg.get("east", True):
            he = [(dw["y"] - dw["d"] * 0.5, dw["y"] + dw["d"] * 0.5, dw["clear_z"]) for dw in doorways if dw["d"] > dw["w"] and abs(dw["x"] - x1) <= tol]
            build_segmented_wall(f"{rid}_WallE", "y", x1, y0, y1, wt, fz, fz + wh, he, mat_wall_plum, mat_rose_gold, nmat, col, colliders)

        if room.get("rib_arches", False):
            for ay in (-3.2, 0.0, 3.2):
                add_beveled_box(f"{rid}_Beam_{ay:+.1f}", x0 + 0.1, x1 - 0.1, ay - 0.18, ay + 0.18, fz + wh - 0.22, fz + wh + 0.18, mat_rose_gold, bevel_w=0.03, collection=col)

    # 2. Central Cocoa Lounge Plush Rug, Twin Velvet Sofas (kept clear of X=0 & Y=0 nav axes!) & Coffee Tables
    add_beveled_box("Lounge_CenterRug", -3.8, 3.8, -2.6, 3.2, 0.0, 0.025, mat_rug_pastel, bevel_w=0.01, collection=col)
    seats_meta: list[dict] = []
    for tag, sx, sy, yaw in (("WestSofa", -3.4, 2.4, -35.0), ("EastSofa", 3.4, 2.4, 35.0)):
        s_rot = Euler((0.0, 0.0, math.radians(yaw)), "XYZ").to_matrix().to_4x4()
        s_tr = Matrix.Translation(Vector((sx, sy, 0.0)))
        for p_id, x0, x1, y0, y1, z0, z1, m in (
            ("Seat", -1.15, 1.15, -0.45, 0.45, 0.0, 0.46, mat_sofa_velvet),
            ("Back", -1.15, 1.15, 0.28, 0.52, 0.46, 0.98, mat_sofa_velvet),
            ("ArmL", -1.28, -1.05, -0.45, 0.50, 0.0, 0.68, mat_rose_gold),
            ("ArmR", 1.05, 1.28, -0.45, 0.50, 0.0, 0.68, mat_rose_gold),
        ):
            po = add_beveled_box(f"Lounge_{tag}_{p_id}", x0, x1, y0, y1, z0, z1, m, bevel_w=0.04, collection=col)
            po.data.transform(s_tr @ s_rot)
            po.data.update()
        colliders.append(bl_box_to_three_collider(f"Lounge_{tag}", "obstacle", sx - 1.1, sx + 1.1, sy - 0.55, sy + 0.55, 0.0, 0.95))
        seats_meta.append({"id": f"Lounge_{tag}", "position": bl_point_to_three((sx, sy - 0.15, 0.0)), "yawDeg": yaw + 180.0})

    # North Lounge Feature Stage + Cosmic Saturn Sculpture & Forensics HQ Investigation Props
    add_beveled_box("Lounge_NorthStage", -2.8, 2.8, 4.3, 5.6, 0.0, 0.32, mat_rose_gold, bevel_w=0.03, collection=col)
    colliders.append(bl_box_to_three_collider("Lounge_NorthStage", "platform", -2.8, 2.8, 4.3, 5.6, 0.0, 0.32))
    append_forensics_prop("Prop_Saturn_Backdrop", "Club_SaturnMural", (0.0, 5.15, 1.55), 3.8, 0.0, col)
    append_forensics_prop("Prop_Cosmic_Planet", "Club_CeilingPlanet", (0.0, 0.6, 3.35), 1.05, 25.0, col)
    append_forensics_prop("Prop_Potted_Succulent", "Club_PlantL", (-5.8, 4.8, 0.0), 0.72, 0.0, col)
    append_forensics_prop("Prop_Potted_Succulent", "Club_PlantR", (5.8, 4.8, 0.0), 0.72, 45.0, col)

    # 3. West Wing — Ella's Forensics Detective HQ Desk & Props (placed around perimeter so X=-11, Y=0 center is wide open!)
    add_beveled_box("Forensics_Desk", -14.8, -12.6, 2.5, 3.9, 0.0, 0.78, mat_wood_desk, bevel_w=0.03, collection=col)
    colliders.append(bl_box_to_three_collider("Forensics_Desk", "obstacle", -14.8, -12.6, 2.5, 3.9, 0.0, 0.78))
    append_forensics_prop("Prop_Magnifying_Glass", "Forensics_Magnifier", (-13.4, 3.1, 0.79), 0.52, -30.0, col)
    append_forensics_prop("Prop_Binder_Notebook", "Forensics_Binder", (-14.2, 3.2, 0.79), 0.45, 12.0, col)
    append_forensics_prop("Prop_Stationery_Cup", "Forensics_Cup", (-14.5, 3.6, 0.79), 0.28, 0.0, col)
    append_forensics_prop("Prop_Headphones", "Forensics_Headphones", (-12.9, 3.4, 0.79), 0.38, 40.0, col)
    append_forensics_prop("Prop_Swivel_Chair", "Forensics_SwivelChair", (-13.7, 1.75, 0.0), 0.96, 0.0, col)
    seats_meta.append({"id": "Forensics_SwivelChair", "position": bl_point_to_three((-13.7, 1.75, 0.0)), "yawDeg": 180.0})

    append_forensics_prop("Prop_Wooden_Dresser", "Forensics_CaseCabinet", (-15.8, -2.6, 0.0), 1.45, 90.0, col)
    colliders.append(bl_box_to_three_collider("Forensics_CaseCabinet", "obstacle", -16.4, -15.2, -3.4, -1.8, 0.0, 0.95))
    append_forensics_prop("Prop_Interrogation_Chair", "Forensics_GuestChair", (-11.2, -3.2, 0.0), 0.98, 180.0, col)
    append_forensics_prop("Prop_Interrogation_Spotlight", "Forensics_Lamp", (-9.6, -3.6, 0.0), 1.15, 145.0, col)
    append_forensics_prop("Prop_Picture_Frame", "Forensics_ClueBoard", (-13.7, 4.72, 1.85), 1.35, 0.0, col)
    append_forensics_prop("Prop_Sticky_Notes", "Forensics_ClueNotes", (-11.6, 4.72, 1.75), 0.85, 0.0, col)

    # 4. East Wing — 6 Retro Neural-GIF Arcade Cabinets (`Arcade_Screen_0..5`)
    # North row at y = +3.85 (facing south, yaw=180), South row at y = -3.85 (facing north, yaw=0)
    arcade_machines = []
    for cab in spec["arcadeCabinets"]:
        arcade_machines.append(
            build_arcade_cabinet(
                idx=int(cab["index"]),
                game_id=cab["gameId"],
                bx=float(cab["x"]),
                by=float(cab["y"]),
                yaw_deg=float(cab["yaw_deg"]),
                accent_rgba=tuple(cab["accent"]),
                body_mat=mat_cab_dark,
                silver_mat=mat_silver,
                col=col,
                colliders=colliders,
            )
        )

    # Neon pixel-star runner strip down the center of the Arcade Hall
    add_beveled_box("Arcade_CenterNeonRunner", 8.2, 15.8, -0.55, 0.55, 0.0, 0.02, mat_neon_cyan, bevel_w=0.005, collection=col)

    # Downscale any 1K/2K imported prop textures to 256x256 so total RGBA8 GPU VRAM stays < 8 MB (mobile-safe!)
    for img in list(bpy.data.images):
        if img.size[0] > 256 or img.size[1] > 256:
            nw = min(256, max(64, img.size[0] // 4))
            nh = min(256, max(64, img.size[1] // 4))
            try:
                img.scale(nw, nh)
                img.pack()
            except Exception:
                pass

    CLUBHOUSE_BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(CLUBHOUSE_BLEND))

    CLUBHOUSE_GLB.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(CLUBHOUSE_GLB),
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_image_format="WEBP",
        export_image_quality=78,
        export_cameras=False,
        export_lights=False,
    )

    manifest = {
        "zoneId": spec["zoneId"],
        "title": spec["title"],
        "coordinateSystem": "threejs-gltf-yup-meters",
        "playerMetrics": {"heightM": 1.80, "radiusM": 0.30, "doorwayMinClearanceM": 2.85},
        "spawnPoints": [
            {
                "id": sp["id"],
                "role": sp.get("role", "player"),
                "position": bl_point_to_three((sp["x"], sp["y"], sp.get("z", 0.0))),
                "yawDeg": float(sp.get("yaw_deg", 0.0)),
            }
            for sp in spec["spawnPoints"]
        ],
        "navigationEdges": [
            {"name": ne["name"], "from": bl_point_to_three(ne["from"]), "to": bl_point_to_three(ne["to"])}
            for ne in spec["navigationEdges"]
        ],
        "arcadeMachines": arcade_machines,
        "seats": seats_meta,
        "relicSockets": [],
        "colliders": colliders,
    }
    CLUBHOUSE_COLLIDERS.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[Clubhouse] Exported {CLUBHOUSE_GLB} ({CLUBHOUSE_GLB.stat().st_size} bytes, {len(colliders)} colliders)")

    # Render quick EEVEE verification shot inside the Clubhouse looking into Lounge + Arcade Wing!
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    wld = bpy.data.worlds.new("ClubPreviewWorld")
    sc.world = wld
    wld.use_nodes = True
    bg = wld.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.08, 0.05, 0.14, 1.0)
        bg.inputs[1].default_value = 1.1

    for lname, lpos, lcol, lener in (
        ("ClubKey", (0.0, -1.5, 3.9), (1.0, 0.92, 0.88), 320.0),
        ("ArcadeGlow", (12.0, 0.0, 3.6), (0.55, 0.88, 1.0), 280.0),
        ("ForensicsGlow", (-12.0, 0.0, 3.6), (0.95, 0.78, 1.0), 260.0),
    ):
        ld = bpy.data.lights.new(lname, type="POINT")
        ld.energy = lener
        ld.color = lcol
        lo = bpy.data.objects.new(lname, ld)
        sc.collection.objects.link(lo)
        lo.location = lpos

    cam_d = bpy.data.cameras.new("ClubVerifyCam")
    cam_d.lens = 22.0
    cam_o = bpy.data.objects.new("ClubVerifyCam", cam_d)
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720

    # Shot 1: Lounge -> Arcade Hall view
    cam_o.location = Vector((-3.2, -3.8, 1.75))
    cam_o.rotation_euler = (Vector((11.5, 1.2, 1.4)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(PREVIEW_DIR / "clubhouse_lounge_and_arcade.png")
    bpy.ops.render.render(write_still=True)

    # Shot 2: Forensics HQ view
    cam_o.location = Vector((-8.2, -2.5, 1.75))
    cam_o.rotation_euler = (Vector((-13.6, 2.8, 1.1)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(PREVIEW_DIR / "clubhouse_forensics_hq.png")
    bpy.ops.render.render(write_still=True)


def main() -> int:
    export_studio_relics_glb()
    build_starlight_arcade_clubhouse()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
