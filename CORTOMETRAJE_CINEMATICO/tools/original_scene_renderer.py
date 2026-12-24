"""Render declarative, animated miniatures in a headless OpenGL context."""

import json
import math
import subprocess
from functools import lru_cache
from pathlib import Path

import moderngl
import numpy as np
from PIL import Image

VERTEX = """
#version 330
in vec3 vertex;
in vec3 normal;
uniform mat4 model, camera, light;
out vec3 world, n, local;
out vec4 shadow;
void main(){
    vec4 p=model*vec4(vertex,1);
    world=p.xyz; local=vertex; n=mat3(transpose(inverse(model)))*normal;
    shadow=light*p; gl_Position=camera*p;
}
"""
FRAGMENT = """
#version 330
in vec3 world, n, local;
in vec4 shadow;
uniform vec3 pigment, eye;
uniform vec3 keyColor, fillColor, rimColor;
uniform float exposure;
uniform int finish;
uniform sampler2DShadow depthMap;
out vec4 pixel;
void main(){
    vec3 N=normalize(n), L=normalize(vec3(-4,8,5)), V=normalize(eye-world);
    vec3 uv=shadow.xyz/shadow.w*.5+.5;
    float lit=0.;
    for(int i=-1;i<=1;i++) for(int j=-1;j<=1;j++)
        lit+=texture(depthMap,vec3(uv.xy+vec2(i,j)/1024.,uv.z-.002))/9.;
    if(any(lessThan(uv,vec3(0))) || any(greaterThan(uv,vec3(1)))) lit=1.;
    vec3 base=pow(pigment,vec3(2.2));
    float diffuse=max(dot(N,L),0.);
    float edge=pow(1.-max(dot(N,V),0.),3.);
    float spec=pow(max(dot(N,normalize(L+V)),0.),48.);
    vec3 rgb=base*(.41+.12*N.y+diffuse*lit*.65)+vec3(.09*spec*lit)+.065*edge;
    float alpha=1.;
    if(exposure>0.){
        float rim=max(dot(N,normalize(vec3(3.,4.,-4.))),0.);
        if(finish==1) base*=.89+.11*sin(83.*local.y+3.*sin(14.*local.x)+5.*local.z);
        if(finish==6) base*=.91+.08*sin(dot(local,vec3(18.,23.,12.))+sin(11.*local.x));
        if(finish==7) base*=vec3(1.,.98,.96);
        if(finish==8) base*=.94+.06*sin(31.*local.z+17.*local.x);
        if(finish==2) base*=.96+.04*sin(150.*local.y)*sin(150.*local.x);
        rgb=base*(fillColor*(.32+.11*N.y)+keyColor*(.22+.80*lit)*diffuse+rimColor*.27*rim);
        rgb+=keyColor*spec*lit*(finish==3?.50:.09);
        if(finish==3) rgb+=rimColor*(.13*edge+.04)*(.45+.55*N.y);
        if(finish==4){ rgb+=rimColor*(.20+.62*edge)+keyColor*spec; alpha=.18+.62*edge; }
        if(finish==5) rgb+=base*.72;
        if(finish==8) rgb+=rimColor*(.09+.3*edge)+keyColor*spec*.3;
        rgb*=exposure;
    }
    pixel=vec4(pow(clamp(rgb,0.,1.),vec3(1./2.2)),alpha);
}
"""
SKY_VERT = """
#version 330
out vec2 uv;
void main(){ vec2 v=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
uv=v; gl_Position=vec4(v*2.-1.,1.,1.); }
"""
SKY_FRAG = """
#version 330
uniform vec3 top, bottom;
in vec2 uv;out vec4 pixel;
void main(){
float glow=exp(-3.*length((uv-vec2(.32,.7))*vec2(.7,1.)));
pixel=vec4(mix(bottom,top,smoothstep(.0,1.,uv.y))+.095*glow,1.);
}
"""


def unit(vector):
    return vector / np.linalg.norm(vector)


def view(eye, at):
    forward = unit(np.subtract(eye, at))
    right = unit(np.cross([0, 1, 0], forward))
    result = np.eye(4)
    result[:3, :3] = [right, np.cross(forward, right), forward]
    result[:3, 3] = -result[:3, :3] @ eye
    return result


def transform(pos, rot, size):
    x, y, z = np.radians(rot)
    a, b, c = np.cos([x, y, z])
    d, e, f = np.sin([x, y, z])
    mat = np.eye(4)
    mat[:3, :3] = (
        np.array(
            [
                [b * c, c * e * d - f * a, c * e * a + f * d],
                [b * f, f * e * d + c * a, f * e * a - c * d],
                [-e, b * d, b * a],
            ]
        )
        * size
    )
    mat[:3, 3] = pos
    return mat


def geometry(shape):
    """Unit solids, centered on their origin. Triangles carry smooth normals."""
    vertices = []

    def patch(nu, nv, surface):
        grid = [[surface(i / nu, j / nv) for i in range(nu + 1)] for j in range(nv + 1)]
        for j in range(nv):
            for i in range(nu):
                a, b, c, d = (
                    grid[j][i],
                    grid[j][i + 1],
                    grid[j + 1][i + 1],
                    grid[j + 1][i],
                )
                vertices.extend((a, b, c, a, c, d))

    tau = math.tau
    if shape == "box":
        for axis in range(3):
            for side in (-1, 1):

                def face(u, v, axis=axis, side=side):
                    # Include bevel boundaries even along the short edges of a thin box.
                    def coord(t):
                        return np.interp(
                            t, [0, 0.25, 0.75, 1], [-0.5, -0.43, 0.43, 0.5]
                        )

                    p = np.zeros(3)
                    p[axis], p[(axis + 1) % 3], p[(axis + 2) % 3] = (
                        side * 0.5,
                        coord(u),
                        coord(v),
                    )
                    core = np.clip(p, -0.43, 0.43)
                    n = unit(p - core)
                    return [*(core + 0.07 * n), *n]

                patch(8, 8, face)
    elif shape in ("sphere", "torus"):

        def curved(u, v):
            a = tau * u
            b = tau * v if shape == "torus" else math.pi * (v - 0.5)
            n = np.array(
                [math.cos(a) * math.cos(b), math.sin(b), math.sin(a) * math.cos(b)]
            )
            if shape == "sphere":
                return [*(n * 0.5), *n]
            p = [0.38 * math.cos(a), 0, 0.38 * math.sin(a)]
            return [*(p + 0.12 * n), *n]

        patch(40, 22, curved)
    else:

        def curved(u, v):
            a = tau * u
            c, s = math.cos(a), math.sin(a)
            radius = 0.5 * (1 - v) if shape == "cone" else 0.5
            n = unit(np.array([c, 0.5 if shape == "cone" else 0, s]))
            return [radius * c, v - 0.5, radius * s, *n]

        patch(40, 1, curved)
        for side in [-1] if shape == "cone" else [-1, 1]:

            def cap(u, v, side=side):
                return [
                    0.5 * v * math.cos(tau * u),
                    side * 0.5,
                    0.5 * v * math.sin(tau * u),
                    0,
                    side,
                    0,
                ]

            patch(40, 1, cap)
    return np.asarray(vertices, dtype="f4")


@lru_cache(maxsize=512)
def color(value):
    return tuple(int(value[i : i + 2], 16) / 255 for i in (1, 3, 5))


def value_at(node, field, t, default):
    if field == "size" and node.get("speech"):
        return np.asarray(node["speech"][int(t*(len(node["speech"])-1)+.5)])
    previous_t, previous = 0.0, np.asarray(node.get(field, default))
    for key in node.get("keys", []):
        if field not in key:
            continue
        end = key["t"]
        target = np.asarray(key[field])
        if t == end:
            return target
        if t < end:
            # Mismas curvas y reloj por campo que en MigaCamera.vector.
            mode = key.get("ease", node.get("curve"))
            if mode == "hold":
                return previous
            p = max(0., (t - previous_t) / (end - previous_t))
            weight = p * p * (3 - 2 * p)
            if mode in ("gravity", "fall") and field == "pos":
                weight = np.array([p, p*p, p])
            elif mode in ("linear", "gravity"):
                weight = p
            elif mode == "decelerate":
                weight = p * (2 - p)
            return previous + (target - previous) * weight
        previous_t, previous = end, target
    return previous


def objects(nodes, t, parent, three=False):
    for node in nodes:
        pos = value_at(node, "pos", t, [0,0,0])
        rot = value_at(node, "rot", t, [0,0,0])
        size = value_at(node, "size", t, [1,1,1])
        if three:
            # Three.Euler usa XYZ intrínseco, el inverso del giro ZYX con ángulos opuestos.
            local = transform([0,0,0], -rot, [1,1,1]).T.copy()
            local[:3,:3] *= size
            local[:3,3] = pos
        else:
            local = transform(pos, rot, size)
        world = parent @ local
        if "shape" in node:
            yield node["shape"], node["color"], world, node.get("material","paint")
        yield from objects(node.get("children", []), t, world, three)


def camera_tracks(scenes, counts):
    inspector = Path(__file__).resolve().parents[1] / "motion_engine" / "inspect_miga.mjs"
    jobs = [dict(scene=s,frames=n) for s,n in zip(scenes,counts)]
    data = subprocess.run(["node",str(inspector),"--cameras"],input=json.dumps(jobs),
                          capture_output=True,text=True,check=True)
    return json.loads(data.stdout)


class Studio:
    def __init__(self, width, height):
        self.ctx = ctx = moderngl.create_standalone_context(backend="egl")
        self.size = width, height
        self.target = ctx.simple_framebuffer(self.size, components=3)
        self.material = ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
        self.depth_program = ctx.program(
            vertex_shader="""
            #version 330
            in vec3 vertex; uniform mat4 model,light;
            void main(){gl_Position=light*model*vec4(vertex,1);}
        """,
            fragment_shader="#version 330\nvoid main(){}",
        )
        self.sky = ctx.program(vertex_shader=SKY_VERT, fragment_shader=SKY_FRAG)
        self.sky_vao = ctx.vertex_array(self.sky, [])
        self.meshes = {}
        for shape in ("box", "sphere", "cone", "cylinder", "torus"):
            buf = ctx.buffer(geometry(shape).tobytes())
            self.meshes[shape] = (
                ctx.vertex_array(self.depth_program, [(buf, "3f 12x", "vertex")]),
                ctx.vertex_array(self.material, [(buf, "3f 3f", "vertex", "normal")]),
            )
        self.depth = ctx.depth_texture((1024, 1024))
        self.depth.repeat_x = self.depth.repeat_y = False
        self.shadow_target = ctx.framebuffer(depth_attachment=self.depth)

    def frame(self, scene, t, pose=None):
        cam = scene["camera"]
        eye = value_at(cam, "pos", t, [0, 1, 9])
        at = value_at(cam, "at", t, [0, 0, 0])
        width, height = self.size
        f = 1 / math.tan(math.radians(cam.get("fov", 36)) / 2)
        projection = np.array(
            [
                [f * height / width, 0, 0, 0],
                [0, f, 0, 0],
                [0, 0, -1.004, -0.2004],
                [0, 0, -1, 0],
            ]
        )
        light = np.diag([1 / 7, 1 / 7, -1 / 20, 1]) @ view(at + [-4, 8, 5], at)
        solids = list(objects(scene["nodes"], t, np.eye(4), three=pose is not None))
        lighting = scene.get("lighting", {})
        transparent = [s for s in solids if lighting and s[3]=="glass"]
        opaque = [s for s in solids if not lighting or s[3]!="glass"]
        self.shadow_target.use()
        self.shadow_target.clear(depth=1)
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.depth_program["light"].write(light.T.astype("f4").tobytes())
        for shape, _, matrix, _ in opaque:
            self.depth_program["model"].write(matrix.T.astype("f4").tobytes())
            self.meshes[shape][0].render()
        self.target.use()
        self.target.clear(depth=1)
        self.ctx.disable(moderngl.DEPTH_TEST)
        self.sky["top"].value, self.sky["bottom"].value = map(color, scene["sky"])
        self.sky_vao.render(vertices=3)
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.depth.use(0)
        camera_matrix = (projection @ view(eye, at)).T if pose is None else pose["matrix"]
        self.material["camera"].write(np.asarray(camera_matrix,"f4").tobytes())
        self.material["light"].write(light.T.astype("f4").tobytes())
        eye = eye if pose is None else np.asarray(pose["eye"])
        self.material["eye"].value = tuple(eye)
        self.material["exposure"].value = lighting.get("exposure",0.)
        for field,uniform in (("key","keyColor"),("fill","fillColor"),("rim","rimColor")):
            self.material[uniform].value = color(lighting.get(field,"#ffffff"))
        finishes = {"wood":1,"cloth":2,"metal":3,"glass":4,"signal":5,"stone":6,"skin":7,"water":8}
        transparent.sort(key=lambda s: np.linalg.norm(s[2][:3,3]-eye),reverse=True)
        for shape, pigment, matrix, mat in [*opaque,*transparent]:
            if mat=="glass" and lighting:
                self.ctx.enable(moderngl.BLEND)
                self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
                self.target.depth_mask = False
            self.material["model"].write(matrix.T.astype("f4").tobytes())
            self.material["pigment"].value = color(pigment)
            self.material["finish"].value = finishes.get(mat,0)
            self.meshes[shape][1].render()
        self.target.depth_mask = True
        self.ctx.disable(moderngl.BLEND)
        return self.target.read(components=3, alignment=1)

    def close(self):
        self.ctx.release()


def render_silent_shot(studio, scene, cameras, output):
    width,height = studio.size
    cmd = ["ffmpeg","-nostdin","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24",
           "-s",f"{width}x{height}","-framerate","24","-i","pipe:0","-vf","vflip",
           "-c:v","libx264","-preset","veryfast","-crf","15","-pix_fmt","yuv420p",str(output)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as pipe:
        try:
            for i,pose in enumerate(cameras):
                pipe.stdin.write(studio.frame(scene,i/max(1,len(cameras)-1),pose))
        finally:
            pipe.stdin.close()
        if pipe.wait():
            raise RuntimeError("FFmpeg no terminó el plano EGL.")


def render(scenes, starts, duration, audio, captions, output, cover):
    fps = 24
    total = round(duration * fps)
    studio = Studio(1080, 1920)
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgb24",
        "-video_size",
        "1080x1920",
        "-framerate",
        str(fps),
        "-i",
        "pipe:0",
        "-i",
        str(audio.resolve()),
        "-vf",
        "vflip,ass=subtitles.ass",
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        str(output.resolve()),
    ]
    try:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, cwd=captions.parent) as pipe:
            try:
                for index, scene in enumerate(scenes):
                    first = starts[index]
                    end = starts[index + 1] if index + 1 < len(starts) else total
                    print(
                        f"[3D] {index + 1}/{len(scenes)} {scene['strategy']}",
                        flush=True,
                    )
                    for frame in range(first, end):
                        pixels = studio.frame(
                            scene, (frame - first) / max(1, end - first - 1)
                        )
                        if index == 0 and frame - first == (end - first) // 3:
                            img = Image.frombytes("RGB", studio.size, pixels).transpose(
                                Image.Transpose.FLIP_TOP_BOTTOM
                            )
                            img.save(cover, quality=94)
                        pipe.stdin.write(pixels)
            except BaseException:
                pipe.kill()
                raise
            finally:
                pipe.stdin.close()
            if pipe.wait():
                raise RuntimeError("FFmpeg no terminó el máster original.")
    finally:
        studio.close()
