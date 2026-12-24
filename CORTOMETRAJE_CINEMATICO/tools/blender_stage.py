"""Intérprete de planos mudos en Blender 4.5 LTS con actuación silenciosa y multi-personaje."""
import json
import math
from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "referencias_tiktok/karlo_blender/Karlo_entre_nubes.blend"


def linear(hexcode):
    rgb = [int(hexcode[i:i+2], 16)/255 for i in (1, 3, 5)]
    return tuple(c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in rgb)


def triplets(values):
    return list(zip(values[::3], values[1::3], values[2::3]))


def add(name, data, parent=None):
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    return obj


def animate(obj, field, values):
    values = list(values)
    if not values:
        return
    constant = all(value == values[0] for value in values)
    for frame, value in enumerate(values, 1):
        setattr(obj, field, value)
        if constant:
            break
        obj.keyframe_insert(data_path=field, frame=frame)


def actor(parent, source):
    """Reutilizar la cabeza esculpida de Karlo con expresión silenciosa (sonrisa, respiración, ojos y cejas)."""
    with bpy.data.libraries.load(str(MODEL), link=False) as (available, target):
        target.collections = [c for c in available.collections if c.startswith(("03  ·", "04  ·"))]
    if len(target.collections) != 2:
        raise ValueError("Faltan la cara y el pasador de Karlo.")
    anchor = add("Cabeza · de Z vertical a Y vertical", None, parent)
    anchor.rotation_euler.x = -math.pi/2
    anchor.scale = (.37, .37, .37)
    objects = []
    for collection in target.collections:
        bpy.context.scene.collection.children.link(collection)
        objects.extend(collection.objects)
    for obj in objects:
        obj.animation_data_clear()
        if obj.parent and obj.parent.name.startswith("Eje | Cabeza"):
            obj.parent = anchor
        if obj.type == 'MESH' and obj.data.shape_keys:
            obj.data.shape_keys.animation_data_clear()
    mouth = next(n for n in source if n.get('facial') == 'mouth')
    smile_level = float(mouth.get("smile", 0.05))
    for obj in objects:
        if obj.type == 'MESH' and obj.data.shape_keys:
            keys = obj.data.shape_keys.key_blocks
            widths = [p[2][0] for p in mouth["poses"]]
            heights = [p[2][1] for p in mouth["poses"]]
            animate(keys["Abrir"], "value", (min(1, max(0, (h-.018)/.049)) for h in heights))
            animate(keys["Redondear"], "value", (max(0, (.132-w)/.04) for w in widths))
            keys["Sonreír"].value = min(1.0, max(0.0, smile_level))
        elif obj.name.startswith(("Parpadeo.", "Mirada.", "Ceja.")):
            role = "brow" if obj.name.startswith("Ceja.") else "eye"
            side = obj.parent.location.x if obj.name.startswith("Mirada.") else obj.location.x
            n = next(n for n in source if n.get("facial") == role and n["pos"][0]*side > 0)
            if obj.name.startswith("Parpadeo."):
                animate(obj, "scale", ((1, 1, p[2][1]) for p in n["poses"]))
            else:
                x, y, z = obj.location
                animate(obj, "location", ((x + (p[0][0]-n["pos"][0])/.37, y,
                                           z + (p[0][1]-n["pos"][1])/.37) for p in n["poses"]))


def build(data):
    meshes, materials = {}, {}
    used_sculpted_karlo = False
    for name, (vertices, normals, indices) in data["meshes"].items():
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(triplets(vertices), [], triplets(indices))
        mesh.polygons.foreach_set("use_smooth", [True]*len(mesh.polygons))
        mesh.normals_split_custom_set_from_vertices(triplets(normals))
        mesh.materials.append(None)
        meshes[name] = mesh

    def piece(node, parent, use_sculpt=False):
        nonlocal used_sculpted_karlo
        shape = node.get("shape")
        children = node["children"]
        face = use_sculpt and not used_sculpted_karlo and {"mouth", "eye", "brow"} <= {p.get("facial") for p in children}
        obj = add(node.get("character") or node.get("proof") or shape or "Grupo", meshes.get(shape), parent)
        if shape:
            tone, finish = node["color"], node.get("material", "paint")
            key = (tone, finish)
            if key not in materials:
                mat = bpy.data.materials.new(f"{finish} {tone}")
                mat.diffuse_color = (*linear(tone), 1)
                mat.metallic = .84 if finish == "metal" else .03
                mat.roughness = {"metal": .24, "water": .18, "glass": .16, "wood": .68,
                                 "ceramic": .20, "cloth": .88, "stone": .8}.get(finish, .43)
                materials[key] = mat
            slot = obj.material_slots[0]
            slot.link = "OBJECT"
            slot.material = materials[key]
        obj.rotation_mode = "ZYX"
        animate(obj, "location", (p[0] for p in node["poses"]))
        animate(obj, "rotation_euler", (tuple(map(math.radians, p[1])) for p in node["poses"]))
        animate(obj, "scale", (p[2] for p in node["poses"]))
        if face:
            used_sculpted_karlo = True
            actor(obj, children)
        else:
            child_sculpt = use_sculpt or (node.get("character") == "Karlo" and node.get("sculpted_head", True))
            for child in children:
                piece(child, obj, child_sculpt)

    root = add("Escenario", None)
    root.rotation_euler.x = math.pi/2
    for node in data["nodes"]:
        piece(node, root)
    cam = bpy.data.cameras.new("Óptica")
    cam.sensor_fit = "VERTICAL"
    cam.sensor_height, cam.clip_start, cam.clip_end = 36, .1, 2000
    lens = add("Cámara", cam, root)
    lens.rotation_mode = 'QUATERNION'
    frames = data["track"]
    animate(lens, "location", (f["eye"] for f in frames))
    animate(lens, "rotation_quaternion", ((w, x, y, z) for x, y, z, w in (f["rotation"] for f in frames)))
    animate(cam, "lens", (f["focal"] for f in frames))
    for i, axis in enumerate(("shift_x", "shift_y")):
        animate(cam, axis, (f["shift"][i] for f in frames))
    return lens


def main(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    data = json.loads((folder / "scene.json").read_text())
    s = bpy.context.scene
    s.camera = build(data)
    s.world = bpy.data.worlds.new("Cielo")
    s.world.color = linear(data["sky"][0])
    s.view_settings.view_transform = 'Standard'
    light = data.get("lighting") or {}
    s.view_settings.exposure = math.log2(light.get("exposure", 1.04))
    s.render.engine = "BLENDER_WORKBENCH"
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1080, 1920, 100
    s.render.fps = 24
    s.frame_start, s.frame_end = 1, len(data["track"])
    s.display.render_aa = "FXAA"
    sh = s.display.shading
    sh.light, sh.color_type, sh.background_type = "STUDIO", "MATERIAL", "WORLD"
    sh.studio_light = 'paint.sl'
    sh.show_specular_highlight = True
    sh.show_shadows = True
    sh.shadow_intensity = .34
    sh.show_cavity, sh.cavity_type = True, "WORLD"
    sh.cavity_valley_factor, sh.cavity_ridge_factor = 1.15, .48
    s.display.matcap_ssao_samples = 6
    s.display.matcap_ssao_distance = .22
    s.render.image_settings.file_format = "FFMPEG"
    s.render.ffmpeg.format, s.render.ffmpeg.codec = "MPEG4", "H264"
    s.render.ffmpeg.constant_rate_factor = 'PERC_LOSSLESS'
    s.render.ffmpeg.audio_codec = 'NONE'
    s.render.ffmpeg.ffmpeg_preset = 'REALTIME'
    s.render.filepath = "//plano_"
    s.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"plano.blend"), compress=True)
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]).resolve())
