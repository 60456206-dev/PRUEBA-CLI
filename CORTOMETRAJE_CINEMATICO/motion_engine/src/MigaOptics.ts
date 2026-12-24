import {surfacePattern} from "./MigaSurfaces";
import {
  BufferAttribute, Color, Group, Mesh, MeshPhysicalMaterial,
} from "three";
import {
  BVHShaderGLSL, CENTER, FloatVertexAttributeTexture, MeshBVH, MeshBVHUniformStruct, StaticGeometryGenerator,
} from "three-mesh-bvh";

const traceShader = `
precision highp isampler2D;
precision highp usampler2D;
${BVHShaderGLSL.common_functions}
${BVHShaderGLSL.bvh_struct_definitions}
${BVHShaderGLSL.bvh_ray_functions}
uniform BVH studioBVH;
uniform sampler2D studioColors;
uniform vec3 skyTop;
uniform vec3 skyBottom;
varying vec3 studioPosition;

bool firstSurface(vec3 origin, vec3 direction, out vec3 n, out float distance, out vec3 pigment) {
  uvec4 face = uvec4(0);
  vec3 bary = vec3(0.);
  float side = 0.;
  distance = 1e10;
  n = vec3(0.);
  if (!bvhIntersectFirstHit(studioBVH, origin, direction, face, n, bary, side, distance)) return false;
  int width = textureSize(studioColors, 0).x;
  int idx = int(face.x);
  pigment = texelFetch(studioColors, ivec2(idx % width, idx / width), 0).rgb;
  return true;
}

vec3 traceStudio(vec3 origin, vec3 direction) {
  vec3 n, pigment;
  float d;
  if (firstSurface(origin + direction * .001, direction, n, d, pigment)) {
    return pigment * (.57 + .78 * max(0., dot(n, normalize(vec3(-3., 6., 4.)))));
  }
  return mix(skyBottom, skyTop, smoothstep(-.65, .8, direction.y));
}
`;

// Un rebote en metal. Para vidrio se siguen las dos interfaces y se consulta lo que hay detrás.
export function bindOptics(group: Group, sky: string[]) {
  group.updateWorldMatrix(true, true);
  const meshes: Mesh[] = [];
  group.traverseVisible(object => { if (object instanceof Mesh) meshes.push(object); });
  const surfaces = meshes.filter(mesh => mesh.userData.optic);
  if (!surfaces.length) return null;

  const generator = new StaticGeometryGenerator(meshes);
  generator.useGroups = false;
  generator.attributes = ["position"];
  const geometry = generator.generate();
  const tree = new MeshBVH(geometry, {strategy: CENTER, indirect: true});
  const uniform = new MeshBVHUniformStruct();
  uniform.updateFrom(tree);
  const pixels = new Float32Array(geometry.getAttribute("position").count * 3);
  let offset = 0;
  for (const mesh of meshes) {
    const {color} = mesh.material as MeshPhysicalMaterial;
    const vertices = mesh.geometry.getAttribute("position").count;
    for (let i = 0; i < vertices; i++, offset += 3) color.toArray(pixels, offset);
  }
  const colors = new FloatVertexAttributeTexture();
  colors.updateFrom(new BufferAttribute(pixels, 3));
  for (const mesh of surfaces) {
    const material = mesh.material as MeshPhysicalMaterial;
    const glass = mesh.userData.optic === "glass";
    material.customProgramCacheKey = () => glass ? "miga-glass" : "miga-metal";
    material.onBeforeCompile = (shader,renderer) => {
      // Conservar el cepillado al añadir la reflexión trazada.
      if (!glass) surfacePattern("metal",{value:0})!(shader,renderer);
      Object.assign(shader.uniforms, {
        studioBVH: {value: uniform}, studioColors: {value: colors},
        skyTop: {value: new Color(sky[0])}, skyBottom: {value: new Color(sky[1])},
      });
      shader.vertexShader = "varying vec3 studioPosition;\n" + shader.vertexShader.replace("#include <project_vertex>",
        "#include <project_vertex>\nstudioPosition = (modelMatrix * vec4(transformed, 1.)).xyz;");
      shader.fragmentShader = traceShader + "\n" + shader.fragmentShader.replace("#include <opaque_fragment>", `
        vec3 incident = normalize(studioPosition - cameraPosition);
        vec3 N = inverseTransformDirection(normal, viewMatrix);
        vec3 reflected = traceStudio(studioPosition, reflect(incident, N));
        ${glass ? `
          vec3 ray = refract(incident, N, 1. / 1.48);
          vec3 exitN, hitColor;
          float distance;
          vec3 through = traceStudio(studioPosition, ray);
          if (firstSurface(studioPosition + ray * .001, ray, exitN, distance, hitColor)) {
            vec3 outside = refract(ray, exitN, 1.48);
            if (dot(outside,outside) < .01) outside = reflect(ray, exitN);
            through = traceStudio(studioPosition + ray * (.001 + distance), outside);
          }
          float fresnel = .038 + .962 * pow(1. - clamp(dot(-incident, N), 0., 1.), 5.);
          outgoingLight = mix(through * mix(vec3(1.), diffuse, .18), reflected, fresnel) + totalSpecular * .65;
        ` : "outgoingLight = mix(outgoingLight, reflected * mix(vec3(1.), diffuse, .4), .30);"}
        #include <opaque_fragment>
      `);
    };
    material.needsUpdate = true;
  }

  return {
    update() {
      group.updateWorldMatrix(true, true);
      generator.generate(geometry);
      tree.refit();
      uniform.updateFrom(tree);
    },
    dispose() { uniform.dispose(); colors.dispose(); geometry.dispose(); },
  };
}
