import type {MeshPhysicalMaterial} from "three";

type Compile = MeshPhysicalMaterial["onBeforeCompile"];

// El relieve y el reflejo comparten coordenadas locales. El filtrado apaga las
// frecuencias menores que un píxel también cuando la cámara se aleja.
const patterns:Record<string,string> = {
  wood: `
    float grain = migaLocal.z + .31*migaLocal.y + .022*sin(7.*migaLocal.x + 2.*migaLocal.y)
                  + .006*sin(19.*migaLocal.x + 7.*migaLocal.z);
    float ring = migaPattern(15.*grain);
    float fiber = migaPattern(57.*grain + .18*sin(migaLocal.x*12.));
    migaHeight = .65*ring + .35*fiber;
    diffuseColor.rgb *= mix(vec3(.73,.61,.50), vec3(1.16,1.13,1.09), migaHeight);
  `,
  cloth: `
    float warp = migaPattern(33.*(migaLocal.x+.7*migaLocal.z));
    float weft = migaPattern(39.*(migaLocal.y-.45*migaLocal.z));
    migaHeight = warp*weft + .25*(warp+weft);
    diffuseColor.rgb *= .91 + .15*migaHeight;
  `,
  rubber: `
    migaHeight = migaPattern(32.*(migaLocal.x*.36+migaLocal.y+migaLocal.z*.55));
    diffuseColor.rgb *= .94 + .09*migaHeight;
  `,
  metal: `
    float brush = migaLocal.y + .34*migaLocal.z + .008*migaLocal.x;
    migaHeight = .6*migaPattern(73.*brush) + .4*migaPattern(117.*brush);
    diffuseColor.rgb *= .97 + .06*migaHeight;
  `,
  stone: `
    float seam = dot(migaLocal, vec3(.84,.65,.43)) + .068*sin(11.*migaLocal.z + 5.*migaLocal.x);
    migaHeight = .65*migaPattern(4.*seam) + .35*migaPattern(38.*seam + 4.*migaLocal.y);
    diffuseColor.rgb *= .81 + .31*migaHeight;
  `,
  water: `
    float swell = migaPattern(4.*migaLocal.x + 3.*migaLocal.z + migaTime*.48);
    float ripple = migaPattern(11.*migaLocal.z - 2.*migaLocal.x - migaTime*.79 + .32*swell);
    migaHeight = .58*swell + .42*ripple;
    diffuseColor.rgb *= .82 + .36*migaHeight;
  `,
  skin: `
    migaHeight = migaPattern(dot(migaLocal,vec3(42.,63.,55.)));
    diffuseColor.rgb *= vec3(1.,.98,.96) * (.99 + .02*migaHeight);
  `,
};

export function surfacePattern(finish:string, clock:{value:number}):Compile | undefined {
  const pattern=patterns[finish];
  if (!pattern) return undefined;
  const depth = finish==="water" ? ".32" : finish==="skin" ? ".012" : finish==="metal" ? ".045" : ".11";
  return shader => {
    shader.uniforms.migaTime = clock;
    shader.vertexShader = "varying vec3 migaLocal;\n" + shader.vertexShader.replace(
      "#include <begin_vertex>", "#include <begin_vertex>\nmigaLocal = position;");
    shader.fragmentShader = `varying vec3 migaLocal;
      uniform float migaTime;
      float migaPattern(float coord) {
        float contrast = 1. - smoothstep(.12, .5, fwidth(coord));
        return .5 + .5 * cos(6.2831853 * coord) * contrast;
      }\n` + shader.fragmentShader
      .replace("#include <color_fragment>", "#include <color_fragment>\nfloat migaHeight;\n" + pattern)
      .replace("#include <roughnessmap_fragment>", `#include <roughnessmap_fragment>
        roughnessFactor = clamp(roughnessFactor + (.5-migaHeight)*.11, .075, 1.);
      `)
      .replace("#include <normal_fragment_maps>", `#include <normal_fragment_maps>
        vec3 migaSlope = vec3(dFdx(migaHeight), dFdy(migaHeight), 0.);
        normal = normalize(normal - ${depth} * (migaSlope-normal*dot(normal,migaSlope)));
      `);
  };
}
