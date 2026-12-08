import type {MeshPhysicalMaterial} from "three";

type Compile = MeshPhysicalMaterial["onBeforeCompile"];

// La trama se queda en las coordenadas de la pieza cuando esta gira o se desplaza.
// El filtrado por derivadas apaga el detalle que ya es menor que un píxel.
const patterns:Record<string,string> = {
  wood: `
    float line = migaPattern(22. * (migaLocal.z + .29*migaLocal.y)
        + .27*sin(9.*migaLocal.x) + .12*sin(21.*migaLocal.x + 7.*migaLocal.z));
    diffuseColor.rgb *= mix(vec3(.81,.72,.65), vec3(1.06,1.04,1.02), line);
  `,
  cloth: `
    float warp = migaPattern(32.*(migaLocal.x+migaLocal.z));
    float weft = migaPattern(38.*migaLocal.y);
    diffuseColor.rgb *= .90 + .16 * warp * weft;
  `,
  rubber: `
    float ribs = migaPattern(32.*(migaLocal.x*.36+migaLocal.y+migaLocal.z*.55));
    diffuseColor.rgb *= .94 + .09*ribs;
  `,
};

export function surfacePattern(finish:string):Compile | undefined {
  const pattern=patterns[finish];
  if (!pattern) return undefined;
  return shader => {
    shader.vertexShader = "varying vec3 migaLocal;\n" + shader.vertexShader.replace(
      "#include <begin_vertex>", "#include <begin_vertex>\nmigaLocal = position;");
    shader.fragmentShader = `varying vec3 migaLocal;
      float migaPattern(float coord) {
        float contrast = 1. - smoothstep(.12, .5, fwidth(coord));
        return .5 + .5 * cos(6.2831853 * coord) * contrast;
      }\n` + shader.fragmentShader.replace("#include <color_fragment>", "#include <color_fragment>\n" + pattern);
  };
}
