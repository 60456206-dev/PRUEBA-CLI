import React, { useMemo } from "react";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import {
  AbsoluteFill,
  interpolate,
  random,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import * as THREE from "three";
import { EDITORIAL_FONT_FACE_CSS } from "./components/TactilePaperStage";

/**
 * LowPoly3DStage · Motor 3D Real en WebGL / Three.js (@remotion/three)
 * Réplica exacta de la técnica viral de documentales 3D con personajes de polígonos
 * en TikTok / Shorts (estilo Fern, Hoog, Simplicissimus, Neo):
 * - Geometría no indexada (`toNonIndexed()`) + `flatShading: true` para que cada triángulo
 *   refleje la luz con aristas nítidas ("personajes y mundos con polígonos").
 * - Rig humanoide low-poly articulado 100% determinista conducido por `useCurrentFrame()`.
 * - Modo rayos-X poligonal (`cutaway_xray`) con malla wireframe + corazón/columna facetados.
 * - Iluminación cinematográfica de alto contraste (Key + Rim opuesto + Niebla volumétrica).
 */

export type LowPolyWorld = "storm_field" | "lab_arena" | "crimson_mystery" | "alien_planet";
export type LowPolyCamera = "dolly_in" | "orbit" | "low_hero" | "pull_back" | "close_bust";
export type LowPolyAction = "walk" | "shock_react" | "inspect" | "cutaway_xray" | "hero_idle";

export interface LowPoly3DStageProps {
  durationInFrames?: number;
  world?: LowPolyWorld;
  action?: LowPolyAction;
  camera?: LowPolyCamera;
  lightningAtSec?: number[];
  seed?: number;
  crowdCount?: number;
  floatingMetric?: string;
  floatingLabel?: string;
}

interface WorldStyle {
  skyTop: string;
  skyBottom: string;
  fog: string;
  groundA: string;
  groundB: string;
  rock: string;
  accent: string;
  suitMain: string;
  suitTrim: string;
  headColor: string;
  keyColor: string;
  rimColor: string;
  hemiSky: string;
  hemiGround: string;
  keyIntensity: number;
}

const WORLDS: Record<LowPolyWorld, WorldStyle> = {
  storm_field: {
    skyTop: "#050914",
    skyBottom: "#162244",
    fog: "#0D152C",
    groundA: "#162936",
    groundB: "#101E29",
    rock: "#2A394A",
    accent: "#38BDF8",
    suitMain: "#1D4ED8",
    suitTrim: "#E2E8F0",
    headColor: "#E5E7EB",
    keyColor: "#DCEBFF",
    rimColor: "#38BDF8",
    hemiSky: "#3B5998",
    hemiGround: "#080D16",
    keyIntensity: 2.6,
  },
  lab_arena: {
    skyTop: "#040D17",
    skyBottom: "#0B253C",
    fog: "#071829",
    groundA: "#102334",
    groundB: "#0B1926",
    rock: "#1F3A52",
    accent: "#22D3EE",
    suitMain: "#0F3D5E",
    suitTrim: "#38BDF8",
    headColor: "#F1F5F9",
    keyColor: "#F0F9FF",
    rimColor: "#22D3EE",
    hemiSky: "#2563EB",
    hemiGround: "#050B12",
    keyIntensity: 2.8,
  },
  crimson_mystery: {
    skyTop: "#0D0508",
    skyBottom: "#2C0B14",
    fog: "#19070D",
    groundA: "#241118",
    groundB: "#180B10",
    rock: "#3B1C26",
    accent: "#FB7185",
    suitMain: "#334155",
    suitTrim: "#F43F5E",
    headColor: "#E2E8F0",
    keyColor: "#FFE4E6",
    rimColor: "#FB7185",
    hemiSky: "#881337",
    hemiGround: "#090406",
    keyIntensity: 2.7,
  },
  alien_planet: {
    skyTop: "#0F0722",
    skyBottom: "#4C1D4F",
    fog: "#241033",
    groundA: "#4A2538",
    groundB: "#361A29",
    rock: "#5B3050",
    accent: "#FBBF24",
    suitMain: "#E2E8F0",
    suitTrim: "#F59E0B",
    headColor: "#F8FAFC",
    keyColor: "#FEF3C7",
    rimColor: "#A855F7",
    hemiSky: "#9333EA",
    hemiGround: "#14081C",
    keyIntensity: 2.9,
  },
};

function makeFaceted(geom: THREE.BufferGeometry): THREE.BufferGeometry {
  const nonIdx = geom.index ? geom.toNonIndexed() : geom;
  nonIdx.computeVertexNormals();
  return nonIdx;
}

/* ------------------------------------------------------------------ */
/* Personaje Humanoide Facetado ("Personaje con Polígonos" Fern/Hoog)  */
/* ------------------------------------------------------------------ */
const PolygonalHumanNPC: React.FC<{
  action: LowPolyAction;
  style: WorldStyle;
  position?: [number, number, number];
  rotationY?: number;
  scale?: number;
  phaseOffset?: number;
  dimmed?: boolean;
}> = ({
  action,
  style,
  position = [0, 0, 0],
  rotationY = 0,
  scale = 1,
  phaseOffset = 0,
  dimmed = false,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps + phaseOffset;

  const parts = useMemo(() => {
    // Cabeza poligonal esculpida (icosaedro subdivisión 1 elongado con mentón estilizado)
    const headG = new THREE.IcosahedronGeometry(0.24, 1);
    const hp = headG.attributes.position as THREE.BufferAttribute;
    for (let i = 0; i < hp.count; i++) {
      const x = hp.getX(i);
      const y = hp.getY(i);
      const z = hp.getZ(i);
      const jawTaper = y < 0 ? 1.0 + y * 0.55 : 1.0 - y * 0.12;
      hp.setXYZ(i, x * jawTaper * 0.92, y * 1.24, z * (z > 0 && y < 0.05 ? 1.08 : 0.96));
    }
    const head = makeFaceted(headG);

    const neck = makeFaceted(new THREE.CylinderGeometry(0.085, 0.105, 0.14, 6));
    const torso = makeFaceted(new THREE.CylinderGeometry(0.29, 0.20, 0.62, 6));
    const chestPlate = makeFaceted(new THREE.OctahedronGeometry(0.21, 0));
    chestPlate.scale(1.15, 0.85, 0.62);

    const pelvis = makeFaceted(new THREE.CylinderGeometry(0.20, 0.18, 0.22, 6));
    const shoulder = makeFaceted(new THREE.IcosahedronGeometry(0.11, 0));
    const upperArm = makeFaceted(new THREE.CylinderGeometry(0.085, 0.072, 0.36, 5));
    const foreArm = makeFaceted(new THREE.CylinderGeometry(0.070, 0.058, 0.34, 5));
    const hand = makeFaceted(new THREE.DodecahedronGeometry(0.068, 0));

    const thigh = makeFaceted(new THREE.CylinderGeometry(0.11, 0.088, 0.46, 6));
    const shin = makeFaceted(new THREE.CylinderGeometry(0.084, 0.068, 0.46, 6));
    const boot = makeFaceted(new THREE.BoxGeometry(0.14, 0.11, 0.26));

    const heart = makeFaceted(new THREE.OctahedronGeometry(0.11, 1));
    const spine = makeFaceted(new THREE.CylinderGeometry(0.035, 0.035, 0.54, 5));

    return {
      head,
      neck,
      torso,
      chestPlate,
      pelvis,
      shoulder,
      upperArm,
      foreArm,
      hand,
      thigh,
      shin,
      boot,
      heart,
      spine,
    };
  }, []);

  // Cinemática articular determinista según acción
  let bobY = 0.02 * Math.sin(t * 2.6);
  let torsoLeanX = 0.03 * Math.sin(t * 1.5);
  let torsoTwistY = 0.08 * Math.sin(t * 1.2);
  let headPitch = 0.05 * Math.sin(t * 1.8);
  let headYaw = 0.18 * Math.sin(t * 1.1);

  let lArmX = 0.08 * Math.sin(t * 2.0);
  let rArmX = -0.08 * Math.sin(t * 2.0);
  let lArmZ = 0.12;
  let rArmZ = -0.12;
  let lElbowX = -0.22;
  let rElbowX = -0.22;

  let lHipX = 0;
  let rHipX = 0;
  let lKneeX = 0.04;
  let rKneeX = 0.04;
  let walkZ = 0;

  if (action === "walk") {
    const w = t * 4.6;
    bobY = Math.abs(Math.sin(w)) * 0.055;
    torsoLeanX = 0.08;
    torsoTwistY = 0.14 * Math.sin(w);
    headYaw = 0.08 * Math.cos(w * 0.5);
    lHipX = 0.52 * Math.sin(w);
    rHipX = -0.52 * Math.sin(w);
    lKneeX = Math.max(0.05, -0.55 * Math.cos(w) + 0.35);
    rKneeX = Math.max(0.05, 0.55 * Math.cos(w) + 0.35);
    lArmX = -0.46 * Math.sin(w);
    rArmX = 0.46 * Math.sin(w);
    lElbowX = -0.38 - 0.18 * Math.max(0, Math.sin(w));
    rElbowX = -0.38 - 0.18 * Math.max(0, -Math.sin(w));
    walkZ = ((t * 0.55) % 2.4) - 1.2;
  } else if (action === "shock_react") {
    const pulse = Math.sin(t * 6.5);
    torsoLeanX = -0.18 + 0.04 * pulse;
    headPitch = -0.34;
    headYaw = 0.16 * Math.sin(t * 3.2);
    lArmX = -1.15 + 0.12 * pulse;
    rArmX = -1.05 - 0.12 * pulse;
    lArmZ = 0.42;
    rArmZ = -0.42;
    lElbowX = -0.85;
    rElbowX = -0.78;
    lHipX = -0.14;
    rHipX = 0.18;
    lKneeX = 0.24;
    rKneeX = 0.18;
  } else if (action === "inspect") {
    torsoLeanX = 0.14;
    headPitch = 0.12 * Math.sin(t * 1.6);
    headYaw = 0.42 * Math.sin(t * 1.3);
    rArmX = -0.68;
    rElbowX = -0.92;
    lArmZ = 0.16;
  } else if (action === "cutaway_xray") {
    bobY = 0.04 * Math.sin(t * 2.2);
    lArmZ = 0.32;
    rArmZ = -0.32;
    lElbowX = -0.28;
    rElbowX = -0.28;
    headYaw = 0.14 * Math.sin(t * 1.4);
  }

  const isXray = action === "cutaway_xray";
  const suitColor = dimmed ? "#334155" : style.suitMain;
  const trimColor = dimmed ? "#475569" : style.suitTrim;
  const skinColor = dimmed ? "#64748B" : style.headColor;
  const heartBeat = 1.0 + 0.18 * Math.pow(Math.max(0, Math.sin(t * 7.5)), 3);

  return (
    <group
      position={[position[0], position[1] + bobY, position[2] + walkZ]}
      rotation={[0, rotationY, 0]}
      scale={scale}
    >
      {/* Pelvis a altura 0.96m */}
      <group position={[0, 0.96, 0]}>
        <mesh geometry={parts.pelvis} castShadow receiveShadow>
          <meshStandardMaterial color={suitColor} flatShading roughness={0.55} metalness={0.12} />
        </mesh>

        {/* Torso + Cabeza */}
        <group position={[0, 0.10, 0]} rotation={[torsoLeanX, torsoTwistY, 0]}>
          <mesh position={[0, 0.31, 0]} geometry={parts.torso} castShadow receiveShadow>
            <meshStandardMaterial
              color={suitColor}
              flatShading
              roughness={0.5}
              metalness={0.15}
              wireframe={isXray}
              transparent={isXray}
              opacity={isXray ? 0.38 : 1}
              emissive={isXray ? style.accent : "#000000"}
              emissiveIntensity={isXray ? 0.45 : 0}
            />
          </mesh>

          {!isXray && (
            <mesh position={[0, 0.38, 0.08]} geometry={parts.chestPlate} castShadow>
              <meshStandardMaterial color={trimColor} flatShading roughness={0.42} metalness={0.2} />
            </mesh>
          )}

          {/* Órganos poligonales internos en modo Cutaway X-Ray */}
          {isXray && (
            <group position={[0, 0.32, 0]}>
              <mesh geometry={parts.spine}>
                <meshStandardMaterial
                  color="#FDE047"
                  emissive="#FACC15"
                  emissiveIntensity={0.85}
                  flatShading
                />
              </mesh>
              <mesh position={[0.05, 0.08, 0.06]} scale={heartBeat} geometry={parts.heart}>
                <meshStandardMaterial
                  color="#FB7185"
                  emissive="#F43F5E"
                  emissiveIntensity={1.2}
                  flatShading
                />
              </mesh>
            </group>
          )}

          {/* Núcleo pectoral luminoso sutil */}
          {!dimmed && !isXray && (
            <mesh position={[0, 0.40, 0.225]}>
              <octahedronGeometry args={[0.045, 0]} />
              <meshStandardMaterial
                color={style.accent}
                emissive={style.accent}
                emissiveIntensity={0.9}
                flatShading
              />
            </mesh>
          )}

          {/* Cuello y Cabeza Poligonal Facetada */}
          <mesh position={[0, 0.68, 0]} geometry={parts.neck} castShadow>
            <meshStandardMaterial color={skinColor} flatShading roughness={0.55} />
          </mesh>
          <group position={[0, 0.94, 0.02]} rotation={[headPitch, headYaw, 0]}>
            <mesh geometry={parts.head} castShadow receiveShadow>
              <meshStandardMaterial color={skinColor} flatShading roughness={0.48} metalness={0.05} />
            </mesh>
          </group>

          {/* Brazo Izquierdo */}
          <group position={[-0.34, 0.56, 0]} rotation={[lArmX, 0, lArmZ]}>
            <mesh geometry={parts.shoulder} castShadow>
              <meshStandardMaterial color={trimColor} flatShading roughness={0.45} />
            </mesh>
            <mesh position={[0, -0.20, 0]} geometry={parts.upperArm} castShadow>
              <meshStandardMaterial color={suitColor} flatShading roughness={0.55} />
            </mesh>
            <group position={[0, -0.38, 0]} rotation={[lElbowX, 0, 0]}>
              <mesh position={[0, -0.17, 0]} geometry={parts.foreArm} castShadow>
                <meshStandardMaterial color={trimColor} flatShading roughness={0.5} />
              </mesh>
              <mesh position={[0, -0.36, 0]} geometry={parts.hand} castShadow>
                <meshStandardMaterial color={skinColor} flatShading roughness={0.5} />
              </mesh>
            </group>
          </group>

          {/* Brazo Derecho */}
          <group position={[0.34, 0.56, 0]} rotation={[rArmX, 0, rArmZ]}>
            <mesh geometry={parts.shoulder} castShadow>
              <meshStandardMaterial color={trimColor} flatShading roughness={0.45} />
            </mesh>
            <mesh position={[0, -0.20, 0]} geometry={parts.upperArm} castShadow>
              <meshStandardMaterial color={suitColor} flatShading roughness={0.55} />
            </mesh>
            <group position={[0, -0.38, 0]} rotation={[rElbowX, 0, 0]}>
              <mesh position={[0, -0.17, 0]} geometry={parts.foreArm} castShadow>
                <meshStandardMaterial color={trimColor} flatShading roughness={0.5} />
              </mesh>
              <mesh position={[0, -0.36, 0]} geometry={parts.hand} castShadow>
                <meshStandardMaterial color={skinColor} flatShading roughness={0.5} />
              </mesh>
            </group>
          </group>
        </group>

        {/* Pierna Izquierda */}
        <group position={[-0.12, -0.06, 0]} rotation={[lHipX, 0, 0]}>
          <mesh position={[0, -0.23, 0]} geometry={parts.thigh} castShadow>
            <meshStandardMaterial color={suitColor} flatShading roughness={0.58} />
          </mesh>
          <group position={[0, -0.46, 0]} rotation={[lKneeX, 0, 0]}>
            <mesh position={[0, -0.23, 0]} geometry={parts.shin} castShadow>
              <meshStandardMaterial color={suitColor} flatShading roughness={0.55} />
            </mesh>
            <mesh position={[0, -0.44, 0.05]} geometry={parts.boot} castShadow>
              <meshStandardMaterial color={trimColor} flatShading roughness={0.45} />
            </mesh>
          </group>
        </group>

        {/* Pierna Derecha */}
        <group position={[0.12, -0.06, 0]} rotation={[rHipX, 0, 0]}>
          <mesh position={[0, -0.23, 0]} geometry={parts.thigh} castShadow>
            <meshStandardMaterial color={suitColor} flatShading roughness={0.58} />
          </mesh>
          <group position={[0, -0.46, 0]} rotation={[rKneeX, 0, 0]}>
            <mesh position={[0, -0.23, 0]} geometry={parts.shin} castShadow>
              <meshStandardMaterial color={suitColor} flatShading roughness={0.55} />
            </mesh>
            <mesh position={[0, -0.44, 0.05]} geometry={parts.boot} castShadow>
              <meshStandardMaterial color={trimColor} flatShading roughness={0.45} />
            </mesh>
          </group>
        </group>
      </group>
    </group>
  );
};

/* ------------------------------------------------------------------ */
/* Terreno, Plataforma y Diorama Low-Poly                              */
/* ------------------------------------------------------------------ */
const LowPolyTerrain: React.FC<{ style: WorldStyle; seed: number }> = ({ style, seed }) => {
  const geom = useMemo(() => {
    const g = new THREE.PlaneGeometry(56, 56, 32, 32);
    g.rotateX(-Math.PI / 2);
    const pos = g.attributes.position as THREE.BufferAttribute;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i);
      const z = pos.getZ(i);
      const d = Math.sqrt(x * x + z * z);
      // Zona central perfectamente plana para el personaje y la cámara (radio 5.2m)
      const rimFactor = THREE.MathUtils.smoothstep(d, 5.2, 16.0);
      const h =
        (random(`${seed}-th-${i}`) - 0.35) * 1.4 * rimFactor +
        rimFactor * rimFactor * 2.6 * random(`${seed}-tm-${i}`);
      pos.setY(i, h);
    }
    const ni = g.toNonIndexed();
    ni.computeVertexNormals();
    const colors: number[] = [];
    const cA = new THREE.Color(style.groundA);
    const cB = new THREE.Color(style.groundB);
    for (let f = 0; f < ni.attributes.position.count / 3; f++) {
      const c = random(`${seed}-tc-${f}`) > 0.5 ? cA : cB;
      for (let k = 0; k < 3; k++) colors.push(c.r, c.g, c.b);
    }
    ni.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
    return ni;
  }, [style, seed]);

  return (
    <group>
      <mesh geometry={geom} receiveShadow>
        <meshStandardMaterial vertexColors flatShading roughness={0.92} />
      </mesh>
      {/* Plataforma hexagonal low-poly bajo el NPC */}
      <mesh position={[0, 0.02, 0]} receiveShadow>
        <cylinderGeometry args={[2.1, 2.35, 0.06, 8]} />
        <meshStandardMaterial color={style.groundB} flatShading roughness={0.6} metalness={0.25} />
      </mesh>
      <mesh position={[0, 0.055, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[1.92, 2.02, 8]} />
        <meshBasicMaterial color={style.accent} transparent opacity={0.65} side={THREE.DoubleSide} />
      </mesh>
    </group>
  );
};

const DioramaProps: React.FC<{ style: WorldStyle; seed: number; world: LowPolyWorld }> = ({
  style,
  seed,
  world,
}) => {
  const items = useMemo(() => {
    const arr: { kind: "rock" | "pillar" | "pine" | "crystal"; x: number; z: number; s: number; r: number }[] = [];
    for (let i = 0; i < 42; i++) {
      // Evitar el cono frontal de la cámara (ángulos cercanos a +Z) y mantener radio >= 6.2m
      const rawAng = random(`${seed}-pa-${i}`) * Math.PI * 2;
      const rad = 6.2 + random(`${seed}-pr-${i}`) * 15;
      const x = Math.sin(rawAng) * rad;
      const z = Math.cos(rawAng) * rad;
      if (z > 2.0 && Math.abs(x) < 3.6) continue;
      const roll = random(`${seed}-pk-${i}`);
      const kind =
        world === "lab_arena" || world === "crimson_mystery"
          ? roll > 0.45
            ? "pillar"
            : "rock"
          : world === "alien_planet"
          ? roll > 0.5
            ? "crystal"
            : "rock"
          : roll > 0.42
          ? "pine"
          : "rock";
      arr.push({
        kind,
        x,
        z,
        s: 0.65 + random(`${seed}-ps-${i}`) * 1.45,
        r: rawAng,
      });
    }
    return arr;
  }, [seed, world]);

  return (
    <group>
      {items.map((it, i) =>
        it.kind === "pine" ? (
          <group key={i} position={[it.x, 0, it.z]} scale={it.s}>
            <mesh position={[0, 0.45, 0]} castShadow>
              <cylinderGeometry args={[0.10, 0.15, 0.9, 5]} />
              <meshStandardMaterial color="#3E2723" flatShading />
            </mesh>
            <mesh position={[0, 1.45, 0]} castShadow>
              <coneGeometry args={[0.78, 1.7, 6]} />
              <meshStandardMaterial color="#1E4631" flatShading roughness={0.88} />
            </mesh>
            <mesh position={[0, 2.35, 0]} castShadow>
              <coneGeometry args={[0.56, 1.35, 6]} />
              <meshStandardMaterial color="#275DAD" flatShading roughness={0.88} />
            </mesh>
          </group>
        ) : it.kind === "pillar" ? (
          <mesh key={i} position={[it.x, it.s * 1.4, it.z]} rotation={[0, it.r, 0]} castShadow receiveShadow>
            <cylinderGeometry args={[0.42 * it.s, 0.52 * it.s, it.s * 2.8, 6]} />
            <meshStandardMaterial color={style.rock} flatShading roughness={0.72} metalness={0.2} />
          </mesh>
        ) : it.kind === "crystal" ? (
          <mesh key={i} position={[it.x, it.s * 0.75, it.z]} rotation={[0.18, it.r, 0.12]} castShadow>
            <octahedronGeometry args={[it.s * 0.65, 0]} />
            <meshStandardMaterial
              color={style.accent}
              emissive={style.accent}
              emissiveIntensity={0.45}
              flatShading
            />
          </mesh>
        ) : (
          <mesh key={i} position={[it.x, it.s * 0.28, it.z]} rotation={[it.r, it.r * 0.6, 0]} castShadow receiveShadow>
            <icosahedronGeometry args={[it.s * 0.52, 0]} />
            <meshStandardMaterial color={style.rock} flatShading roughness={0.85} />
          </mesh>
        )
      )}
    </group>
  );
};

const BranchedLightningBolt: React.FC<{ seed: number; intensity: number; color: string }> = ({
  seed,
  intensity,
  color,
}) => {
  const segments = useMemo(() => {
    const out: { mid: THREE.Vector3; quat: THREE.Quaternion; len: number; radius: number }[] = [];
    const addChain = (start: THREE.Vector3, steps: number, endY: number, spread: number, rad: number, tag: string) => {
      const pts: THREE.Vector3[] = [start.clone()];
      let cur = start.clone();
      for (let i = 1; i <= steps; i++) {
        const ny = THREE.MathUtils.lerp(start.y, endY, i / steps);
        const taper = 1 - (i / steps) * 0.65;
        cur = new THREE.Vector3(
          (cur.x + (random(`${seed}-${tag}-x-${i}`) - 0.5) * spread) * taper,
          ny,
          (cur.z + (random(`${seed}-${tag}-z-${i}`) - 0.5) * spread * 0.6) * taper
        );
        pts.push(cur);
      }
      for (let i = 0; i < pts.length - 1; i++) {
        const p = pts[i];
        const q = pts[i + 1];
        const mid = p.clone().add(q).multiplyScalar(0.5);
        const len = p.distanceTo(q);
        const dir = q.clone().sub(p).normalize();
        const quat = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
        out.push({ mid, quat, len, radius: rad });
      }
      return pts;
    };

    const trunk = addChain(new THREE.Vector3(0.25, 9.5, -0.1), 14, 1.85, 0.72, 0.042, "main");
    addChain(trunk[4], 5, 4.2, 0.85, 0.022, "b1");
    addChain(trunk[7], 5, 2.8, 0.75, 0.020, "b2");
    return out;
  }, [seed]);

  if (intensity <= 0.01) return null;

  return (
    <group>
      {segments.map((s, idx) => (
        <mesh key={idx} position={s.mid} quaternion={s.quat}>
          <cylinderGeometry args={[s.radius, s.radius * 0.85, s.len, 5]} />
          <meshBasicMaterial color="#FFFFFF" transparent opacity={intensity} />
        </mesh>
      ))}
      <pointLight position={[0.1, 2.6, 0.4]} intensity={42 * intensity} distance={14} color={color} />
    </group>
  );
};

/* ------------------------------------------------------------------ */
/* Cámara Cinematográfica                                              */
/* ------------------------------------------------------------------ */
const CinematicCamera: React.FC<{ move: LowPolyCamera; shake: number }> = ({ move, shake }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();
  const cam = useThree((s) => s.camera) as THREE.PerspectiveCamera;

  const p = interpolate(frame, [0, Math.max(1, durationInFrames - 1)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const e = p * p * (3 - 2 * p);

  let pos = new THREE.Vector3(0, 1.55, 5.2);
  let look = new THREE.Vector3(0, 1.32, 0);
  let fov = 36;

  if (move === "dolly_in") {
    pos = new THREE.Vector3(0.35 - 0.35 * e, 1.62 - 0.08 * e, 5.6 - 1.85 * e);
    look = new THREE.Vector3(0, 1.38, 0);
  } else if (move === "orbit") {
    const a = -0.68 + 1.36 * e;
    pos = new THREE.Vector3(Math.sin(a) * 4.7, 1.68, Math.cos(a) * 4.7);
    look = new THREE.Vector3(0, 1.32, 0);
  } else if (move === "low_hero") {
    pos = new THREE.Vector3(0.85 - 0.45 * e, 0.68, 3.85 - 0.55 * e);
    look = new THREE.Vector3(0, 1.48, 0);
    fov = 42;
  } else if (move === "pull_back") {
    pos = new THREE.Vector3(-0.2 + 0.4 * e, 1.48 + 1.15 * e, 3.6 + 3.8 * e);
    look = new THREE.Vector3(0, 1.25, 0);
  } else if (move === "close_bust") {
    pos = new THREE.Vector3(0.22 - 0.12 * e, 1.72, 2.45 - 0.35 * e);
    look = new THREE.Vector3(0, 1.62, 0);
    fov = 32;
  }

  const t = frame / fps;
  pos.x += Math.sin(t * 37) * 0.05 * shake;
  pos.y += Math.cos(t * 43) * 0.04 * shake;

  cam.position.copy(pos);
  cam.fov = fov;
  cam.near = 0.1;
  cam.far = 90;
  cam.lookAt(look);
  cam.updateProjectionMatrix();
  return null;
};

/* ------------------------------------------------------------------ */
/* Composición Principal                                               */
/* ------------------------------------------------------------------ */
export const LowPoly3DStage: React.FC<LowPoly3DStageProps> = ({
  world = "storm_field",
  action = "shock_react",
  camera = "dolly_in",
  lightningAtSec = [],
  seed = 7,
  crowdCount = 1,
  floatingMetric = "",
  floatingLabel = "",
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const style = WORLDS[world] || WORLDS.storm_field;
  const t = frame / fps;

  const flash = lightningAtSec.reduce((acc, at) => {
    const dt = t - at;
    if (dt < 0 || dt > 0.65) return acc;
    const f = dt < 0.10 ? 1 : dt < 0.16 ? 0.3 : dt < 0.25 ? 0.92 : Math.max(0, 1 - (dt - 0.25) / 0.4);
    return Math.max(acc, f);
  }, 0);

  const intro = spring({ frame, fps, config: { damping: 18, stiffness: 120 } });

  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(180deg, ${style.skyTop} 0%, ${style.skyBottom} 100%)`,
        fontFamily: "'Montserrat Black', 'Montserrat', sans-serif",
      }}
    >
      <style>{EDITORIAL_FONT_FACE_CSS}</style>

      <ThreeCanvas
        width={width}
        height={height}
        shadows
        gl={{
          antialias: true,
          alpha: true,
          toneMapping: THREE.ACESFilmicToneMapping,
          outputColorSpace: THREE.SRGBColorSpace,
        }}
        style={{ position: "absolute", inset: 0 }}
      >
        <fog attach="fog" args={[style.fog, 9, 32]} />
        <CinematicCamera move={camera} shake={flash} />

        <hemisphereLight args={[style.hemiSky, style.hemiGround, 0.75 + flash * 1.1]} />
        <directionalLight
          position={[4.5, 7.5, 5.0]}
          intensity={style.keyIntensity + flash * 2.5}
          color={style.keyColor}
          castShadow
          shadow-mapSize-width={1024}
          shadow-mapSize-height={1024}
        />
        {/* Contraluz (Rim Light) potente para tallar las aristas poligonales */}
        <directionalLight position={[-4.5, 4.0, -4.5]} intensity={2.4} color={style.rimColor} />
        <pointLight position={[0, 0.35, 1.2]} intensity={1.1} distance={6} color={style.accent} />

        <LowPolyTerrain style={style} seed={seed} />
        <DioramaProps style={style} seed={seed} world={world} />

        {lightningAtSec.map((at, i) => (
          <BranchedLightningBolt
            key={i}
            seed={seed + i * 17}
            intensity={t >= at && t - at < 0.65 ? flash : 0}
            color={style.accent}
          />
        ))}

        {/* Protagonista Poligonal */}
        <PolygonalHumanNPC action={action} style={style} position={[0, 0, 0]} />

        {/* Multitud opcional estilo comparativa documental (ej: 9 de 10 sobreviven) */}
        {crowdCount > 1 &&
          Array.from({ length: Math.min(10, crowdCount - 1) }).map((_, idx) => {
            const col = (idx % 5) - 2;
            const row = Math.floor(idx / 5) + 1;
            return (
              <PolygonalHumanNPC
                key={idx}
                action="hero_idle"
                style={style}
                position={[col * 0.95, 0, -row * 1.45 - 0.6]}
                scale={0.86}
                phaseOffset={idx * 0.7}
                dimmed={idx === crowdCount - 2}
              />
            );
          })}
      </ThreeCanvas>

      {/* Destello atmosférico sincronizado al rayo */}
      {flash > 0.01 && (
        <AbsoluteFill
          style={{
            backgroundColor: "#E0F2FE",
            opacity: flash * 0.24,
            pointerEvents: "none",
          }}
        />
      )}

      {/* Viñeta cinematográfica suave estilo Fern / Hoog */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse at 50% 44%, transparent 52%, rgba(2, 5, 12, 0.68) 100%)",
          pointerEvents: "none",
        }}
      />

      {/* Dato flotante minimalista en Safe Zone */}
      {(floatingMetric || floatingLabel) && (
        <div
          style={{
            position: "absolute",
            top: 212,
            left: 68,
            maxWidth: 840,
            opacity: intro,
            pointerEvents: "none",
          }}
        >
          {floatingLabel ? (
            <div
              style={{
                fontSize: 22,
                fontWeight: 800,
                letterSpacing: "2.4px",
                textTransform: "uppercase",
                color: "#E2E8F0",
                WebkitTextStroke: "5px #050811",
                paintOrder: "stroke fill",
              }}
            >
              {floatingLabel}
            </div>
          ) : null}
          {floatingMetric ? (
            <div
              style={{
                fontSize: 82,
                fontWeight: 900,
                lineHeight: 1.02,
                color: "#FFE500",
                WebkitTextStroke: "12px #050811",
                paintOrder: "stroke fill",
                textShadow: "0 8px 24px rgba(0,0,0,0.88)",
              }}
            >
              {floatingMetric}
            </div>
          ) : null}
        </div>
      )}
    </AbsoluteFill>
  );
};
