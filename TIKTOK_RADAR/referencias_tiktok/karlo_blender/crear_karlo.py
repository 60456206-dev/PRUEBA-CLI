"""Saludo de Karlo en un aerostato. Ejecutar en un proceso nuevo de Blender 4.5.
blender -b --factory-startup --python-exit-code 1 -P crear_karlo.py -- carpeta_destino
"""

import math
import random
import sys
import wave
from array import array
from contextlib import chdir
from itertools import pairwise
from math import cos, pi, sin
from math import radians as rad
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError("Se necesita un proceso de Blender en segundo plano con la escena inicial.")
out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(exist_ok=True, parents=True)
destino = out / "Karlo_entre_nubes.blend"
if destino.exists():
    raise FileExistsError(f"El proyecto ya existe en {destino}. Elige una carpeta nueva.")
voz = Path(__file__).resolve().parents[2] / "audio_assets/Karlo_presentacion_Puck_IT_B.wav"
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.name = "Karlo | Entre nubes"
s.render.engine = "CYCLES"
s.cycles.device = "CPU"
s.cycles.samples = 5
s.cycles.use_denoising = True
s.cycles.denoising_prefilter = "FAST"
s.cycles.denoising_quality = "FAST"
s.cycles.use_animated_seed = False
s.cycles.max_bounces = 2
s.cycles.diffuse_bounces = 1
s.cycles.glossy_bounces = 1
s.cycles.sample_clamp_indirect = 3.0
s.render.use_persistent_data = True
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 486, 864, 100
s.render.image_settings.file_format = "FFMPEG"
s.render.image_settings.color_mode = "RGB"
s.render.ffmpeg.format = "MPEG4"
s.render.ffmpeg.codec = "H264"
s.render.ffmpeg.constant_rate_factor = "PERC_LOSSLESS"
s.render.ffmpeg.audio_codec = "AAC"
s.render.ffmpeg.audio_bitrate = 192
s.render.ffmpeg.audio_mixrate = 48000
s.render.ffmpeg.audio_channels = "MONO"
s.render.filepath = "//renders/Entre_nubes_"
s.render.fps = 24
s.frame_start, s.frame_end = 1, 72
s.frame_preview_start, s.frame_preview_end = 1, 72
s.sync_mode = "AUDIO_SYNC"
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Medium High Contrast"
s.render.film_transparent = False
s.render.use_sequencer = True
s.world = bpy.data.worlds.new("Luz de cielo")
s.world.use_nodes = True
bc = s.world.node_tree.nodes.get("Background")
bc.inputs[0].default_value = (0.64, 0.81, 1, 1)
bc.inputs[1].default_value = 0.57
random.seed(17)


def collection(name):
    group = bpy.data.collections.new(name)
    s.collection.children.link(group)
    return group


control = collection("01  ·  Esqueleto y controles")
body = collection("02  ·  Traje de vuelo")
face = collection("03  ·  Cara y expresión")
hair = collection("04  ·  Pelo y pasador")
hands = collection("05  ·  Brazos y dedos")
basket = collection("06  ·  Barquilla y jarcia")
sky = collection("07  ·  Travesía")
studio = collection("08  ·  Cámara y luz")
group = control


def linear(hexcode):
    def f(x):
        a = int(x, 16) / 255
        return a / 12.92 if a <= 0.04045 else ((a + 0.055) / 1.055) ** 2.4

    return tuple(f(hexcode[i : i + 2]) for i in (0, 2, 4)) + (1.0,)


def paint(name, color, r=0.46, m=0, glow=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = linear(color)
    mat.use_nodes = True
    p = mat.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = mat.diffuse_color
    p.inputs["Roughness"].default_value = r
    p.inputs["Metallic"].default_value = m
    if glow:
        p.inputs["Emission Color"].default_value = mat.diffuse_color
        p.inputs["Emission Strength"].default_value = glow
    return mat


skin = paint("Piel | caramelo", "cb8054", 0.53)
ear = paint("Piel | interior de oreja", "af5537", 0.6)
freckle = paint("Pecas", "9e5037", 0.62)
espresso = paint("Mechón | café", "301e2b", 0.36)
cocoa = paint("Mechón | cacao", "462431", 0.37)
chestnut = paint("Mechón | reflejo cálido", "5b3035", 0.38)
turquoise = paint("Pasador | turquesa", "00edce", 0.25, 0.15, 0.16)
jade = paint("Pasador | filo", "008486", 0.29, 0.28)
sclera = paint("Marfil", "fff4da", 0.34)
ink = paint("Tinta", "1a1123", 0.3)
iris = paint("Avellana", "693521", 0.28)
black = paint("Pupila", "130f1b", 0.19)
reflection = paint("Brillo", "fff9e2", 0.18, 0, 1.4)
lip = paint("Sonrisa", "470f21", 0.67)
tongue = paint("Lengua", "ec5b63", 0.55)
coat = paint("Gabardina | petróleo", "096477", 0.54)
sleeve = paint("Gabardina | azul laguna", "0a8791", 0.47)
edge = paint("Pespunte | agua", "72dfcd", 0.51)
dark = paint("Cuero | medianoche", "182941", 0.44)
leather = paint("Canasta | cuero", "813123", 0.45)
whisky = paint("Arnés | coñac", "b85523", 0.52)
brass = paint("Latón satinado", "ffb847", 0.3, 0.67)
buckle = paint("Cobre", "a44919", 0.32, 0.56)
gold = paint("Sol", "ffc03e", 0.37, 0.05)
mango = paint("Bufanda | mandarina", "fc6811", 0.5)
vermilion = paint("Bufanda | sombra", "c63516", 0.52)
linen = paint("Cuerda", "f2c581", 0.68)
rope_shadow = paint("Soga", "b06532", 0.65)
wicker = [
    paint(f"Mimbre {j}", c, 0.59)
    for j, c in enumerate(["d48439", "e4983c", "a5542c", "c4722d", "f7ae50"])
]
cloud = paint("Nubes de algodón", "fff4d8", 0.9, 0, 0.24)
sail = paint("Globo | coral", "f44731", 0.58, 0, 0.16)
sail_blue = paint("Globo | azul", "1aa9b7", 0.55, 0, 0.2)
cream = paint("Globo | vainilla", "ffe3a0", 0.51, 0, 0.28)


def put(name, data=None, loc=(0, 0, 0), parent=None, rot=(0, 0, 0)):
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    if parent:
        obj.parent = parent
    obj.location = loc
    obj.rotation_euler = tuple(map(rad, rot))
    if data is None:
        obj.empty_display_type = "PLAIN_AXES"
        obj.empty_display_size = 0.078
    return obj


def mesh(name, verts, faces, p, mat, parent, rot=(0, 0, 0), smooth=False):
    geo = bpy.data.meshes.new(name)
    geo.from_pydata(verts, [], faces)
    geo.update()
    ob = put(name, geo, p, parent, rot)
    geo.materials.append(mat)
    if smooth:
        for f in geo.polygons:
            f.use_smooth = True
    return ob


def bevel(obj, r, segments=5):
    if r <= 0:
        return obj
    be = obj.modifiers.new("Cantos suaves", "BEVEL")
    be.segments = segments
    be.width = r
    be.harden_normals = True
    wn = obj.modifiers.new("Caras limpias", "WEIGHTED_NORMAL")
    wn.keep_sharp = True
    return obj


def box(name, p, d, mat, r=0.03, parent=None, rot=(0, 0, 0), seg=5):
    a, b, c = [v / 2 for v in d]
    vs = [
        (x * a, y * b, z * c)
        for x, y, z in [
            (-1, -1, -1),
            (1, -1, -1),
            (1, 1, -1),
            (-1, 1, -1),
            (-1, -1, 1),
            (1, -1, 1),
            (1, 1, 1),
            (-1, 1, 1),
        ]
    ]
    fs = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return bevel(mesh(name, vs, fs, p, mat, parent, rot, True), min(r, min(d) * 0.485), seg)


def ball(name, p, d, mat, parent=None, rot=(0, 0, 0), n=24):
    # El diámetro se indica en los tres ejes.
    rings = n // 2
    vs = [
        (
            d[0] / 2 * cos(pi * j / rings) * cos(2 * pi * i / n),
            d[1] / 2 * cos(pi * j / rings) * sin(2 * pi * i / n),
            d[2] / 2 * sin(pi * j / rings),
        )
        for j in range(-rings // 2 + 1, rings // 2)
        for i in range(n)
    ]
    fs = [
        (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
        for j in range(rings - 2)
        for i in range(n)
    ]
    h = len(vs)
    vs.extend([(0, 0, -d[2] / 2), (0, 0, d[2] / 2)])
    fs.extend((h, (i + 1) % n, i) for i in range(n))
    fs.extend((h + 1, h - n + i, h - n + (i + 1) % n) for i in range(n))
    return mesh(name, vs, fs, p, mat, parent, rot, True)


def line(name, pts, r, mat, parent=None, curved=False):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 12
    curve.bevel_depth = r
    curve.bevel_resolution = 3
    curve.use_fill_caps = True
    sp = curve.splines.new("BEZIER" if curved else "POLY")
    if curved:
        sp.bezier_points.add(len(pts) - 1)
        for a, p in zip(sp.bezier_points, pts):
            a.co = p
            a.handle_left_type = a.handle_right_type = "AUTO"
    else:
        sp.points.add(len(pts) - 1)
        for a, p in zip(sp.points, pts):
            a.co = (*p, 1)
    curve.materials.append(mat)
    return put(name, curve, parent=parent)


def disk(name, pt, r, depth, mat, parent, rot=(90, 0, 0), n=48):
    vs = [
        (r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), v * depth * 0.5)
        for v in (-1, 1)
        for i in range(n)
    ]
    fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [
        tuple(reversed(range(n))),
        tuple(range(n, n * 2)),
    ]
    return bevel(mesh(name, vs, fs, pt, mat, parent, rot, True), min(0.015, depth * 0.34, r * 0.12), 3)


def key(obj, fr, loc=None, rot=None, scale=None):
    for name, value in (("location", loc), ("rotation_euler", rot), ("scale", scale)):
        if value is None:
            continue
        setattr(obj, name, tuple(map(rad, value)) if name == "rotation_euler" else value)
        obj.keyframe_insert(name, frame=fr)


def mark(label, n):
    s.timeline_markers.new(label, frame=n)


mark("Ciao", 3)
mark("Amici", 13)
mark("Parpadeo", 34)
mark("Soy", 38)
mark("Karlo", 47)
mark("Sonrisa", 60)

# Los huesos gobiernan piezas rígidas con pivotes en las articulaciones.
rig_data = bpy.data.armatures.new("Esqueleto de Karlo")
rig = put("Karlo · pose", rig_data)
rig_data.display_type = "STICK"
rig.show_in_front = False
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
lengths = {}


def bone(name, p, L, parent=None):
    b = rig_data.edit_bones.new(name)
    b.head = p
    b.tail = Vector(p) + Vector((0, 0, L))
    lengths[name] = L
    if parent:
        b.parent = rig_data.edit_bones[parent]


bone("Pecho", (0.18, 0, 1.15), 1.10)
bone("Cabeza", (0.18, 0, 2.36), 1.3, "Pecho")
sides = ((-1, "D"), (1, "I"))
for side, k in sides:
    x = 0.18 + 0.62 * side
    bone("Brazo." + k, (x, 0, 2.035), 0.71, "Pecho")
    bone("Antebrazo." + k, (x, 0, 2.745), 0.61, "Brazo." + k)
    bone("Mano." + k, (x, 0, 3.355), 0.29, "Antebrazo." + k)
bpy.ops.object.mode_set(mode="OBJECT")
rig.select_set(False)
R = Matrix.Rotation(rad(90), 4, "X")


def tr(pos):
    return Matrix.Translation(Vector(pos))


def transform(pos, deg):
    return tr(pos) @ Euler(tuple(map(rad, deg))).to_matrix().to_4x4()


points = {}
for name, L in lengths.items():
    ob = put("Eje | " + name)
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = name
    ob.matrix_parent_inverse = (R @ tr((0, L, 0))).inverted()
    points[name] = ob
torso = points["Pecho"]
head = points["Cabeza"]
group = face
box("Cabeza | caramelo", (0, 0, 0.744), (1.61, 1.34, 1.47), skin, 0.32, head, seg=9)
box("Cuello", (0, 0.035, 0.055), (0.58, 0.59, 0.35), skin, 0.13, head)
box("Nariz", (0, -0.695, 0.614), (0.167, 0.155, 0.139), skin, 0.06, head)
gaze, eyes, brows = [], [], []
for a, k in sides:
    box("Oreja." + k, (a * 0.797, 0.018, 0.65), (0.25, 0.32, 0.39), skin, 0.115, head)
    ball("Oreja | rubor." + k, (a * 0.837, -0.127, 0.655), (0.119, 0.037, 0.20), ear, head)
    eye = put("Parpadeo." + k, loc=(a * 0.347, -0.671, 0.805), parent=head)
    eyes.append(eye)
    box("Ojo | borde." + k, (0, -0.005, 0.006), (0.376, 0.078, 0.404), ink, 0.038, eye)
    box("Ojo | marfil." + k, (0, -0.035, -0.005), (0.362, 0.076, 0.382), sclera, 0.037, eye)
    pupil = put("Mirada." + k, loc=(-a * 0.022, -0.075, 0), parent=eye)
    gaze.append(pupil)
    box("Iris | contorno." + k, (0, 0, 0), (0.257, 0.046, 0.312), ink, 0.022, pupil)
    box("Iris | miel." + k, (0, -0.017, -0.009), (0.231, 0.041, 0.274), iris, 0.020, pupil)
    box("Pupila." + k, (0, -0.039, 0.011), (0.19, 0.039, 0.237), black, 0.019, pupil)
    ball("Reflejo principal." + k, (-0.052, -0.064, 0.08), (0.094, 0.028, 0.096), reflection, pupil)
    ball("Reflejo pequeño." + k, (0.058, -0.058, -0.067), (0.041, 0.021, 0.04), reflection, pupil, n=16)
    brow = box("Ceja." + k, (a * 0.36, -0.688, 1.109), (0.354, 0.09, 0.079), espresso, 0.037, head)
    brows.append(brow)
    for j, (dx, z) in enumerate([(0.392, 0.531), (0.471, 0.501), (0.541, 0.555)]):
        ball(
            "Peca." + k,
            (a * dx, -0.67 + (j == 2) * 0.005, z),
            (0.041, 0.018, 0.024),
            freckle,
            head,
            n=12,
        )


# La sonrisa cambia de forma sin dejar que salgan los dientes ni la lengua.
def mouth_mesh(layer, op, rounding, smile):
    verts = []
    for i in range(33):
        u = i / 16 - 1
        x = u * (0.235 + 0.05 * smile - 0.113 * rounding)
        top = 0.37 + 0.071 * (1 - rounding) * u**2 + 0.034 * smile + 0.015 * op
        height = (0.034 + 0.158 * op + 0.055 * smile) * (0.078 + 0.922 * max(0, 1 - u * u) ** 0.64)
        bottom = top - height
        y = -0.679 - 0.004 * (layer != "Boca")
        if layer == "Dientes":
            bottom = top - height * 0.33 * min(1, 0.012 + smile * 1.22 + op * 0.9) * (
                1 - rounding * 0.95
            )
        elif layer == "Lengua":
            top = bottom + height * max(0, 0.32 - 0.84 * u * u) * op
        verts.extend([(x, y, bottom), (x, y, top)])
    return verts


morph = []
for name, c in [("Boca", lip), ("Dientes", sclera), ("Lengua", tongue)]:
    obj = mesh(
        name,
        mouth_mesh(name, 0, 0, 0),
        [(i * 2, i * 2 + 2, i * 2 + 3, i * 2 + 1) for i in range(32)],
        (0, 0, 0),
        c,
        head,
    )
    obj.shape_key_add(name="Reposo")
    for idx, keyname in enumerate(["Abrir", "Redondear", "Sonreír"]):
        block = obj.shape_key_add(name=keyname)
        values = [0.0, 0.0, 0.0]
        values[idx] = 1.0
        for pt, v in zip(block.data, mouth_mesh(name, *values)):
            pt.co = v
        morph.append((block, idx))
group = hair
box("Pelo | nuca", (0, 0.371, 1.02), (1.72, 0.84, 1.20), espresso, 0.253, head)
box("Pelo | coronilla", (0, 0.003, 1.442), (1.755, 1.477, 0.59), espresso, 0.191, head)
for a, k in sides:
    box(
        "Patilla." + k,
        (a * 0.767, -0.083, 1.075),
        (0.202, 1.07, 0.583),
        espresso,
        0.087,
        head,
        (0, a * -5, 0),
    )
    box(
        "Mechón lateral." + k,
        (a * 0.79, 0.021, 1.394),
        (0.241, 1.36, 0.452),
        cocoa,
        0.115,
        head,
        (6, a * 7, 0),
    )
# Flequillo asimétrico de volúmenes escalonados.
for j, (x, y, z, w, h, theta, c) in enumerate(
    [
        (-0.701, -0.435, 1.321, 0.273, 0.42, 11, espresso),
        (-0.525, -0.534, 1.448, 0.337, 0.471, -15, cocoa),
        (-0.277, -0.534, 1.553, 0.459, 0.392, -12, chestnut),
        (-0.085, -0.542, 1.545, 0.386, 0.392, -6, cocoa),
        (0.175, -0.501, 1.537, 0.427, 0.42, 11, espresso),
        (0.505, -0.421, 1.462, 0.491, 0.393, 6, cocoa),
        (0.724, -0.294, 1.332, 0.27, 0.46, -4, espresso),
    ]
):
    box(f"Flequillo {j:02}", (x, y, z), (w, 0.59, h), c, 0.081, head, (4, theta, 0))
box("Tupé | ola", (-0.151, -0.18, 1.731), (0.97, 0.898, 0.317), cocoa, 0.12, head, (6, 9, 0))
box("Tupé | punta", (-0.414, -0.197, 1.823), (0.491, 0.658, 0.236), chestnut, 0.083, head, (12, 18, 2))
clip = put("Pasador de dos bloques", loc=(0.507, -0.773, 1.385), parent=head, rot=(0, -14, 0))
for x, z, w, h in [(0, 0, 0.383, 0.122), (0.122, 0.101, 0.134, 0.137)]:
    box("Pasador | canto", (x, 0, z), (w + 0.023, 0.077, h + 0.017), jade, 0.021, clip)
    box("Pasador | esmalte", (x, -0.043, z), (w, 0.069, h), turquoise, 0.018, clip)
box("Pasador | brillo", (-0.093, -0.08, 0.024), (0.117, 0.01, 0.016), reflection, 0.004, clip)

group = body
box("Cazadora", (0, 0, 0.469), (1.174, 0.815, 1.41), coat, 0.188, torso)
box("Cierre | cinta", (0, -0.415, 0.44), (0.081, 0.042, 1.067), dark, 0.019, torso)
box("Cierre | dientes", (0, -0.448, 0.383), (0.022, 0.019, 0.926), brass, 0.007, torso)
box("Cierre | tirador", (0, -0.478, 0.737), (0.08, 0.036, 0.18), brass, 0.016, torso, (0, 9, 0))
for a, k in sides:
    box(
        "Tirante." + k,
        (a * 0.451, -0.395, 0.559),
        (0.146, 0.088, 1.29),
        whisky,
        0.035,
        torso,
        (0, a * 6, 0),
    )
    box(
        "Hebilla." + k,
        (a * 0.451, -0.454, 0.563),
        (0.199, 0.055, 0.216),
        brass,
        0.024,
        torso,
        (0, a * 6, 0),
    )
    box(
        "Hebilla interior." + k,
        (a * 0.451, -0.493, 0.558),
        (0.119, 0.044, 0.118),
        leather,
        0.015,
        torso,
        (0, a * 6, 0),
    )
    for z in (0.289, 0.85):
        disk("Remache." + k, (a * (0.45 + 0.10 * (z - 0.55)), -0.451, z), 0.028, 0.025, brass, torso)
# Rosa de los vientos esmaltada.
disk("Insignia | borde", (0.233, -0.431, 0.656), 0.144, 0.04, brass, torso)
disk("Insignia | esmalte", (0.233, -0.454, 0.656), 0.119, 0.026, dark, torso)
for j in range(4):
    a = j * pi / 2 + 0.22
    mesh(
        "Estrella",
        [
            (0, 0, 0),
            (0.04 * cos(a), 0, -0.04 * sin(a)),
            (0.108 * sin(a), 0, 0.108 * cos(a)),
            (-0.04 * cos(a), 0, 0.04 * sin(a)),
        ],
        [(0, 1, 2, 3)],
        (0.233, -0.474, 0.656),
        gold if j % 2 == 0 else turquoise,
        torso,
    )
disk("Insignia | centro", (0.233, -0.478, 0.656), 0.024, 0.018, sclera, torso)
box(
    "Pañuelo | vuelta baja",
    (0, -0.011, 1.06),
    (1.274, 1.014, 0.293),
    vermilion,
    0.121,
    torso,
    (0, -5, 0),
)
box("Pañuelo | cuello", (0.002, -0.064, 1.139), (1.322, 1.029, 0.251), mango, 0.121, torso, (-2, 4, 0))
box(
    "Pañuelo | nudo", (-0.415, -0.495, 1.053), (0.355, 0.333, 0.359), mango, 0.094, torso, (-20, -24, 13)
)
box("Pañuelo | punta", (-0.262, -0.497, 0.902), (0.354, 0.15, 0.291), mango, 0.058, torso, (-19, -28, 8))
tail = put("Pañuelo | viento", loc=(0.485, 0.204, 1.071), parent=torso)
box("Pañuelo | vuelo", (0.42, 0, 0), (0.998, 0.137, 0.288), mango, 0.047, tail, (0, -9, 0))
box("Pañuelo | franja", (0.759, -0.006, 0.054), (0.074, 0.145, 0.291), gold, 0.025, tail, (0, -9, 0))
group = hands
fingers = {}
for side, k in sides:
    upper, fore, hand = [points[n + "." + k] for n in ("Brazo", "Antebrazo", "Mano")]
    box("Manga." + k, (0, 0, 0.314), (0.396, 0.402, 0.839), sleeve, 0.15, upper)
    box("Refuerzo." + k, (0, 0, 0.652), (0.351, 0.36, 0.301), coat, 0.115, upper)
    box("Chaqueta." + k, (0, 0, 0.277), (0.375, 0.381, 0.678), sleeve, 0.109, fore)
    box("Puño." + k, (0, 0, 0.521), (0.368, 0.378, 0.162), dark, 0.057, fore)
    box("Puño | orilla." + k, (0, 0, 0.459), (0.373, 0.387, 0.052), edge, 0.025, fore)
    box("Palma." + k, (0, 0, 0.118), (0.408, 0.224, 0.335), skin, 0.087, hand)
    for n, x in enumerate([-0.151, -0.049, 0.053, 0.155]):
        q = 0.184 + [0.005, 0.078, 0.095, 0.049][n]
        finger = put(f"Dedo {n}.{k}", loc=(-side * x, 0.0, 0.243), parent=hand)
        fingers[k, n] = finger
        box(f"Dedo {n} | falange.{k}", (0, 0, 0.32 * q), (0.105, 0.151, q * 0.99), skin, 0.049, finger)
        end = put(f"Doblez {n}.{k}", loc=(0, 0, 0.68 * q), parent=finger)
        fingers[k, n + 4] = end
        box(f"Dedo {n} | yema.{k}", (0, 0, 0.204 * q), (0.102, 0.137, q * 0.754), skin, 0.049, end)
    thumb = put("Pulgar." + k, loc=(-side * 0.138, -0.027, 0.078), parent=hand)
    fingers[k, 8] = thumb
    box("Pulgar | base." + k, (0, -0.011, 0.068), (0.165, 0.174, 0.238), skin, 0.073, thumb)
    box(
        "Pulgar | yema." + k,
        (side * 0.009, -0.028, 0.184),
        (0.134, 0.153, 0.189),
        skin,
        0.061,
        thumb,
        (18, side * 16, 0),
    )


def interp(f, keys):
    if f <= keys[0][0]:
        return keys[0][1:]
    for a, b in pairwise(keys):
        if f <= b[0]:
            u = (f - a[0]) / (b[0] - a[0])
            u = u * u * (3 - 2 * u)
            return tuple(x + (y - x) * u for x, y in zip(a[1:], b[1:]))
    return keys[-1][1:]


def scalar(f, *keys):
    return interp(f, keys)[0]


# Claves de voz sobre la toma exacta de Puck. El nivel de cada ventana modula la apertura.
with wave.open(str(voz)) as wav:
    assert (wav.getnchannels(), wav.getframerate(), wav.getsampwidth()) == (1, 48000, 2)
    pcm = array("h", wav.readframes(wav.getnframes()))
assert len(pcm) == 130560
visemes = [
    (1, 0, 0, 0.46),
    (2, 0.08, 0.1, 0.46),
    (4, 0.35, 0.43, 0.22),
    (6, 0.92, 0.05, 0.22),
    (8, 0.77, 0.64, 0.02),
    (11, 0.74, 0.78, 0.02),
    (14, 0.98, 0.01, 0.14),
    (17, 0.55, 0, 0.12),
    (19, 0, 0, 0),
    (20, 0.06, 0.02, 0.08),
    (22, 0.46, 0, 0.4),
    (25, 0.17, 0.46, 0.16),
    (27, 0.38, 0, 0.53),
    (30, 0.24, 0.02, 0.49),
    (32, 0, 0, 0.30),
    (36, 0, 0, 0.36),
    (38, 0.26, 0.17, 0.21),
    (41, 0.77, 0.87, 0.05),
    (43, 0.4, 0.3, 0.15),
    (45, 0.08, 0, 0.16),
    (47, 0.13, 0.01, 0.25),
    (49, 0.97, 0.02, 0.22),
    (52, 0.79, 0.05, 0.22),
    (54, 0.39, 0.10, 0.17),
    (56, 0.54, 0.72, 0.04),
    (58, 0.48, 0.62, 0.20),
    (60, 0.13, 0.1, 0.67),
    (64, 0, 0, 1),
    (72, 0, 0, 0.90),
]
wave_keys = [
    (1, -1.018, -0.44, 2.14, 21, -33, -14, 0.46),
    (7, -1.104, -0.54, 2.666, 2, 3, -8, 0.05),
    (11, -1.119, -0.54, 2.718, -2, 15, 5, 0.01),
    (17, -1.157, -0.55, 2.616, 8, -18, -11, 0.08),
    (23, -1.119, -0.54, 2.71, 1, 14, 4, 0.04),
    (30, -1.139, -0.55, 2.592, 6, -15, -8, 0.08),
    (35, -1.087, -0.608, 2.542, 4, 6, -4, 0.11),
    (40, -0.985, -0.747, 2.109, 34, 6, -5, 0.23),
    (46, -0.727, -0.805, 1.54, 68, 1, 6, 0.49),
    (51, -0.598, -0.799, 1.326, 88, 0, 3, 1),
    (54, -0.604, -0.799, 1.351, 86, 0, 3, 0.96),
    (58, -0.604, -0.799, 1.326, 88, 0, 3, 1),
]
pose_keys = [
    (1, -3, -7, 9, 0, 0.0),
    (9, 1, 3, 1, 0.052, 0.04),
    (17, 2, 1, -2, 0.026, 0.02),
    (24, -2, -3, 1, 0.042, 0.015),
    (33, 4, 3, 0, -0.03, -0.021),
    (41, -3, 3, -4, 0.019, -0.03),
    (47, -2, 0, -3, 0.03, -0.025),
    (52, 6, -1, -1, -0.051, -0.063),
    (58, 1, -3, 1, 0.003, -0.05),
    (65, -3, -5, 2, 0.027, -0.019),
    (72, -1, -3, 1, 0.003, 0),
]


def limb(p, q):
    return tr(p) @ Vector((0, 0, 1)).rotation_difference((q - p).normalized()).to_matrix().to_4x4()


def solve(shoulder, wrist, side):
    v = wrist - shoulder
    dist = v.length
    assert 0.13 < dist < 1.32, dist
    forward = v.normalized()
    length = (0.71**2 - 0.61**2 + dist**2) / (2 * dist)
    pole = Vector((side, 0.26, -0.63))
    ortho = (pole - pole.dot(forward) * forward).normalized()
    return shoulder + forward * length + ortho * math.sqrt(0.71**2 - length**2)


def rig_keys(fr, values):
    for name, matrix in values.items():
        b = rig.pose.bones[name]
        local = b.bone.matrix_local
        if b.parent is not None:
            local = values[b.parent.name] @ R @ b.parent.bone.matrix_local.inverted() @ local
        m = local.inverted() @ matrix @ R
        q = m.to_quaternion()
        if q.dot(b.rotation_quaternion) < 0:
            q.negate()
        b.location = m.to_translation()
        b.rotation_quaternion = q
        b.keyframe_insert("location", frame=fr, group=name)
        b.keyframe_insert("rotation_quaternion", frame=fr, group=name)


for fr in range(1, 73):
    pitch, roll, pan, bob, lean = interp(fr, pose_keys)
    twist = scalar(fr, (1, 5), (11, -4), (20, 1), (33, -3), (50, 2), (72, 0))
    chest = transform(
        (0.177 + 0.039 * sin(fr * 0.145), lean, 1.15 + bob), (1.2 + 0.035 * fr, 0.18 * roll, twist)
    )
    top = chest @ tr((0, 0, 1.21))
    skull = transform(top.to_translation(), (pitch + 2, roll, pan))
    pose = {"Pecho": chest, "Cabeza": skull}
    for side, k in sides:
        if side == -1:
            wx, wy, wz, px, py, pz, curl = interp(fr, wave_keys)
        else:
            wx, wy, wz, px, py, pz, curl = (0.899, -0.799, 1.326, 88, 0, -4, 1)
        shoulder = chest @ Vector((side * 0.62, 0, 0.885))
        wrist = Vector((wx, wy, wz))
        elbow = solve(shoulder, wrist, side)
        pose["Brazo." + k] = limb(shoulder, elbow)
        pose["Antebrazo." + k] = limb(elbow, wrist)
        pose["Mano." + k] = transform(wrist, (px, py, pz))
        for j in range(4):
            tx = (j - 1.5) * 9 * (1 - curl) - 2 + sin(fr * 0.33 + j * 0.5) * 1.46 * (1 - curl)
            key(fingers[k, j], fr, rot=(5 + curl * 43, -side * tx, 0))
            key(fingers[k, j + 4], fr, rot=(7 + curl * 39, 0, 0))
        key(fingers[k, 8], fr, rot=(17 + 65 * curl, -side * (52 + curl * 9), 0))
    rig_keys(fr, pose)
    key(
        tail,
        fr,
        rot=(8 * sin(0.15 * fr), -6 + 11 * sin(0.214 * fr) + 6 * cos(0.38 * fr), 5 + 6 * cos(0.2 * fr)),
    )
    opening, rounding, smile = interp(fr, visemes)
    block = pcm[(fr - 1) * 2000 : fr * 2000]
    energy = (sum(x * x for x in block) / max(1, len(block))) ** 0.5 / 32768
    opening *= 0.73 + 0.27 * min(1.0, energy / 0.072)
    for m, idx in morph:
        m.value = (opening, rounding, smile)[idx]
        m.keyframe_insert("value", frame=fr)
    blink = scalar(
        fr, (1, 1), (31, 1), (34, 0.054), (35, 0.085), (37, 1), (51, 0.90), (55, 1), (66, 0.92), (72, 1)
    )
    look = scalar(fr, (1, -0.024), (6, 0.0), (29, 0.006), (35, 0.009), (41, 0), (72, -0.003))
    arch = scalar(
        fr,
        (1, 0.004),
        (8, 0.045),
        (16, 0.02),
        (25, 0.044),
        (34, -0.014),
        (40, 0.014),
        (49, 0.042),
        (53, -0.012),
        (63, 0.039),
        (72, 0.011),
    )
    for j, (side, k) in enumerate(sides):
        key(eyes[j], fr, scale=(1, 1, blink))
        key(gaze[j], fr, loc=(-side * 0.022 + look, -0.075, 0.003 + pitch * 0.0017))
        key(
            brows[j],
            fr,
            loc=(side * 0.36, -0.689, 1.099 + arch + side * 0.01 * sin(fr * 0.21)),
            rot=(0, side * (3.8 + roll * 0.58), 0),
        )

group = basket
# Cesta tejida, con pasamanos acolchado y refuerzos de cuero.
box("Barquilla | fondo", (0, -0.89, 0.279), (3.82, 0.258, 1.61), leather, 0.083)
for j in range(14):
    z = 1.035 - j * 0.116
    for i in range(-5, 5):
        x = i * 0.439 + (-0.0 if j % 2 == 0 else 0.222)
        box("Junco", (x, -1.022, z), (0.434, 0.085, 0.115), wicker[(3 * i + 2 * j) % 5], 0.026, seg=2)
for a in (-1, 1):
    x = a * 1.108
    box("Faja", (x, -1.061, 0.299), (0.202, 0.105, 1.57), leather, 0.033)
    for z in (0.929, 0.806, 0.13):
        disk("Remache del cesto", (x, -1.134, z), 0.038, 0.039, brass, None)
    # Las sogas se abren hacia fuera dejando sitio para el gesto.
    for strand in range(3):
        pts = []
        for j in range(148):
            phase = 2 * pi * strand / 3 + j * 0.61
            pts.append(
                (
                    a * (1.415 + 0.00297 * j) + 0.026 * cos(phase),
                    -0.142 + 0.026 * sin(phase),
                    0.89 + 0.046 * j,
                )
            )
        line("Soga trenzada", pts, 0.031, linen if strand != 1 else rope_shadow)
    disk("Anclaje", (a * 1.448, -0.142, 1.43), 0.102, 0.316, buckle, None, (0, 0, 0))
    for dz in (-0.13, 0.13):
        disk("Abrazadera", (a * 1.448, -0.142, 1.43 + dz), 0.113, 0.059, brass, None, (0, 0, 0))
    box("Esquina de barquilla", (a * 1.495, 0.15, 0.503), (0.205, 2.43, 1.364), whisky, 0.09)
    box("Cuero lateral", (a * 1.481, 0.169, 1.131), (0.258, 2.383, 0.25), leather, 0.116)
box("Barandilla | cuero acolchado", (0, -1.011, 1.135), (3.545, 0.244, 0.24), leather, 0.105)
line("Vivo del cuero", [(-1.62, -1.131, 1.106), (1.62, -1.131, 1.106)], 0.009, whisky)
for a in (-1, 1):
    for x in (1.245, 1.314):
        box("Latón del pasamanos", (x * a, -1.011, 1.135), (0.049, 0.261, 0.261), brass, 0.023)
# Insignia grande a juego con el traje.
disk("Rosa | montura", (0, -1.084, 0.448), 0.43, 0.087, leather, None)
disk("Rosa | aro", (0, -1.132, 0.448), 0.38, 0.07, brass, None)
disk("Rosa | esfera", (0, -1.176, 0.448), 0.331, 0.05, dark, None)
for j in range(16):
    a = 2 * pi * j / 16
    box(
        "Marca de brújula",
        (0.297 * sin(a), -1.206, 0.448 + 0.297 * cos(a)),
        (0.013, 0.014, 0.039),
        cream,
        0.006,
        rot=(0, 360 * j / 16, 0),
    )
for j in range(8):
    a = j * pi / 4 + 0.17
    r = 0.295 if j % 2 == 0 else 0.178
    for x, c in [(-0.067, turquoise if j % 2 == 0 else brass), (0.067, jade if j % 2 == 0 else gold)]:
        mesh(
            "Rosa | aguja",
            [(0, -0.022, 0), (x * cos(a), 0, -x * sin(a)), (r * sin(a), 0, r * cos(a))],
            [(0, 1, 2)],
            (0, -1.217, 0.448),
            c,
            None,
        )
disk("Rosa | centro", (0, -1.247, 0.448), 0.062, 0.042, brass, None)
group = sky
# Cielo con horizonte de albaricoque y cúpula azul.
backdrop = bpy.data.materials.new("Estratosfera")
backdrop.use_nodes = True
t = backdrop.node_tree
t.nodes.clear()
tex = t.nodes.new("ShaderNodeTexCoord")
split = t.nodes.new("ShaderNodeSeparateXYZ")
ramp = t.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
ramp.color_ramp.elements[0].color = linear("ffb571")
for pos, c in [
    (0.285, "ffcb7c"),
    (0.41, "ffe1b9"),
    (0.50, "9ce0f6"),
    (0.647, "3289cd"),
    (0.815, "1a5aaf"),
    (1, "182d71"),
]:
    elem = ramp.color_ramp.elements.new(pos)
    elem.color = linear(c)
ramp.color_ramp.interpolation = "EASE"
em = t.nodes.new("ShaderNodeEmission")
em.inputs[1].default_value = 1.42
output = t.nodes.new("ShaderNodeOutputMaterial")
for a, b in [
    (tex.outputs["Generated"], split.inputs[0]),
    (split.outputs[2], ramp.inputs[0]),
    (ramp.outputs[0], em.inputs[0]),
    (em.outputs[0], output.inputs[0]),
]:
    t.links.new(a, b)


def distant(obj):
    obj.visible_diffuse = False
    obj.visible_glossy = False
    obj.visible_shadow = False
    return obj


distant(
    mesh(
        "Cielo",
        [(-28, 0, -19), (28, 0, -19), (28, 0, 19), (-28, 0, 19)],
        [(0, 1, 2, 3)],
        (0, 29, 1.09),
        backdrop,
        None,
    )
)
for j in range(17):
    x = random.uniform(-10, 10)
    y = random.uniform(6, 19)
    z = random.uniform(-2.6, 1.27)
    radius = random.uniform(1.6, 3.18)
    for dx, dz, sc in [(0, 0.18, 1), (0.39, 0, 0.65), (-0.41, -0.021, 0.68), (0, -0.16, 1.1)]:
        ball(
            "Cúmulo",
            (x + dx * radius, y, z + radius * dz),
            (radius * sc * 1.47, radius * sc, radius * sc * 0.944),
            cloud,
        )
for j in range(6):
    x, y, z = (
        (-4.1, 12, 4.5),
        (5.1, 12, 3.6),
        (-2.9, 10, 2.82),
        (1.6, 17, 2.64),
        (-3.15, 14, 7.21),
        (3.8, 13, 8.47),
    )[j]
    for a in range(3):
        ball("Cirro", (x + 0.5 * a, y, z + 0.08 * sin(a * 3)), (1.85, 0.555, 0.14 + 0.124 * a), cloud)


# Los gajos del otro globo son malla curva, con la cesta suspendida debajo.
def balloon(index, x, y, z, r, main, dx, dz):
    node = put("Aerostato " + str(index), loc=(x, y, z))
    lobes = 12
    count = lobes * 6
    rings = [
        (0.045, 0.99),
        (0.195, 0.981),
        (0.45, 0.902),
        (0.72, 0.733),
        (0.91, 0.49),
        (0.992, 0.212),
        (1, -0.015),
        (0.95, -0.294),
        (0.82, -0.588),
        (0.61, -0.882),
        (0.344, -1.217),
        (0.22, -1.42),
    ]
    vs = []
    fs = []
    for j, (width, h) in enumerate(rings):
        for i in range(count):
            theta = 2 * pi * i / count
            radius = width * (1 - 0.023 * cos(lobes * theta))
            vs.append((radius * cos(theta), radius * sin(theta), h))
            if j > 0:
                n = i + j * count
                right = (i + 1) % count + j * count
                fs.append((n, right, right - count, n - count))
    air = mesh("Envolvente", vs, fs, (0, 0, 0), main, node, smooth=True)
    air.data.materials.append(cream)
    air.data.materials.append(gold)
    for j, f in enumerate(air.data.polygons):
        f.material_index = 2 if j // count in (9, 10) else ((j % count) // 6) % 2
    disk("Corona", (0, 0, 0.984), 0.135, 0.039, main, node, (0, 0, 0))
    disk("Boca del globo", (0, 0, -1.41), 0.22, 0.09, main, node, (0, 0, 0))
    for a in (-1, 1):
        for b in (-1, 1):
            line(
                "Viento",
                [(0.155 * a, 0.137 * b, -1.42), (0.121 * a, 0.093 * b, -1.79)],
                0.013,
                whisky,
                node,
            )
    box("Cesto suspendido", (0, 0, -1.897), (0.37, 0.295, 0.285), whisky, 0.045, node)
    box("Ribete", (0, 0, -1.788), (0.391, 0.322, 0.07), gold, 0.028, node)
    key(node, 1, (x, y, z), (0, -3, index * 11), (r, r, r))
    key(node, 72, (x + dx, y, z + dz), (0, 3, index * 11 + 13))


balloon(1, -1.42, 6.1, 5.882, 0.75, sail, -0.22, 0.398)
balloon(2, 2.445, 9.31, 5.11, 0.49, sail_blue, -0.333, 0.266)
balloon(3, 1.343, 12, 7.49, 0.325, sail, -0.34, 0.09)
group = studio


def area(name, p, power, size, color, target=(0.13, -0.15, 2.4)):
    light = bpy.data.lights.new(name, "AREA")
    light.energy = power
    light.color = linear(color)[:3]
    light.shape = "DISK"
    light.size = size
    ob = put(name, light, p)
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()


area("Ventana | sol", (-4.7, -4.86, 7.41), 866, 4.68, "ffdeb4")
area("Nube | relleno", (3.89, -4.28, 4.01), 402, 4.13, "d5eeff")
area("Borde | amanecer", (2.88, 2.194, 6.063), 1230, 3.4, "ffbb69")
sun = bpy.data.lights.new("Sol de altura", "SUN")
sun.energy = 1.34
sun.angle = 0.21
sun.color = linear("ffdeb0")[:3]
put("Sol de altura", sun, rot=(21, -31, -20))

cam_data = bpy.data.cameras.new("Cámara vertical")
cam = put("Cámara | flotación", cam_data)
s.camera = cam
cam_data.sensor_fit = "VERTICAL"
cam_data.sensor_height = 36
cam_data.lens = 55
cam_data.dof.use_dof = True
cam_data.dof.aperture_fstop = 1.05
cam_data.dof.aperture_blades = 7
cam_data.passepartout_alpha = 0.96
for fr in (1, 17, 30, 46, 60, 72):
    u = (fr - 1) / 71
    ease = u * u * (3 - 2 * u)
    cam.location = (-0.476 + 0.744 * ease, -9.92 + 0.856 * ease, 2.89 + 0.095 * sin(2 * pi * u))
    look = Vector((-0.022 + 0.141 * ease, 0, 2.45 + 0.12 * ease + 0.022 * sin(u * 2 * pi)))
    cam.rotation_euler = (look - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.dof.focus_distance = (Vector((0.18, -0.603, 3.145)) - cam.location).length
    cam.keyframe_insert("location", frame=fr)
    cam.keyframe_insert("rotation_euler", frame=fr)
    cam_data.dof.keyframe_insert("focus_distance", frame=fr)

s.sequence_editor_create()
# Conservar la tira y su fichero incrustado al trasladar el proyecto entre equipos.
with chdir(voz.parent):
    strip = s.sequence_editor.strips.new_sound("Ciao, amici! Soy Karlo. | Puck B", voz.name, 1, 1)
    bpy.ops.file.pack_all()
assert strip.sound.packed_file and strip.sound.packed_file.size == voz.stat().st_size
strip.sound.filepath = "//" + voz.name
for screen in bpy.data.screens:
    if screen.name != "Layout":
        continue
    for area in screen.areas:
        if area.type == "VIEW_3D":
            sp = area.spaces.active
            sp.region_3d.view_perspective = "CAMERA"
            sp.region_3d.view_camera_zoom = -2.0
            sp.overlay.show_overlays = False
            sp.shading.color_type = "MATERIAL"
            sp.shading.light = "STUDIO"
            sp.shading.show_cavity = True
s.frame_set(1)
bpy.context.view_layer.update()
s["Locución"] = "Ciao, amici! Soy Karlo. | Puck B"
s["Prueba"] = "Actuación de personaje. El audio está dentro del archivo."
s["Formato"] = "9:16 · 24 fps · 72 fotogramas"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(destino), compress=True, relative_remap=False)
