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
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { EDITORIAL_FONT_FACE_CSS } from "./components/TactilePaperStage";

/**
 * BlockyScholarStage V2 · Motor Cinematográfico 3D Multicámara y Multi-Escenario
 * ==============================================================================
 * - 12 Mundos 3D Contextuales completos con arquitectura en primer, medio y tercer plano (cero pisos vacíos).
 * - 8 Maquetas 3D Abiertas (@shirusekaii) con mecanismos Feynman específicos y fondos contextuales variables.
 * - 16 Movimientos reales de cámara cinematográfica (grúa abierta, travelling lateral izq/der, diorama isométrico,
 *   plano holandés de pesadilla, macro a maqueta, over-the-shoulder, contrapicado, primerísimo plano).
 * - Sombras suaves reales 3D (`PCFSoftShadowMap` 2048x2048), partículas volumétricas y lip-sync anclado a `wordTimings`.
 */

export type BlockyWorldKind =
  | "sunny_town"
  | "university_campus"
  | "cozy_bedroom"
  | "hospital_clinic"
  | "kitchen_diner"
  | "storm_peak"
  | "deep_ocean"
  | "pastel_lab"
  | "cutaway_toybox"
  | "cosmic_arena"
  | "night_dream"
  | "brick_alley";

export type CutawayBackdropKind = "town" | "lab" | "night" | "clinic";

export type BlockyEmotion =
  | "curious"
  | "happy"
  | "panic_shock"
  | "dizzy_tired"
  | "skeptical"
  | "pain_ouch"
  | "awe_sparkle"
  | "confident";

export type DramaLevel = "calm" | "intrigue" | "tension" | "climax";

export type BlockyAction =
  | "hero_present"
  | "walk_story"
  | "dramatic_lean_in"
  | "step_back_shock"
  | "panic_hands_head"
  | "hold_prop_closeup"
  | "point_cutaway"
  | "shiver_react"
  | "sleepwalk_awake"
  | "celebrate_loop";

export type BlockyCameraMove =
  | "establishing_wide"
  | "side_tracking_left"
  | "side_tracking_right"
  | "isometric_diorama"
  | "dutch_nightmare"
  | "extreme_closeup_eyes"
  | "hero_push"
  | "close_emotion"
  | "prop_pov"
  | "wide_town"
  | "cutaway_focus"
  | "cutaway_macro"
  | "dramatic_low"
  | "orbit_reveal"
  | "over_shoulder"
  | "corridor_sneak"
  | "pullback_loop";

export type BlockyPropKind =
  | "none"
  | "alarm_clock"
  | "magnifying_glass"
  | "lightning_orb"
  | "heart_model"
  | "burger"
  | "thermometer"
  | "mystery_box"
  | "clipboard_chart"
  | "flashlight"
  | "flask_potion"
  | "water_hose";

export type CutawayMechanismKind =
  | "none"
  | "brain_bulbs"
  | "glymphatic_wash"
  | "eye_focus_glitch"
  | "neural_sparks"
  | "clock_gears"
  | "gastric_proteins"
  | "gastric_gradient"
  | "gastric_barrier"
  | "gastric_mixing"
  | "heart_shield"
  | "burger_layers"
  | "pressure_piston";

export type FloorClutterKind =
  | "cookies"
  | "warning_sign"
  | "sparks"
  | "snow"
  | "parcel_box"
  | "books_stack"
  | "medical_kit"
  | "none";

export interface BeatWordTiming {
  startSec: number;
  endSec: number;
}

export interface BlockyScholarStageProps {
  durationInFrames?: number;
  shotId?: string;
  worldKind?: BlockyWorldKind;
  cutawayBackdrop?: CutawayBackdropKind;
  emotion?: BlockyEmotion;
  action?: BlockyAction;
  cameraMove?: BlockyCameraMove;
  propKind?: BlockyPropKind;
  cutawayKind?: CutawayMechanismKind;
  floorClutter?: FloorClutterKind;
  costume?: "investigator" | "explorer" | "sleep_subject" | "scientist" | "astronaut";
  glassesMode?: "on" | "lifted" | "none";
  brickPlaque?: string;
  overheadBadge?: string;
  skyCallout?: string;
  speaking?: boolean;
  wordTimings?: BeatWordTiming[];
  dramaLevel?: DramaLevel;
  hallucinationMode?: boolean;
  blush?: boolean;
  sweatDrop?: boolean;
  lightningFlash?: boolean;
  crowdCount?: number;
  punchIn?: boolean;
  seed?: number;
}

interface Palette {
  skyTop: string;
  skyBottom: string;
  fogColor: string;
  groundMain: string;
  groundAlt: string;
  keyLight: string;
  rimLight: string;
  hemiSky: string;
  hemiGround: string;
  accent: string;
}

const PALETTES: Record<BlockyWorldKind, Palette> = {
  sunny_town: {
    skyTop: "#3B93F7",
    skyBottom: "#CAE8FF",
    fogColor: "#BBDFFF",
    groundMain: "#65CB3E",
    groundAlt: "#52B32D",
    keyLight: "#FFFDF6",
    rimLight: "#FFE066",
    hemiSky: "#93C5FD",
    hemiGround: "#366E20",
    accent: "#FFB703",
  },
  university_campus: {
    skyTop: "#2563EB",
    skyBottom: "#BFDBFE",
    fogColor: "#BFDBFE",
    groundMain: "#57B846",
    groundAlt: "#D6D3D1",
    keyLight: "#FFFBEB",
    rimLight: "#FDE68A",
    hemiSky: "#93C5FD",
    hemiGround: "#44403C",
    accent: "#B91C1C",
  },
  cozy_bedroom: {
    skyTop: "#1E1B4B",
    skyBottom: "#312E81",
    fogColor: "#26235C",
    groundMain: "#78350F",
    groundAlt: "#92400E",
    keyLight: "#FDE68A",
    rimLight: "#818CF8",
    hemiSky: "#A5B4FC",
    hemiGround: "#271409",
    accent: "#F59E0B",
  },
  hospital_clinic: {
    skyTop: "#0F3D5E",
    skyBottom: "#38BDF8",
    fogColor: "#BAE6FD",
    groundMain: "#E2E8F0",
    groundAlt: "#CBD5E1",
    keyLight: "#FFFFFF",
    rimLight: "#38BDF8",
    hemiSky: "#E0F2FE",
    hemiGround: "#334155",
    accent: "#10B981",
  },
  kitchen_diner: {
    skyTop: "#7C2D12",
    skyBottom: "#FDBA74",
    fogColor: "#FED7AA",
    groundMain: "#E7E5E4",
    groundAlt: "#44403C",
    keyLight: "#FFFBEB",
    rimLight: "#FB923C",
    hemiSky: "#FFEDD5",
    hemiGround: "#431407",
    accent: "#EF4444",
  },
  storm_peak: {
    skyTop: "#0F172A",
    skyBottom: "#334155",
    fogColor: "#293548",
    groundMain: "#475569",
    groundAlt: "#E2E8F0",
    keyLight: "#E0F2FE",
    rimLight: "#38BDF8",
    hemiSky: "#7DD3FC",
    hemiGround: "#0F172A",
    accent: "#FACC15",
  },
  deep_ocean: {
    skyTop: "#041E3A",
    skyBottom: "#0B4F6C",
    fogColor: "#083A56",
    groundMain: "#164E63",
    groundAlt: "#0E7490",
    keyLight: "#A5F3FC",
    rimLight: "#22D3EE",
    hemiSky: "#67E8F9",
    hemiGround: "#082F49",
    accent: "#06B6D4",
  },
  pastel_lab: {
    skyTop: "#172554",
    skyBottom: "#2E477A",
    fogColor: "#223660",
    groundMain: "#CBD5E1",
    groundAlt: "#94A3B8",
    keyLight: "#FFF8F0",
    rimLight: "#60A5FA",
    hemiSky: "#93C5FD",
    hemiGround: "#1E293B",
    accent: "#38BDF8",
  },
  cutaway_toybox: {
    skyTop: "#4A9FF5",
    skyBottom: "#DDF0FF",
    fogColor: "#CCE6FF",
    groundMain: "#74D348",
    groundAlt: "#64C138",
    keyLight: "#FFFFFF",
    rimLight: "#FDE047",
    hemiSky: "#BAE6FD",
    hemiGround: "#3F6212",
    accent: "#EF4444",
  },
  cosmic_arena: {
    skyTop: "#090A1A",
    skyBottom: "#261649",
    fogColor: "#170F30",
    groundMain: "#2E2A72",
    groundAlt: "#1E1B4B",
    keyLight: "#FEF9C3",
    rimLight: "#38BDF8",
    hemiSky: "#818CF8",
    hemiGround: "#090914",
    accent: "#FBBF24",
  },
  night_dream: {
    skyTop: "#0F172A",
    skyBottom: "#312E81",
    fogColor: "#1E2952",
    groundMain: "#1E293B",
    groundAlt: "#312E81",
    keyLight: "#FEF3C7",
    rimLight: "#60A5FA",
    hemiSky: "#93C5FD",
    hemiGround: "#0F172A",
    accent: "#FACC15",
  },
  brick_alley: {
    skyTop: "#1E293B",
    skyBottom: "#475569",
    fogColor: "#334155",
    groundMain: "#475569",
    groundAlt: "#334155",
    keyLight: "#FEF3C7",
    rimLight: "#FDE047",
    hemiSky: "#93C5FD",
    hemiGround: "#1E293B",
    accent: "#EF4444",
  },
};

/* ------------------------------------------------------------------ */
/* Material Plástico ABS Brillante (Estilo LEGO / Juguete de Vinilo)   */
/* ------------------------------------------------------------------ */
const ABSPlasticMaterial: React.FC<{
  color: string;
  roughness?: number;
  clearcoat?: number;
  emissive?: string;
  emissiveIntensity?: number;
  transparent?: boolean;
  opacity?: number;
}> = ({
  color,
  roughness = 0.25,
  clearcoat = 0.48,
  emissive = "#000000",
  emissiveIntensity = 0,
  transparent = false,
  opacity = 1,
}) => (
  <meshPhysicalMaterial
    color={color}
    roughness={roughness}
    metalness={0.04}
    clearcoat={clearcoat}
    clearcoatRoughness={0.12}
    ior={1.49}
    emissive={emissive}
    emissiveIntensity={emissiveIntensity}
    transparent={transparent}
    opacity={opacity}
  />
);

/* ------------------------------------------------------------------ */
/* Utilería 3D Sujetada en la Mano en "C" del Protagonista             */
/* ------------------------------------------------------------------ */
const HeldToyProp: React.FC<{ kind: BlockyPropKind; t: number; armPitch?: number }> = ({
  kind,
  t,
  armPitch = -1.5,
}) => {
  const clockBox = useMemo(() => new RoundedBoxGeometry(0.28, 0.28, 0.12, 4, 0.04), []);
  const thermoTube = useMemo(() => new RoundedBoxGeometry(0.10, 0.44, 0.08, 3, 0.03), []);
  const boardBox = useMemo(() => new RoundedBoxGeometry(0.28, 0.36, 0.035, 3, 0.02), []);

  if (kind === "none") return null;

  const uprightX = -armPitch * 0.88;

  if (kind === "alarm_clock") {
    const ringShake = Math.sin(t * 36) * 0.12;
    return (
      <group position={[0, -0.04, 0.14]} rotation={[uprightX, -0.18, ringShake]}>
        <mesh position={[0, 0.10, 0]} geometry={clockBox} castShadow>
          <ABSPlasticMaterial color="#FACC15" />
        </mesh>
        <mesh position={[0, 0.10, 0.064]} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.105, 0.105, 0.016, 28]} />
          <meshBasicMaterial color="#FFFFFF" />
        </mesh>
        <mesh position={[0, 0.125, 0.076]} rotation={[0, 0, -t * 4]}>
          <boxGeometry args={[0.015, 0.068, 0.008]} />
          <meshBasicMaterial color="#0F172A" />
        </mesh>
        <mesh position={[0.022, 0.10, 0.076]} rotation={[0, 0, Math.PI / 2 - 0.35]}>
          <boxGeometry args={[0.014, 0.052, 0.008]} />
          <meshBasicMaterial color="#EF4444" />
        </mesh>
        <mesh position={[-0.10, 0.27, 0]} rotation={[0, 0, 0.35]} castShadow>
          <sphereGeometry args={[0.058, 18, 14, 0, Math.PI * 2, 0, Math.PI * 0.6]} />
          <ABSPlasticMaterial color="#EF4444" />
        </mesh>
        <mesh position={[0.10, 0.27, 0]} rotation={[0, 0, -0.35]} castShadow>
          <sphereGeometry args={[0.058, 18, 14, 0, Math.PI * 2, 0, Math.PI * 0.6]} />
          <ABSPlasticMaterial color="#EF4444" />
        </mesh>
      </group>
    );
  }

  if (kind === "magnifying_glass") {
    return (
      <group position={[0, -0.02, 0.12]} rotation={[uprightX + 0.12, -0.22, 0.12]}>
        <mesh position={[0, 0.24, 0]} castShadow>
          <torusGeometry args={[0.145, 0.026, 16, 30]} />
          <ABSPlasticMaterial color="#0F172A" roughness={0.2} />
        </mesh>
        <mesh position={[0, 0.24, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.135, 0.135, 0.016, 28]} />
          <ABSPlasticMaterial color="#7DD3FC" transparent opacity={0.58} clearcoat={0.95} />
        </mesh>
        <mesh position={[-0.025, 0.25, 0.012]} rotation={[0, 0, 0.55]}>
          <boxGeometry args={[0.018, 0.14, 0.004]} />
          <meshBasicMaterial color="#FFFFFF" />
        </mesh>
        <mesh position={[0, 0.02, 0]} castShadow>
          <cylinderGeometry args={[0.026, 0.030, 0.20, 16]} />
          <ABSPlasticMaterial color="#F59E0B" />
        </mesh>
      </group>
    );
  }

  if (kind === "clipboard_chart") {
    return (
      <group position={[0, 0.02, 0.14]} rotation={[uprightX + 0.06, -0.2, 0.08]}>
        <mesh geometry={boardBox} castShadow>
          <ABSPlasticMaterial color="#92400E" />
        </mesh>
        <mesh position={[0, -0.01, 0.022]}>
          <boxGeometry args={[0.23, 0.29, 0.008]} />
          <meshBasicMaterial color="#FFFFFF" />
        </mesh>
        <mesh position={[0, 0.155, 0.025]}>
          <boxGeometry args={[0.11, 0.04, 0.02]} />
          <ABSPlasticMaterial color="#94A3B8" />
        </mesh>
        {[-0.06, 0.0, 0.06].map((ly, i) => (
          <mesh key={i} position={[0, ly, 0.028]}>
            <boxGeometry args={[0.17, 0.018, 0.004]} />
            <meshBasicMaterial color={i === 0 ? "#EF4444" : "#3B82F6"} />
          </mesh>
        ))}
      </group>
    );
  }

  if (kind === "flashlight") {
    return (
      <group position={[0, -0.02, 0.15]} rotation={[uprightX + 1.15, -0.15, 0]}>
        <mesh castShadow>
          <cylinderGeometry args={[0.045, 0.038, 0.24, 18]} />
          <ABSPlasticMaterial color="#1E293B" />
        </mesh>
        <mesh position={[0, 0.13, 0]}>
          <cylinderGeometry args={[0.065, 0.048, 0.06, 18]} />
          <ABSPlasticMaterial color="#FACC15" emissive="#FACC15" emissiveIntensity={0.8} />
        </mesh>
        <mesh position={[0, 0.42, 0]}>
          <coneGeometry args={[0.22, 0.55, 20, 1, true]} />
          <meshBasicMaterial color="#FEF08A" transparent opacity={0.26} side={THREE.DoubleSide} />
        </mesh>
      </group>
    );
  }

  if (kind === "flask_potion") {
    const slosh = 0.08 * Math.sin(t * 5);
    return (
      <group position={[0, -0.02, 0.14]} rotation={[uprightX, -0.15, slosh]}>
        <mesh position={[0, 0.04, 0]} castShadow>
          <coneGeometry args={[0.14, 0.24, 22]} />
          <ABSPlasticMaterial color="#BAE6FD" transparent opacity={0.48} clearcoat={1} />
        </mesh>
        <mesh position={[0, 0.01, 0]}>
          <coneGeometry args={[0.12, 0.16, 20]} />
          <ABSPlasticMaterial color="#10B981" emissive="#34D399" emissiveIntensity={0.75} />
        </mesh>
        <mesh position={[0, 0.18, 0]}>
          <cylinderGeometry args={[0.036, 0.04, 0.10, 16]} />
          <ABSPlasticMaterial color="#E0F2FE" transparent opacity={0.65} />
        </mesh>
      </group>
    );
  }

  if (kind === "water_hose") {
    return (
      <group position={[0, -0.02, 0.15]} rotation={[uprightX + 0.45, -0.2, 0]}>
        <mesh castShadow>
          <cylinderGeometry args={[0.042, 0.048, 0.22, 16]} />
          <ABSPlasticMaterial color="#0284C7" />
        </mesh>
        <mesh position={[0, 0.13, 0]}>
          <coneGeometry args={[0.055, 0.08, 16]} />
          <ABSPlasticMaterial color="#FACC15" />
        </mesh>
        {[0, 1, 2].map((di) => {
          const prog = ((t * 3.4 + di * 0.33) % 1);
          return (
            <mesh key={di} position={[(di - 1) * 0.035, 0.20 + prog * 0.26, prog * 0.08]}>
              <sphereGeometry args={[0.028 * (1 - prog * 0.3), 12, 12]} />
              <ABSPlasticMaterial color="#38BDF8" emissive="#38BDF8" emissiveIntensity={0.7} />
            </mesh>
          );
        })}
      </group>
    );
  }

  if (kind === "lightning_orb") {
    const pulse = 1 + 0.14 * Math.sin(t * 14);
    return (
      <group position={[0, -0.04, 0.15]} rotation={[uprightX, 0, 0]} scale={pulse}>
        <mesh>
          <octahedronGeometry args={[0.15, 1]} />
          <ABSPlasticMaterial color="#38BDF8" emissive="#FDE047" emissiveIntensity={1.15} />
        </mesh>
      </group>
    );
  }

  if (kind === "heart_model") {
    const beat = 1 + 0.16 * Math.pow(Math.max(0, Math.sin(t * 8.5)), 3);
    return (
      <group position={[0, -0.02, 0.15]} rotation={[uprightX, -0.15, 0]} scale={beat}>
        <mesh position={[-0.055, 0.12, 0]} castShadow>
          <sphereGeometry args={[0.095, 20, 18]} />
          <ABSPlasticMaterial color="#FB7185" emissive="#E11D48" emissiveIntensity={0.45} />
        </mesh>
        <mesh position={[0.055, 0.12, 0]} castShadow>
          <sphereGeometry args={[0.095, 20, 18]} />
          <ABSPlasticMaterial color="#FB7185" emissive="#E11D48" emissiveIntensity={0.45} />
        </mesh>
        <mesh position={[0, 0.02, 0]} rotation={[Math.PI, 0, 0]} castShadow>
          <coneGeometry args={[0.145, 0.20, 20]} />
          <ABSPlasticMaterial color="#F43F5E" emissive="#E11D48" emissiveIntensity={0.45} />
        </mesh>
      </group>
    );
  }

  if (kind === "burger") {
    return (
      <group position={[0, -0.02, 0.16]} rotation={[uprightX, -0.15, 0]} scale={0.9}>
        <mesh position={[0, 0.0, 0]} castShadow>
          <cylinderGeometry args={[0.16, 0.14, 0.06, 22]} />
          <ABSPlasticMaterial color="#D97706" />
        </mesh>
        <mesh position={[0, 0.05, 0]} castShadow>
          <cylinderGeometry args={[0.165, 0.165, 0.05, 22]} />
          <ABSPlasticMaterial color="#78350F" roughness={0.5} />
        </mesh>
        <mesh position={[0, 0.09, 0]} rotation={[0, 0.4, 0]}>
          <boxGeometry args={[0.27, 0.02, 0.27]} />
          <ABSPlasticMaterial color="#FACC15" />
        </mesh>
        <mesh position={[0, 0.115, 0]}>
          <cylinderGeometry args={[0.18, 0.17, 0.03, 14]} />
          <ABSPlasticMaterial color="#65A30D" />
        </mesh>
        <mesh position={[0, 0.13, 0]} castShadow>
          <sphereGeometry args={[0.16, 22, 16, 0, Math.PI * 2, 0, Math.PI * 0.52]} />
          <ABSPlasticMaterial color="#F59E0B" />
        </mesh>
      </group>
    );
  }

  if (kind === "mystery_box") {
    return (
      <group position={[-0.14, -0.02, 0.18]} rotation={[uprightX, 0.15, 0]}>
        <mesh geometry={clockBox} scale={[1.25, 1.05, 1.9]} castShadow>
          <ABSPlasticMaterial color="#3B82F6" />
        </mesh>
        <mesh position={[0, 0.16, 0]}>
          <boxGeometry args={[0.18, 0.05, 0.16]} />
          <ABSPlasticMaterial color="#1D4ED8" />
        </mesh>
      </group>
    );
  }

  return (
    <group position={[0, -0.02, 0.14]} rotation={[uprightX, -0.12, -0.12]}>
      <mesh position={[0, 0.12, 0]} geometry={thermoTube} castShadow>
        <ABSPlasticMaterial color="#F8FAFC" />
      </mesh>
      <mesh position={[0, -0.04, 0.045]}>
        <sphereGeometry args={[0.065, 16, 16]} />
        <ABSPlasticMaterial color="#EF4444" emissive="#EF4444" emissiveIntensity={0.4} />
      </mesh>
      <mesh position={[0, 0.12, 0.046]}>
        <boxGeometry args={[0.036, 0.25, 0.015]} />
        <ABSPlasticMaterial color="#EF4444" />
      </mesh>
    </group>
  );
};

/* ------------------------------------------------------------------ */
/* Rostro Vectorial 3D Curvo con Lip-Sync Real por Palabra             */
/* ------------------------------------------------------------------ */
const BlockyExpressiveFace: React.FC<{
  emotion: BlockyEmotion;
  speaking: boolean;
  wordTimings?: BeatWordTiming[];
  beatTimeSec: number;
  blush: boolean;
  sweatDrop: boolean;
  t: number;
}> = ({ emotion, speaking, wordTimings, beatTimeSec, blush, sweatDrop, t }) => {
  const blinkPhase = (t % 3.2) / 3.2;
  const isBlink = blinkPhase > 0.94 && emotion !== "panic_shock";
  const baseEyeScaleY = isBlink
    ? 0.12
    : emotion === "panic_shock"
    ? 1.28
    : emotion === "dizzy_tired"
    ? 0.58
    : emotion === "skeptical"
    ? 0.68
    : emotion === "happy"
    ? 0.92
    : 1.05;

  const pupilScale =
    emotion === "panic_shock" ? 0.58 : emotion === "awe_sparkle" ? 1.22 : 0.95;

  const browTilt =
    emotion === "panic_shock"
      ? 0.34
      : emotion === "pain_ouch"
      ? 0.42
      : emotion === "skeptical"
      ? -0.25
      : emotion === "confident"
      ? -0.18
      : emotion === "dizzy_tired"
      ? 0.22
      : 0.06;

  const browY =
    emotion === "panic_shock" || emotion === "awe_sparkle" ? 0.135 : 0.105;

  // Lip-sync anclado a marcas fonéticas reales si están presentes
  let isArticulating = speaking;
  let syllableEnv = 1.0;
  if (speaking && wordTimings && wordTimings.length > 0) {
    const activeW = wordTimings.find(
      (w) => beatTimeSec >= w.startSec - 0.015 && beatTimeSec <= w.endSec + 0.02
    );
    if (activeW) {
      isArticulating = true;
      const wDur = Math.max(0.06, activeW.endSec - activeW.startSec);
      const rel = Math.max(0, Math.min(1, (beatTimeSec - activeW.startSec) / wDur));
      syllableEnv = 0.45 + 0.55 * Math.sin(rel * Math.PI * Math.max(1, Math.round(wDur / 0.16)));
    } else {
      isArticulating = false;
    }
  }

  const talkWave = isArticulating
    ? (0.34 + 0.66 * Math.abs(Math.sin(t * 16.5) * Math.cos(t * 6.8))) * syllableEnv
    : 0;

  const mouthOpen =
    emotion === "panic_shock"
      ? isArticulating
        ? Math.max(0.75, talkWave)
        : 0.52
      : emotion === "pain_ouch"
      ? 0.68
      : emotion === "awe_sparkle"
      ? isArticulating
        ? Math.max(0.54, talkWave * 0.85)
        : 0.44
      : isArticulating
      ? Math.max(0.26, talkWave * 0.82)
      : 0.14;

  const isSadOrFrown =
    emotion === "panic_shock" || emotion === "dizzy_tired" || emotion === "pain_ouch";

  const sweatY = 0.12 - ((t * 0.22) % 0.22);

  return (
    <group position={[0, 0.01, 0.286]}>
      {emotion === "dizzy_tired" && (
        <>
          <mesh position={[-0.095, -0.025, -0.002]}>
            <circleGeometry args={[0.052, 20]} />
            <meshBasicMaterial color="#94A3B8" transparent opacity={0.55} />
          </mesh>
          <mesh position={[0.095, -0.025, -0.002]}>
            <circleGeometry args={[0.052, 20]} />
            <meshBasicMaterial color="#94A3B8" transparent opacity={0.55} />
          </mesh>
        </>
      )}

      {[-1, 1].map((side) => {
        const x = side * 0.092;
        const showWhiteSclera =
          emotion === "panic_shock" || emotion === "awe_sparkle" || emotion === "dizzy_tired";
        return (
          <group key={side} position={[x, 0.02, 0]}>
            {showWhiteSclera && (
              <>
                <mesh scale={[1.05, baseEyeScaleY * 1.08, 1]} position={[0, 0, 0]}>
                  <circleGeometry args={[0.054, 24]} />
                  <meshBasicMaterial color="#0F172A" />
                </mesh>
                <mesh scale={[0.92, baseEyeScaleY * 0.95, 1]} position={[0, 0, 0.002]}>
                  <circleGeometry args={[0.050, 24]} />
                  <meshBasicMaterial color="#FFFFFF" />
                </mesh>
              </>
            )}
            {/* Pupila con micro-mirada viva (enfoque sutil y natural hacia cámara) */}
            <mesh
              scale={[
                showWhiteSclera ? pupilScale * 0.62 : 0.82,
                showWhiteSclera ? baseEyeScaleY * pupilScale * 0.62 : baseEyeScaleY,
                1,
              ]}
              position={[Math.sin(t * 1.9) * 0.005, Math.cos(t * 1.4) * 0.003, 0.005]}
            >
              <circleGeometry args={[0.046, 24]} />
              <meshBasicMaterial color="#090D16" />
            </mesh>
            {!isBlink && (
              <>
                <mesh position={[0.011, 0.014 * baseEyeScaleY, 0.008]}>
                  <circleGeometry args={[0.011, 16]} />
                  <meshBasicMaterial color="#FFFFFF" />
                </mesh>
                <mesh position={[-0.010, -0.010 * baseEyeScaleY, 0.008]}>
                  <circleGeometry args={[0.0055, 12]} />
                  <meshBasicMaterial color="#FFFFFF" />
                </mesh>
              </>
            )}
            <mesh position={[0, browY, 0.006]} rotation={[0, 0, side * browTilt]}>
              <boxGeometry args={[0.082, 0.018, 0.008]} />
              <meshBasicMaterial color="#0F172A" />
            </mesh>
          </group>
        );
      })}

      {(blush || emotion === "panic_shock" || emotion === "happy" || emotion === "dizzy_tired") &&
        [-1, 1].map((side) => (
          <group key={`blush-${side}`} position={[side * 0.145, -0.048, -0.012]} rotation={[0, side * 0.32, 0]}>
            {[-0.018, 0, 0.018].map((dx, k) => (
              <mesh key={k} position={[dx, 0, 0]} rotation={[0, 0, -0.35]}>
                <boxGeometry args={[0.007, 0.028, 0.004]} />
                <meshBasicMaterial color="#FB7185" />
              </mesh>
            ))}
          </group>
        ))}

      {(sweatDrop || emotion === "panic_shock" || emotion === "pain_ouch") && (
        <group position={[0.19, sweatY, -0.03]} rotation={[0, 0.45, 0]}>
          <mesh>
            <sphereGeometry args={[0.022, 14, 14]} />
            <ABSPlasticMaterial color="#38BDF8" clearcoat={0.9} />
          </mesh>
          <mesh position={[0, 0.024, 0]}>
            <coneGeometry args={[0.018, 0.032, 14]} />
            <ABSPlasticMaterial color="#38BDF8" clearcoat={0.9} />
          </mesh>
        </group>
      )}

      {mouthOpen > 0.23 ? (
        <group position={[0, -0.098, 0.004]}>
          <mesh scale={[1.15, 0.55 + mouthOpen * 0.65, 1]}>
            <circleGeometry args={[0.056, 24]} />
            <meshBasicMaterial color="#18090E" />
          </mesh>
          <mesh position={[0, (0.55 + mouthOpen * 0.65) * 0.028, 0.002]}>
            <boxGeometry args={[0.076, 0.018, 0.004]} />
            <meshBasicMaterial color="#FFFFFF" />
          </mesh>
          <mesh position={[0, -(0.55 + mouthOpen * 0.65) * 0.026, 0.002]} scale={[1, 0.65, 1]}>
            <circleGeometry args={[0.032, 18]} />
            <meshBasicMaterial color="#F43F5E" />
          </mesh>
        </group>
      ) : (
        <mesh
          position={[0, isSadOrFrown ? -0.118 : -0.088, 0.004]}
          rotation={[0, 0, isSadOrFrown ? 0.35 : Math.PI + 0.35]}
        >
          <torusGeometry args={[0.052, 0.009, 10, 22, Math.PI - 0.7]} />
          <meshBasicMaterial color="#0F172A" />
        </mesh>
      )}
    </group>
  );
};

/* ------------------------------------------------------------------ */
/* Protagonista Mascota Fijo "Toy-Brick"                               */
/* ------------------------------------------------------------------ */
const ToyBrickHeroMascot: React.FC<{
  emotion: BlockyEmotion;
  action: BlockyAction;
  propKind: BlockyPropKind;
  costume: "investigator" | "explorer" | "sleep_subject" | "scientist" | "astronaut";
  glassesMode?: "on" | "lifted" | "none";
  speaking: boolean;
  wordTimings?: BeatWordTiming[];
  blush: boolean;
  sweatDrop: boolean;
  position?: [number, number, number];
  rotationY?: number;
  scale?: number;
  dimmed?: boolean;
  phaseOffset?: number;
}> = ({
  emotion,
  action,
  propKind,
  costume,
  glassesMode = "lifted",
  speaking,
  wordTimings,
  blush,
  sweatDrop,
  position = [0, 0, 0],
  rotationY = 0,
  scale = 1,
  dimmed = false,
  phaseOffset = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const beatTimeSec = frame / fps;
  const t = beatTimeSec + phaseOffset;

  const geoms = useMemo(() => {
    const pts: THREE.Vector2[] = [];
    const r = 0.285;
    const halfH = 0.255;
    const bev = 0.075;
    pts.push(new THREE.Vector2(0, -halfH));
    for (let i = 0; i <= 10; i++) {
      const a = -Math.PI / 2 + (i / 10) * (Math.PI / 2);
      pts.push(new THREE.Vector2(r - bev + Math.cos(a) * bev, -halfH + bev + Math.sin(a) * bev));
    }
    for (let i = 0; i <= 10; i++) {
      const a = (i / 10) * (Math.PI / 2);
      pts.push(new THREE.Vector2(r - bev + Math.cos(a) * bev, halfH - bev + Math.sin(a) * bev));
    }
    pts.push(new THREE.Vector2(0, halfH));
    const head = new THREE.LatheGeometry(pts, 42);

    const torso = new RoundedBoxGeometry(0.62, 0.66, 0.36, 5, 0.065);
    const pocket = new RoundedBoxGeometry(0.34, 0.18, 0.05, 3, 0.025);
    const pelvis = new RoundedBoxGeometry(0.58, 0.18, 0.34, 4, 0.045);
    const upperArm = new RoundedBoxGeometry(0.20, 0.32, 0.20, 4, 0.05);
    const foreArm = new RoundedBoxGeometry(0.19, 0.28, 0.19, 4, 0.05);
    const legUpper = new RoundedBoxGeometry(0.26, 0.34, 0.28, 4, 0.045);
    const legLower = new RoundedBoxGeometry(0.26, 0.30, 0.28, 4, 0.045);
    const shoe = new RoundedBoxGeometry(0.27, 0.13, 0.36, 4, 0.04);

    return { head, torso, pocket, pelvis, upperArm, foreArm, legUpper, legLower, shoe };
  }, []);

  const hoodieColor = dimmed
    ? "#64748B"
    : costume === "scientist"
    ? "#F8FAFC"
    : costume === "astronaut"
    ? "#E2E8F0"
    : costume === "sleep_subject"
    ? "#DC2626"
    : costume === "investigator"
    ? "#C1121F"
    : "#197D78";

  const pantsColor = dimmed
    ? "#334155"
    : costume === "astronaut"
    ? "#CBD5E1"
    : costume === "investigator"
    ? "#9B0E1A"
    : "#1E293B";
  const skinColor = dimmed ? "#94A3B8" : "#FFF3E6";

  const popIn = spring({
    frame,
    fps,
    config: { damping: 13, stiffness: 150, mass: 0.7 },
  });

  let bobY = 0.022 * Math.sin(t * 3.2);
  let bodyLeanX = 0.03 * Math.sin(t * 1.8);
  let bodyYaw = 0.08 * Math.sin(t * 1.5);
  let headPitch = 0.04 * Math.sin(t * 2.2);
  let headYaw = 0.14 * Math.sin(t * 1.4);
  let headRoll = 0.04 * Math.cos(t * 1.7);

  let lShoulderX = 0.12 * Math.sin(t * 2.4);
  let lShoulderZ = 0.12;
  let lElbowX = -0.28;

  let rShoulderX = -0.12 * Math.sin(t * 2.4);
  let rShoulderZ = -0.12;
  let rElbowX = -0.28;

  let lHipX = 0;
  let rHipX = 0;
  let walkZ = 0;

  if (action === "walk_story" || action === "sleepwalk_awake") {
    const speed = action === "sleepwalk_awake" ? 2.8 : 5.4;
    const w = t * speed;
    bobY = Math.abs(Math.sin(w)) * 0.055;
    bodyLeanX = action === "sleepwalk_awake" ? 0.12 : 0.06;
    bodyYaw = 0.12 * Math.sin(w);
    lHipX = 0.48 * Math.sin(w);
    rHipX = -0.48 * Math.sin(w);
    if (action === "sleepwalk_awake") {
      lShoulderX = -1.35 + 0.08 * Math.sin(w);
      rShoulderX = -1.35 - 0.08 * Math.sin(w);
      lElbowX = -0.12;
      rElbowX = -0.12;
      headRoll = 0.14 * Math.sin(t * 1.6);
    } else {
      lShoulderX = -0.52 * Math.sin(w);
      rShoulderX = 0.52 * Math.sin(w);
      lElbowX = -0.42;
      rElbowX = -0.42;
    }
    walkZ = ((t * 0.42) % 1.4) - 0.7;
  } else if (action === "dramatic_lean_in") {
    // Acercamiento confidencial medido al revelar un dato clave ("escucha esto...")
    const leanProg = Math.min(1, t / 0.55);
    const smoothLean = leanProg * leanProg * (3 - 2 * leanProg);
    bodyLeanX = 0.10 * smoothLean;
    bodyYaw = -0.10 + 0.05 * Math.sin(t * 1.8);
    headPitch = 0.07 * smoothLean;
    headYaw = 0.10 * smoothLean + 0.05 * Math.sin(t * 2.1);
    lShoulderX = -0.95 * smoothLean + 0.05 * Math.sin(t * 3.0);
    lShoulderZ = 0.18;
    lElbowX = -0.58;
    rShoulderX = -0.32;
    rElbowX = -0.40;
    walkZ = 0.16 * smoothLean;
  } else if (action === "step_back_shock") {
    // Retroceso corto y controlado ante un peligro/revelación (impacta al inicio y se estabiliza sin exagerar)
    const recoil = Math.min(1, t / 0.42);
    const settle = Math.exp(-Math.max(0, t - 0.35) * 2.2);
    const easeRecoil = recoil * (2 - recoil);
    bobY = 0.045 * Math.sin(recoil * Math.PI) * settle;
    bodyLeanX = -0.10 * easeRecoil * (0.45 + 0.55 * settle);
    headPitch = -0.06 * easeRecoil;
    headYaw = 0.11 * Math.sin(t * 4.2) * settle;
    lShoulderX = -1.28 * easeRecoil;
    rShoulderX = -1.28 * easeRecoil;
    lShoulderZ = 0.28;
    rShoulderZ = -0.28;
    lElbowX = -0.85;
    rElbowX = -0.85;
    walkZ = -0.20 * easeRecoil;
  } else if (action === "panic_hands_head") {
    // Temblor inicial que se amortigua rápido para verse cinematográfico y no exagerado
    const dampingEnv = 0.35 + 0.65 * Math.exp(-t * 1.15);
    const jit = Math.sin(t * 11.5) * 0.045 * dampingEnv;
    bobY = Math.abs(Math.sin(t * 6.5)) * 0.035 * dampingEnv;
    bodyLeanX = -0.10;
    headPitch = -0.10;
    headYaw = 0.14 * Math.sin(t * 4.2) * dampingEnv;
    lShoulderX = -2.12 + jit;
    rShoulderX = -2.12 - jit;
    lShoulderZ = 0.48;
    rShoulderZ = -0.48;
    lElbowX = -1.05;
    rElbowX = -1.05;
  } else if (action === "hold_prop_closeup") {
    rShoulderX = -1.08 + 0.06 * Math.sin(t * 3.5);
    rShoulderZ = -0.18;
    rElbowX = -0.62;
    lShoulderX = -0.35;
    lElbowX = -0.45;
    headYaw = -0.12 + 0.08 * Math.sin(t * 2.0);
    headPitch = 0.08;
  } else if (action === "point_cutaway") {
    bodyYaw = 0.34;
    headYaw = -0.22 + 0.08 * Math.sin(t * 2.1);
    rShoulderX = -1.25 + 0.08 * Math.sin(t * 4.0);
    rShoulderZ = -0.42;
    rElbowX = -0.18;
    lShoulderX = 0.18;
    lElbowX = -0.35;
  } else if (action === "shiver_react") {
    const dampingShiver = 0.42 + 0.58 * Math.exp(-t * 0.9);
    const sh = Math.sin(t * 22) * 0.032 * dampingShiver;
    bodyYaw = sh * 1.6;
    lShoulderX = -0.85;
    rShoulderX = -0.85;
    lShoulderZ = -0.22;
    rShoulderZ = 0.22;
    lElbowX = -1.1;
    rElbowX = -1.1;
  } else if (action === "celebrate_loop") {
    const hop = Math.abs(Math.sin(t * 4.5));
    bobY = hop * 0.09;
    lShoulderX = -2.35 + 0.15 * Math.sin(t * 4.5);
    rShoulderX = -0.45;
    lShoulderZ = 0.32;
    lElbowX = -0.25;
  }

  return (
    <group
      position={[position[0], position[1] + bobY, position[2] + walkZ]}
      rotation={[0, rotationY, 0]}
      scale={scale * (0.92 + 0.08 * popIn)}
    >
      {/* Sombra de contacto suave adicional */}
      <mesh position={[0, 0.012, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[0.50, 32]} />
        <meshBasicMaterial color="#090D16" transparent opacity={0.26} />
      </mesh>

      <group position={[0, 0.72, 0]}>
        <mesh geometry={geoms.pelvis} castShadow receiveShadow>
          <ABSPlasticMaterial color={pantsColor} />
        </mesh>

        <group position={[0, 0.08, 0]} rotation={[bodyLeanX, bodyYaw, 0]}>
          <mesh position={[0, 0.34, 0]} geometry={geoms.torso} castShadow receiveShadow>
            <ABSPlasticMaterial color={hoodieColor} />
          </mesh>

          {costume === "investigator" || costume === "scientist" ? (
            <group position={[0, 0.44, 0.184]}>
              <mesh position={[0, 0.08, 0]} rotation={[0, 0, Math.PI]}>
                <coneGeometry args={[0.13, 0.24, 3]} />
                <meshBasicMaterial color="#FFFFFF" />
              </mesh>
              <mesh position={[0, 0.02, 0.008]}>
                <boxGeometry args={[0.048, 0.24, 0.01]} />
                <ABSPlasticMaterial color={costume === "scientist" ? "#EF233C" : "#1E293B"} />
              </mesh>
            </group>
          ) : costume === "sleep_subject" ? (
            <group position={[0, 0.34, 0.184]}>
              <mesh position={[0, 0, 0]}>
                <boxGeometry args={[0.075, 0.62, 0.012]} />
                <ABSPlasticMaterial color="#F8FAFC" />
              </mesh>
              {[
                [-0.19, 0.16],
                [0.19, 0.14],
                [-0.18, -0.14],
                [0.18, -0.16],
              ].map(([sx, sy], idx) => (
                <mesh key={idx} position={[sx, sy, 0.006]} rotation={[0, 0, 0.4]}>
                  <octahedronGeometry args={[0.036, 0]} />
                  <meshBasicMaterial color="#FDE047" />
                </mesh>
              ))}
            </group>
          ) : (
            <>
              <mesh position={[0, 0.15, 0.175]} geometry={geoms.pocket}>
                <ABSPlasticMaterial color={hoodieColor} />
              </mesh>
              {[-0.065, 0.065].map((dx, idx) => (
                <mesh key={idx} position={[dx, 0.46, 0.186]}>
                  <cylinderGeometry args={[0.014, 0.014, 0.24, 10]} />
                  <ABSPlasticMaterial color="#FFFFFF" roughness={0.2} />
                </mesh>
              ))}
            </>
          )}

          <mesh position={[0, 0.70, 0]} castShadow>
            <cylinderGeometry args={[0.13, 0.14, 0.10, 24]} />
            <ABSPlasticMaterial color={skinColor} />
          </mesh>

          <group position={[0, 0.96, 0]} rotation={[headPitch, headYaw, headRoll]}>
            <mesh geometry={geoms.head} castShadow receiveShadow>
              <ABSPlasticMaterial color={skinColor} roughness={0.24} clearcoat={0.5} />
            </mesh>

            {!dimmed && (
              <BlockyExpressiveFace
                emotion={emotion}
                speaking={speaking}
                wordTimings={wordTimings}
                beatTimeSec={beatTimeSec}
                blush={blush}
                sweatDrop={sweatDrop}
                t={t}
              />
            )}

            {!dimmed && glassesMode !== "none" && (
              <group
                position={[
                  0,
                  glassesMode === "lifted" ? 0.165 : 0.025,
                  glassesMode === "lifted" ? 0.255 : 0.295,
                ]}
                rotation={[glassesMode === "lifted" ? -0.32 : 0, 0, 0]}
                scale={glassesMode === "lifted" ? 0.88 : 1.0}
              >
                {[-0.105, 0.105].map((gx, idx) => (
                  <group key={idx} position={[gx, 0, 0]}>
                    <mesh>
                      <torusGeometry args={[0.082, 0.010, 12, 28]} />
                      <meshBasicMaterial color="#0F172A" />
                    </mesh>
                    <mesh position={[0, 0, -0.002]}>
                      <circleGeometry args={[0.078, 26]} />
                      <meshBasicMaterial
                        color="#FDE047"
                        transparent
                        opacity={glassesMode === "lifted" ? 0.92 : 0.78}
                      />
                    </mesh>
                    <mesh position={[-0.012, 0.005, 0.003]} rotation={[0, 0, 0.55]}>
                      <boxGeometry args={[0.012, 0.11, 0.002]} />
                      <meshBasicMaterial color="#FFFFFF" />
                    </mesh>
                    <mesh position={[0.014, -0.005, 0.003]} rotation={[0, 0, 0.55]}>
                      <boxGeometry args={[0.006, 0.095, 0.002]} />
                      <meshBasicMaterial color="#FFFFFF" />
                    </mesh>
                  </group>
                ))}
                <mesh position={[0, 0.01, 0]}>
                  <boxGeometry args={[0.052, 0.012, 0.01]} />
                  <meshBasicMaterial color="#0F172A" />
                </mesh>
              </group>
            )}

            {!dimmed && (costume === "investigator" || costume === "explorer") && (
              <group position={[0, 0.23, 0]} rotation={[-0.05, 0, 0]}>
                <mesh position={[0, 0, 0]} castShadow>
                  <cylinderGeometry args={[0.44, 0.46, 0.032, 36]} />
                  <ABSPlasticMaterial color="#D90429" roughness={0.32} />
                </mesh>
                <mesh position={[0, 0.045, 0]}>
                  <cylinderGeometry args={[0.295, 0.305, 0.058, 32]} />
                  <ABSPlasticMaterial color="#0F172A" roughness={0.4} />
                </mesh>
                <mesh position={[0, 0.045, 0.302]}>
                  <boxGeometry args={[0.065, 0.038, 0.014]} />
                  <ABSPlasticMaterial color="#FACC15" />
                </mesh>
                <mesh position={[0, 0.135, 0]} castShadow>
                  <cylinderGeometry args={[0.255, 0.292, 0.16, 32]} />
                  <ABSPlasticMaterial color="#EF233C" roughness={0.3} />
                </mesh>
              </group>
            )}

            {!dimmed && costume === "scientist" && (
              <group position={[0, 0.21, -0.015]}>
                <mesh scale={[0.31, 0.16, 0.30]}>
                  <sphereGeometry args={[1, 24, 16, 0, Math.PI * 2, 0, Math.PI * 0.57]} />
                  <ABSPlasticMaterial color="#503831" />
                </mesh>
                <mesh position={[0.11, 0.09, -0.18]}>
                  <sphereGeometry args={[0.11, 16, 12]} /><ABSPlasticMaterial color="#503831" />
                </mesh>
              </group>
            )}
            {costume === "astronaut" && (
              <mesh position={[0, 0.02, 0]}>
                <sphereGeometry args={[0.39, 32, 26]} />
                <ABSPlasticMaterial color="#BAE6FD" transparent opacity={0.32} clearcoat={1} />
              </mesh>
            )}

            {!dimmed && (
              <>
                <mesh position={[-0.295, 0.02, 0]} rotation={[0, 0, Math.PI / 2]}>
                  <cylinderGeometry args={[0.085, 0.085, 0.06, 18]} />
                  <ABSPlasticMaterial color="#0F172A" />
                </mesh>
                <mesh position={[0.295, 0.02, 0]} rotation={[0, 0, Math.PI / 2]}>
                  <cylinderGeometry args={[0.085, 0.085, 0.06, 18]} />
                  <ABSPlasticMaterial color="#0F172A" />
                </mesh>
              </>
            )}
          </group>

          {/* Brazo Izquierdo */}
          <group position={[-0.42, 0.58, 0]} rotation={[lShoulderX, 0, lShoulderZ]}>
            <mesh position={[0, -0.14, 0]} geometry={geoms.upperArm} castShadow>
              <ABSPlasticMaterial color={hoodieColor} />
            </mesh>
            <group position={[0, -0.30, 0]} rotation={[lElbowX, 0, 0]}>
              <mesh position={[0, -0.13, 0]} geometry={geoms.foreArm} castShadow>
                <ABSPlasticMaterial color={hoodieColor} />
              </mesh>
              <mesh position={[0, -0.28, 0]}>
                <cylinderGeometry args={[0.052, 0.052, 0.06, 14]} />
                <ABSPlasticMaterial color={skinColor} />
              </mesh>
              <mesh position={[0, -0.35, 0]} rotation={[0, Math.PI / 2, -Math.PI / 2]}>
                <torusGeometry args={[0.072, 0.030, 14, 22, Math.PI * 1.45]} />
                <ABSPlasticMaterial color={skinColor} />
              </mesh>
            </group>
          </group>

          {/* Brazo Derecho + Utilería */}
          <group position={[0.42, 0.58, 0]} rotation={[rShoulderX, 0, rShoulderZ]}>
            <mesh position={[0, -0.14, 0]} geometry={geoms.upperArm} castShadow>
              <ABSPlasticMaterial color={hoodieColor} />
            </mesh>
            <group position={[0, -0.30, 0]} rotation={[rElbowX, 0, 0]}>
              <mesh position={[0, -0.13, 0]} geometry={geoms.foreArm} castShadow>
                <ABSPlasticMaterial color={hoodieColor} />
              </mesh>
              <mesh position={[0, -0.28, 0]}>
                <cylinderGeometry args={[0.052, 0.052, 0.06, 14]} />
                <ABSPlasticMaterial color={skinColor} />
              </mesh>
              <group position={[0, -0.35, 0]}>
                <mesh rotation={[0, Math.PI / 2, -Math.PI / 2]}>
                  <torusGeometry args={[0.072, 0.030, 14, 22, Math.PI * 1.45]} />
                  <ABSPlasticMaterial color={skinColor} />
                </mesh>
                {!dimmed && action !== "panic_hands_head" && (
                  <HeldToyProp kind={propKind} t={t} armPitch={rShoulderX + rElbowX} />
                )}
              </group>
            </group>
          </group>
        </group>

        <group position={[-0.155, -0.06, 0]} rotation={[lHipX, 0, 0]}>
          <mesh position={[0, -0.17, 0]} geometry={geoms.legUpper} castShadow>
            <ABSPlasticMaterial color={pantsColor} />
          </mesh>
          <mesh position={[0, -0.45, 0]} geometry={geoms.legLower} castShadow>
            <ABSPlasticMaterial color={pantsColor} />
          </mesh>
          <mesh position={[0, -0.62, 0.04]} geometry={geoms.shoe} castShadow>
            <ABSPlasticMaterial color="#F8FAFC" />
          </mesh>
        </group>

        <group position={[0.155, -0.06, 0]} rotation={[rHipX, 0, 0]}>
          <mesh position={[0, -0.17, 0]} geometry={geoms.legUpper} castShadow>
            <ABSPlasticMaterial color={pantsColor} />
          </mesh>
          <mesh position={[0, -0.45, 0]} geometry={geoms.legLower} castShadow>
            <ABSPlasticMaterial color={pantsColor} />
          </mesh>
          <mesh position={[0, -0.62, 0.04]} geometry={geoms.shoe} castShadow>
            <ABSPlasticMaterial color="#F8FAFC" />
          </mesh>
        </group>
      </group>
    </group>
  );
};

/* ------------------------------------------------------------------ */
/* 8 Maquetas 3D Abiertas Estilo @shirusekaii (Analogías Feynman)      */
/* ------------------------------------------------------------------ */
// Silueta en sección con entrada esofágica y salida pilórica.
const GastricMixing: React.FC<{ t: number }> = ({ t }) => {
  const shape = useMemo(() => {
    const wall = new THREE.Shape();
    wall.moveTo(-0.24, 0.65);
    wall.lineTo(-0.10, 0.65);
    wall.bezierCurveTo(-0.10, 0.26, 0.34, 0.66, 0.47, 0.29);
    wall.bezierCurveTo(0.72, -0.30, 0.20, -0.62, -0.20, -0.49);
    wall.bezierCurveTo(-0.40, -0.40, -0.40, -0.24, -0.61, -0.31);
    wall.lineTo(-0.62, -0.15);
    wall.bezierCurveTo(-0.38, -0.08, -0.24, -0.32, -0.12, -0.21);
    wall.bezierCurveTo(0.12, 0.03, -0.25, 0.05, -0.24, 0.65);
    return wall;
  }, []);
  return (
    <group scale={[1 + 0.035 * Math.sin(t * 2), 1, 1]}>
      <mesh><shapeGeometry args={[shape]} /><ABSPlasticMaterial color="#D97880" /></mesh>
      <mesh position={[0.025, -0.045, 0.035]} scale={[0.78, 0.73, 1]}>
        <shapeGeometry args={[shape]} /><ABSPlasticMaterial color="#F8B56A" />
      </mesh>
      {Array.from({ length: 8 }, (_, i) => {
        const angle = i * Math.PI / 4 + t;
        return <mesh key={i} position={[0.16 + Math.cos(angle) * 0.18, -0.06 + Math.sin(angle) * 0.16, 0.13]}>
          <icosahedronGeometry args={[0.030 + 0.008 * (i % 2), 0]} />
          <ABSPlasticMaterial color={i % 2 ? "#4D784D" : "#A35732"} />
        </mesh>;
      })}
    </group>
  );
};

// Dos tramos de una cadena se separan para representar el corte de un enlace.
const ProteinDigestion: React.FC<{ t: number }> = ({ t }) => {
  const separation = interpolate(t, [0.7, 1.8], [0, 0.16], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
  return <group>
    {Array.from({ length: 8 }, (_, i) => (
      <mesh key={i} position={[(i - 3.5) * 0.13 + (i < 4 ? -separation : separation),
        0.065 * Math.sin(i * 1.8), 0.02]}>
        <sphereGeometry args={[0.095, 18, 12]} />
        <ABSPlasticMaterial color={i % 2 ? "#F8AC65" : "#F3D478"} />
      </mesh>
    ))}
    <mesh position={[0, 0.30 - 0.14 * Math.sin(Math.min(t / 1.8, 1) * Math.PI), 0]}>
      <torusGeometry args={[0.15, 0.055, 12, 24, Math.PI * 1.45]} />
      <ABSPlasticMaterial color="#58B6B1" />
    </mesh>
  </group>;
};

const GastricBarrier: React.FC<{ t: number; gradient: boolean }> = ({ t, gradient }) => (
  <group>
    {Array.from({ length: 8 }, (_, i) => (
      <group key={i} position={[(i - 3.5) * 0.16, -0.29, 0]}>
        <mesh scale={[0.084, 0.21, 0.10]}><sphereGeometry args={[1, 18, 16]} /><ABSPlasticMaterial color="#E58C96" /></mesh>
        <mesh position={[0, -0.045, 0.09]}><sphereGeometry args={[0.039, 16, 10]} /><ABSPlasticMaterial color="#934B75" /></mesh>
      </group>
    ))}
    <mesh position={[0, -0.016, 0]}><boxGeometry args={[1.29, 0.16, 0.25]} /><meshStandardMaterial color="#83DACB" transparent opacity={0.8} /></mesh>
    {gradient && Array.from({ length: 5 }, (_, i) => {
      const phase = (t * 0.45 + i / 5) % 1;
      return <mesh key={i} position={[(i - 2) * 0.21, 0.26 - phase * 0.27, 0.16]}>
        <sphereGeometry args={[0.035 * (1 - phase), 12, 8]} />
        <ABSPlasticMaterial color="#F8A24F" />
      </mesh>;
    })}
    {Array.from({ length: 12 }, (_, i) => (
      <mesh key={i} position={[(i % 6 - 2.5) * 0.20, 0.22 + Math.floor(i / 6) * 0.15 + 0.03 * Math.sin(t + i), 0.04]}>
        <sphereGeometry args={[0.025, 12, 8]} /><ABSPlasticMaterial color="#F5AA55" />
      </mesh>
    ))}
  </group>
);

const ShirusekaiCutawayBox: React.FC<{
  kind: CutawayMechanismKind;
  boxAccent?: string;
  t: number;
}> = ({ kind, boxAccent = "#E63946", t }) => {
  const wallH = useMemo(() => new RoundedBoxGeometry(1.66, 0.10, 1.14, 3, 0.03), []);
  const wallV = useMemo(() => new RoundedBoxGeometry(0.10, 1.56, 1.14, 3, 0.03), []);
  const wallBack = useMemo(() => new RoundedBoxGeometry(1.66, 1.56, 0.09, 3, 0.03), []);

  if (kind === "none") return null;

  return (
    <group position={[0.36, 0.84, -0.22]} rotation={[0, -0.15, 0]}>
      <mesh position={[0, -0.76, 0]} geometry={wallH} castShadow receiveShadow>
        <ABSPlasticMaterial color={boxAccent} />
      </mesh>
      <mesh position={[0, 0.76, 0]} geometry={wallH} castShadow>
        <ABSPlasticMaterial color={boxAccent} />
      </mesh>
      <mesh position={[-0.78, 0, 0]} geometry={wallV} castShadow>
        <ABSPlasticMaterial color={boxAccent} />
      </mesh>
      <mesh position={[0.78, 0, 0]} geometry={wallV} castShadow>
        <ABSPlasticMaterial color={boxAccent} />
      </mesh>
      <mesh position={[0, 0, -0.52]} geometry={wallBack} receiveShadow>
        <ABSPlasticMaterial color="#0F172A" roughness={0.42} />
      </mesh>

      {/* Tapa abatida en el suelo */}
      <mesh position={[0, -0.80, 0.94]} rotation={[0.12, 0, 0]} castShadow receiveShadow>
        <boxGeometry args={[1.58, 0.07, 0.82]} />
        <ABSPlasticMaterial color={boxAccent} />
      </mesh>

      <mesh position={[0.84, -0.35, 0.20]}>
        <boxGeometry args={[0.03, 0.24, 0.42]} />
        <meshBasicMaterial color="#F8FAFC" />
      </mesh>

      {kind === "gastric_proteins" && <ProteinDigestion t={t} />}
      {kind === "gastric_mixing" && <GastricMixing t={t} />}
      {(kind === "gastric_barrier" || kind === "gastric_gradient") && <GastricBarrier t={t} gradient={kind === "gastric_gradient"} />}

      {/* 1. FOCOS DEL CEREBRO APAGÁNDOSE POR ZONAS */}
      {kind === "brain_bulbs" && (
        <group position={[0, -0.02, -0.04]}>
          <group position={[0, 0.02, -0.28]}>
            <mesh position={[-0.22, 0, 0]} scale={[0.92, 1.05, 0.78]}>
              <sphereGeometry args={[0.44, 24, 20]} />
              <ABSPlasticMaterial color="#FB7185" roughness={0.38} />
            </mesh>
            <mesh position={[0.22, 0, 0]} scale={[0.92, 1.05, 0.78]}>
              <sphereGeometry args={[0.44, 24, 20]} />
              <ABSPlasticMaterial color="#F43F5E" roughness={0.38} />
            </mesh>
          </group>
          {Array.from({ length: 9 }).map((_, idx) => {
            const col = (idx % 3) - 1;
            const row = Math.floor(idx / 3) - 1;
            const isOff =
              (idx + Math.floor(t * 2.2)) % 3 === 0 ||
              idx > Math.max(2, 8 - Math.floor(t * 1.4));
            return (
              <group key={idx} position={[col * 0.39, row * 0.36, 0.16]}>
                <mesh position={[0, -0.08, 0]}>
                  <cylinderGeometry args={[0.044, 0.044, 0.075, 14]} />
                  <ABSPlasticMaterial color="#94A3B8" />
                </mesh>
                <mesh position={[0, 0.03, 0]}>
                  <sphereGeometry args={[0.092, 18, 16]} />
                  <ABSPlasticMaterial
                    color={isOff ? "#334155" : "#FEF08A"}
                    emissive={isOff ? "#000000" : "#FACC15"}
                    emissiveIntensity={isOff ? 0 : 1.45}
                  />
                </mesh>
              </group>
            );
          })}
        </group>
      )}

      {/* 2. SISTEMA GLINFÁTICO: MANGUERA DE AGUA BARRIENDO BASURA TÓXICA DEL CEREBRO */}
      {kind === "glymphatic_wash" && (
        <group position={[0, -0.02, 0]}>
          <group position={[0, -0.08, -0.22]}>
            <mesh position={[-0.22, 0, 0]} scale={[0.92, 1.0, 0.76]}>
              <sphereGeometry args={[0.42, 24, 20]} />
              <ABSPlasticMaterial color="#FDA4AF" roughness={0.34} />
            </mesh>
            <mesh position={[0.22, 0, 0]} scale={[0.92, 1.0, 0.76]}>
              <sphereGeometry args={[0.42, 24, 20]} />
              <ABSPlasticMaterial color="#FB7185" roughness={0.34} />
            </mesh>
          </group>
          {/* Boquilla/manguera azul arriba rociando chorros de limpieza */}
          <group position={[0, 0.56, 0.12]} rotation={[0, 0, Math.sin(t * 3.5) * 0.22]}>
            <mesh>
              <cylinderGeometry args={[0.08, 0.09, 0.22, 18]} />
              <ABSPlasticMaterial color="#0284C7" />
            </mesh>
            <mesh position={[0, -0.14, 0]} rotation={[Math.PI, 0, 0]}>
              <coneGeometry args={[0.11, 0.10, 18]} />
              <ABSPlasticMaterial color="#FACC15" />
            </mesh>
          </group>
          {/* Chorros de gotas azules limpiadoras */}
          {Array.from({ length: 12 }).map((_, i) => {
            const prog = (t * 1.9 + i * 0.085) % 1;
            const spreadX = Math.sin(i * 1.9 + t * 2) * (0.12 + prog * 0.42);
            return (
              <mesh key={`drop-${i}`} position={[spreadX, 0.38 - prog * 0.96, 0.16]}>
                <sphereGeometry args={[0.048, 12, 12]} />
                <ABSPlasticMaterial color="#38BDF8" emissive="#0EA5E9" emissiveIntensity={0.95} />
              </mesh>
            );
          })}
          {/* Cubitos oscuros/morados de "basura tóxica" siendo barridos hacia abajo */}
          {Array.from({ length: 6 }).map((_, ti) => {
            const fall = (t * 1.15 + ti * 0.17) % 1;
            const tx = (ti % 2 === 0 ? -1 : 1) * (0.18 + (ti % 3) * 0.13);
            return (
              <mesh
                key={`tox-${ti}`}
                position={[tx, 0.12 - fall * 0.74, 0.22]}
                rotation={[t * 3 + ti, t * 2, 0]}
              >
                <boxGeometry args={[0.095, 0.095, 0.095]} />
                <ABSPlasticMaterial
                  color="#6B21A8"
                  emissive="#A855F7"
                  emissiveIntensity={0.45 * (1 - fall)}
                />
              </mesh>
            );
          })}
        </group>
      )}

      {/* 3. OJOS PIERDEN ENFOQUE / MICROSUEÑOS INVOLUNTARIOS */}
      {kind === "eye_focus_glitch" && (
        <group position={[0, 0.02, 0.06]}>
          {[-0.36, 0.36].map((ex, idx) => {
            const droop = 0.25 + 0.45 * Math.abs(Math.sin(t * 2.6 + idx * 0.5));
            const driftX = Math.sin(t * 3.8 + idx * 2.1) * 0.065;
            return (
              <group key={idx} position={[ex, 0.08, 0]}>
                <mesh>
                  <sphereGeometry args={[0.27, 26, 22]} />
                  <ABSPlasticMaterial color="#FFFFFF" clearcoat={0.9} />
                </mesh>
                <mesh position={[driftX, -0.02, 0.24]}>
                  <sphereGeometry args={[0.10, 18, 16]} />
                  <ABSPlasticMaterial color="#2563EB" />
                </mesh>
                <mesh position={[driftX, -0.02, 0.29]}>
                  <sphereGeometry args={[0.055, 14, 14]} />
                  <meshBasicMaterial color="#090D16" />
                </mesh>
                {/* Párpado pesado cayendo */}
                <mesh position={[0, 0.14 - droop * 0.14, 0.08]} rotation={[0.35 + droop * 0.5, 0, 0]}>
                  <sphereGeometry args={[0.285, 24, 16, 0, Math.PI * 2, 0, Math.PI * 0.52]} />
                  <ABSPlasticMaterial color="#FDA4AF" />
                </mesh>
              </group>
            );
          })}
          {/* Mira/anillo de enfoque desalineándose abajo */}
          <mesh position={[Math.sin(t * 4.2) * 0.22, -0.44, 0.12]} rotation={[0, 0, t * 1.5]}>
            <torusGeometry args={[0.17, 0.022, 12, 28]} />
            <ABSPlasticMaterial color="#FACC15" emissive="#FACC15" emissiveIntensity={0.8} />
          </mesh>
        </group>
      )}

      {/* 4. RED DE NEURONAS Y CHISPAS SINÁPTICAS */}
      {kind === "neural_sparks" && (
        <group position={[0, 0, 0.06]}>
          {[
            [-0.44, 0.36],
            [0.44, 0.36],
            [0.0, 0.02],
            [-0.42, -0.36],
            [0.42, -0.36],
          ].map(([nx, ny], ni) => {
            const active = (ni + Math.floor(t * 3.2)) % 5 !== 0;
            return (
              <group key={ni}>
                <mesh position={[nx, ny, 0]}>
                  <sphereGeometry args={[0.125, 20, 18]} />
                  <ABSPlasticMaterial
                    color={active ? "#38BDF8" : "#475569"}
                    emissive={active ? "#38BDF8" : "#000000"}
                    emissiveIntensity={active ? 0.95 : 0}
                  />
                </mesh>
                {ni !== 2 && (
                  <mesh
                    position={[nx * 0.5, ny * 0.5, -0.04]}
                    rotation={[0, 0, Math.atan2(ny, nx) - Math.PI / 2]}
                  >
                    <cylinderGeometry args={[0.022, 0.022, 0.58, 12]} />
                    <ABSPlasticMaterial color="#94A3B8" />
                  </mesh>
                )}
              </group>
            );
          })}
          {[0, 1, 2, 3].map((pi) => {
            const targets = [
              [-0.44, 0.36],
              [0.44, 0.36],
              [-0.42, -0.36],
              [0.42, -0.36],
            ];
            const [tx, ty] = targets[pi];
            const u = (t * 2.4 + pi * 0.25) % 1;
            return (
              <mesh key={`pulse-${pi}`} position={[tx * u, ty * u, 0.08]}>
                <sphereGeometry args={[0.055, 14, 14]} />
                <ABSPlasticMaterial color="#FEF08A" emissive="#FACC15" emissiveIntensity={1.5} />
              </mesh>
            );
          })}
        </group>
      )}

      {/* 5. ENGRANAJES DEL RELOJ BIOLÓGICO */}
      {kind === "clock_gears" && (
        <group position={[0, 0, 0.08]}>
          {[
            { x: -0.26, y: 0.16, r: 0.30, c: "#FACC15", dir: 1 },
            { x: 0.28, y: -0.18, r: 0.26, c: "#38BDF8", dir: -1.15 },
          ].map((g, gi) => (
            <group key={gi} position={[g.x, g.y, 0]} rotation={[0, 0, t * 1.8 * g.dir]}>
              <mesh>
                <torusGeometry args={[g.r, 0.065, 14, 24]} />
                <ABSPlasticMaterial color={g.c} />
              </mesh>
              {Array.from({ length: 8 }).map((_, ti) => {
                const a = (ti / 8) * Math.PI * 2;
                return (
                  <mesh
                    key={ti}
                    position={[Math.cos(a) * (g.r + 0.06), Math.sin(a) * (g.r + 0.06), 0]}
                    rotation={[0, 0, a]}
                  >
                    <boxGeometry args={[0.09, 0.07, 0.08]} />
                    <ABSPlasticMaterial color={g.c} />
                  </mesh>
                );
              })}
            </group>
          ))}
        </group>
      )}

      {/* 6. ESCUDO CARDÍACO */}
      {kind === "heart_shield" && (
        <group position={[0, -0.02, 0]}>
          <mesh rotation={[0, 0, t * 1.2]}>
            <torusGeometry args={[0.52, 0.046, 16, 36]} />
            <ABSPlasticMaterial color="#38BDF8" emissive="#38BDF8" emissiveIntensity={0.65} />
          </mesh>
          <group scale={0.82 * (1 + 0.15 * Math.pow(Math.max(0, Math.sin(t * 8)), 3))}>
            <mesh position={[-0.14, 0.12, 0]}>
              <sphereGeometry args={[0.24, 20, 18]} />
              <ABSPlasticMaterial color="#FB7185" emissive="#E11D48" emissiveIntensity={0.4} />
            </mesh>
            <mesh position={[0.14, 0.12, 0]}>
              <sphereGeometry args={[0.24, 20, 18]} />
              <ABSPlasticMaterial color="#FB7185" emissive="#E11D48" emissiveIntensity={0.4} />
            </mesh>
            <mesh position={[0, -0.16, 0]} rotation={[Math.PI, 0, 0]}>
              <coneGeometry args={[0.36, 0.48, 20]} />
              <ABSPlasticMaterial color="#F43F5E" emissive="#E11D48" emissiveIntensity={0.4} />
            </mesh>
          </group>
        </group>
      )}

      {/* 7. CAPAS DE HAMBURGUESA FEYNMAN */}
      {kind === "burger_layers" && (
        <group position={[0, -0.06, 0.06]}>
          {(() => {
            const spread = 1 + 0.22 * Math.sin(t * 2.6);
            return (
              <>
                <mesh position={[0, -0.36 * spread, 0]} castShadow>
                  <cylinderGeometry args={[0.42, 0.38, 0.11, 28]} />
                  <ABSPlasticMaterial color="#D97706" />
                </mesh>
                <mesh position={[0, -0.16 * spread, 0]} castShadow>
                  <cylinderGeometry args={[0.44, 0.44, 0.12, 28]} />
                  <ABSPlasticMaterial color="#78350F" roughness={0.48} />
                </mesh>
                <mesh position={[0, 0.01 * spread, 0]} rotation={[0, 0.42, 0]} castShadow>
                  <boxGeometry args={[0.68, 0.045, 0.68]} />
                  <ABSPlasticMaterial color="#FACC15" />
                </mesh>
                <mesh position={[0, 0.15 * spread, 0]} castShadow>
                  <cylinderGeometry args={[0.46, 0.44, 0.075, 16]} />
                  <ABSPlasticMaterial color="#65A30D" />
                </mesh>
                <group position={[0, 0.26 * spread, 0]}>
                  <mesh castShadow>
                    <sphereGeometry args={[0.43, 26, 18, 0, Math.PI * 2, 0, Math.PI * 0.52]} />
                    <ABSPlasticMaterial color="#F59E0B" />
                  </mesh>
                </group>
              </>
            );
          })()}
        </group>
      )}

      {/* 8. PISTÓN DE PRESIÓN */}
      {kind === "pressure_piston" && (
        <group position={[0, 0, 0]}>
          <mesh>
            <cylinderGeometry args={[0.48, 0.48, 1.24, 28]} />
            <ABSPlasticMaterial color="#BAE6FD" transparent opacity={0.34} clearcoat={0.9} />
          </mesh>
          <mesh position={[0, 0.34 - 0.30 * Math.abs(Math.sin(t * 3.2)), 0]}>
            <cylinderGeometry args={[0.44, 0.44, 0.15, 26]} />
            <ABSPlasticMaterial color="#FACC15" />
          </mesh>
          {Array.from({ length: 10 }).map((_, idx) => {
            const px = Math.sin(t * 9 + idx * 1.7) * 0.30;
            const py = -0.44 + Math.abs(Math.cos(t * 11 + idx * 2.3)) * 0.36;
            return (
              <mesh key={idx} position={[px, py, 0.10]}>
                <sphereGeometry args={[0.062, 14, 14]} />
                <ABSPlasticMaterial color="#FB7185" emissive="#F43F5E" emissiveIntensity={0.7} />
              </mesh>
            );
          })}
        </group>
      )}
    </group>
  );
};

/* ------------------------------------------------------------------ */
/* 12 Mundos 3D Contextuales Ricos con Arquitectura y Profundidad      */
/* ------------------------------------------------------------------ */
const LivingToyEnvironment: React.FC<{
  worldKind: BlockyWorldKind;
  cutawayBackdrop: CutawayBackdropKind;
  hallucinationMode: boolean;
  palette: Palette;
  floorClutter: FloorClutterKind;
  seed: number;
  t: number;
}> = ({
  worldKind,
  cutawayBackdrop,
  hallucinationMode,
  palette,
  floorClutter,
  seed,
  t,
}) => {
  const houseBody = useMemo(() => new RoundedBoxGeometry(2.2, 1.95, 1.85, 3, 0.06), []);
  const labPanel = useMemo(() => new RoundedBoxGeometry(1.5, 3.8, 0.18, 3, 0.05), []);
  const deskBox = useMemo(() => new RoundedBoxGeometry(1.35, 0.78, 0.72, 3, 0.04), []);

  const showTown =
    worldKind === "sunny_town" ||
    (worldKind === "cutaway_toybox" && cutawayBackdrop === "town");
  const showLab =
    worldKind === "pastel_lab" ||
    (worldKind === "cutaway_toybox" && cutawayBackdrop === "lab");
  const showNight =
    worldKind === "night_dream" ||
    (worldKind === "cutaway_toybox" && cutawayBackdrop === "night");
  const showClinic =
    worldKind === "hospital_clinic" ||
    (worldKind === "cutaway_toybox" && cutawayBackdrop === "clinic");

  return (
    <group>
      {/* Suelo principal con recepción real de sombras */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow>
        <planeGeometry args={[56, 56]} />
        <meshStandardMaterial color={palette.groundMain} roughness={0.74} />
      </mesh>

      {/* Partículas ambientales sutiles de profundidad en todos los mundos */}
      {Array.from({ length: 14 }).map((_, i) => {
        const mx = (random(`${seed}-mx-${i}`) - 0.5) * 6.5;
        const mz = -1.2 - random(`${seed}-mz-${i}`) * 5.5;
        const my = 0.7 + ((random(`${seed}-my-${i}`) * 2.8 + t * 0.18) % 2.9);
        return (
          <mesh key={`mote-${i}`} position={[mx, my, mz]}>
            <sphereGeometry args={[0.022, 8, 8]} />
            <meshBasicMaterial color={palette.keyLight} transparent opacity={0.42} />
          </mesh>
        );
      })}

      {/* 1. PUEBLO SOLEADO RICO (Casas con ventanas/chimenea, farolas, valla, banca, árboles) */}
      {showTown && (
        <>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.008, 0.4]} receiveShadow>
            <planeGeometry args={[3.4, 28]} />
            <meshStandardMaterial color="#E2E8F0" roughness={0.62} />
          </mesh>
          {/* Vallas blancas laterales de jardín */}
          {[-2.1, 2.1].map((fx, sideIdx) =>
            [-1.8, -3.2, -4.6].map((fz, fi) => (
              <group key={`fence-${sideIdx}-${fi}`} position={[fx, 0.28, fz]}>
                <mesh castShadow>
                  <boxGeometry args={[0.08, 0.56, 1.15]} />
                  <ABSPlasticMaterial color="#F8FAFC" />
                </mesh>
              </group>
            ))
          )}
          {/* Farolas cálidas de parque */}
          {[-1.75, 1.75].map((lx, li) => (
            <group key={`lamp-${li}`} position={[lx, 0, -2.4 - li * 1.4]}>
              <mesh position={[0, 1.15, 0]} castShadow>
                <cylinderGeometry args={[0.05, 0.07, 2.3, 14]} />
                <ABSPlasticMaterial color="#1E293B" />
              </mesh>
              <mesh position={[0, 2.36, 0]}>
                <sphereGeometry args={[0.16, 18, 16]} />
                <ABSPlasticMaterial color="#FEF08A" emissive="#FACC15" emissiveIntensity={0.85} />
              </mesh>
            </group>
          ))}
          {[
            { x: -3.1, z: -5.0, c: "#60A5FA", roof: "#1E3A8A" },
            { x: 3.15, z: -5.5, c: "#FBBF24", roof: "#B45309" },
            { x: -3.2, z: -9.0, c: "#F472B6", roof: "#831843" },
            { x: 2.9, z: -9.6, c: "#34D399", roof: "#065F46" },
          ].map((h, i) => (
            <group key={i} position={[h.x, 0.96, h.z]}>
              <mesh geometry={houseBody} castShadow receiveShadow>
                <ABSPlasticMaterial color={h.c} roughness={0.36} />
              </mesh>
              <mesh position={[0, 1.40, 0]} rotation={[0, Math.PI / 4, 0]} castShadow>
                <coneGeometry args={[1.68, 1.08, 4]} />
                <ABSPlasticMaterial color={h.roof} roughness={0.44} />
              </mesh>
              <mesh position={[0, -0.26, 0.94]}>
                <boxGeometry args={[0.52, 0.88, 0.05]} />
                <ABSPlasticMaterial color="#FFFFFF" />
              </mesh>
              {[-0.58, 0.58].map((wx, wi) => (
                <mesh key={wi} position={[wx, 0.25, 0.94]}>
                  <boxGeometry args={[0.42, 0.42, 0.05]} />
                  <ABSPlasticMaterial color="#BAE6FD" emissive="#E0F2FE" emissiveIntensity={0.25} />
                </mesh>
              ))}
            </group>
          ))}
          {[
            [-2.4, -3.1],
            [2.45, -3.4],
            [-4.1, -2.3],
            [4.0, -2.6],
            [-1.9, -6.8],
            [1.95, -7.1],
          ].map(([tx, tz], idx) => (
            <group key={`tree-${idx}`} position={[tx, 0, tz]}>
              <mesh position={[0, 0.48, 0]} castShadow>
                <cylinderGeometry args={[0.12, 0.16, 0.96, 14]} />
                <ABSPlasticMaterial color="#78350F" />
              </mesh>
              <mesh position={[0, 1.36, 0]} castShadow>
                <sphereGeometry args={[0.70, 20, 18]} />
                <ABSPlasticMaterial color="#22C55E" />
              </mesh>
              <mesh position={[0.28, 1.12, 0.16]} castShadow>
                <sphereGeometry args={[0.46, 16, 14]} />
                <ABSPlasticMaterial color="#16A34A" />
              </mesh>
            </group>
          ))}
          {[-2.3, 0.5, 2.7].map((cx, idx) => (
            <group
              key={`cloud-${idx}`}
              position={[cx + Math.sin(t * 0.28 + idx) * 0.25, 4.1 + (idx % 2) * 0.42, -8.2]}
            >
              <mesh>
                <sphereGeometry args={[0.52, 16, 14]} />
                <meshBasicMaterial color="#FFFFFF" />
              </mesh>
              <mesh position={[0.42, -0.08, 0]}>
                <sphereGeometry args={[0.38, 16, 14]} />
                <meshBasicMaterial color="#FFFFFF" />
              </mesh>
              <mesh position={[-0.42, -0.08, 0]}>
                <sphereGeometry args={[0.38, 16, 14]} />
                <meshBasicMaterial color="#FFFFFF" />
              </mesh>
            </group>
          ))}
        </>
      )}

      {/* 2. CAMPUS UNIVERSITARIO (Stanford / Harvard / Estudios Científicos) */}
      {worldKind === "university_campus" && (
        <group>
          {/* Paseo central de piedra arenisca */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, 0]} receiveShadow>
            <planeGeometry args={[3.2, 24]} />
            <meshStandardMaterial color="#E7E5E4" roughness={0.68} />
          </mesh>
          {/* Edificio académico principal con columnas blancas y reloj en frontón */}
          <group position={[0, 1.65, -5.2]}>
            <mesh castShadow receiveShadow>
              <boxGeometry args={[6.4, 3.3, 1.4]} />
              <ABSPlasticMaterial color="#B45309" roughness={0.45} />
            </mesh>
            <mesh position={[0, 2.15, 0.1]} rotation={[0, Math.PI / 4, 0]} castShadow>
              <coneGeometry args={[3.1, 1.2, 4]} />
              <ABSPlasticMaterial color="#991B1B" />
            </mesh>
            {[-2.1, -0.75, 0.75, 2.1].map((cx, ci) => (
              <mesh key={ci} position={[cx, -0.1, 0.78]} castShadow>
                <cylinderGeometry args={[0.16, 0.18, 3.0, 20]} />
                <ABSPlasticMaterial color="#F8FAFC" />
              </mesh>
            ))}
            {/* Esfera de reloj de torre académica */}
            <mesh position={[0, 1.15, 0.76]} rotation={[Math.PI / 2, 0, 0]}>
              <cylinderGeometry args={[0.38, 0.38, 0.06, 28]} />
              <ABSPlasticMaterial color="#FEF9C3" emissive="#FEF08A" emissiveIntensity={0.35} />
            </mesh>
            <mesh position={[0, 0.0, 0.74]}>
              <boxGeometry args={[1.1, 1.5, 0.06]} />
              <ABSPlasticMaterial color="#451A03" />
            </mesh>
          </group>
          {/* Setos podados y farolas universitarias en plano medio */}
          {[-2.05, 2.05].map((sx, si) => (
            <group key={si}>
              <mesh position={[sx, 0.38, -2.5]} castShadow receiveShadow>
                <boxGeometry args={[0.9, 0.76, 3.2]} />
                <ABSPlasticMaterial color="#15803D" roughness={0.5} />
              </mesh>
              <mesh position={[sx * 0.85, 1.2, -1.6]} castShadow>
                <cylinderGeometry args={[0.05, 0.07, 2.4, 14]} />
                <ABSPlasticMaterial color="#0F172A" />
              </mesh>
              <mesh position={[sx * 0.85, 2.45, -1.6]}>
                <sphereGeometry args={[0.16, 16, 16]} />
                <ABSPlasticMaterial color="#FEF3C7" emissive="#FACC15" emissiveIntensity={0.9} />
              </mesh>
            </group>
          ))}
        </group>
      )}

      {/* 3. HABITACIÓN NOCTURNA / PESADILLA ("las paredes de su cuarto se mueven") */}
      {worldKind === "cozy_bedroom" && (
        <group>
          {/* Alfombra tejida acogedora bajo el protagonista */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.012, 0.1]} receiveShadow>
            <circleGeometry args={[1.85, 36]} />
            <meshStandardMaterial color="#1D4ED8" roughness={0.82} />
          </mesh>
          {/* Pared trasera y paredes laterales (se ondulan/inclinan si hallucinationMode=true) */}
          {(() => {
            const warp = hallucinationMode ? Math.sin(t * 4.2) * 0.09 : 0;
            return (
              <group rotation={[0, warp * 0.5, warp]}>
                <mesh position={[0, 2.1, -3.1]} receiveShadow>
                  <boxGeometry args={[7.4, 4.4, 0.22]} />
                  <ABSPlasticMaterial color={hallucinationMode ? "#311042" : "#1E293B"} roughness={0.55} />
                </mesh>
                <mesh position={[-3.3, 2.1, -0.6]} rotation={[0, Math.PI / 2, 0]} receiveShadow>
                  <boxGeometry args={[5.4, 4.4, 0.22]} />
                  <ABSPlasticMaterial color={hallucinationMode ? "#3B0764" : "#263449"} roughness={0.55} />
                </mesh>
                <mesh position={[3.3, 2.1, -0.6]} rotation={[0, Math.PI / 2, 0]} receiveShadow>
                  <boxGeometry args={[5.4, 4.4, 0.22]} />
                  <ABSPlasticMaterial color={hallucinationMode ? "#3B0764" : "#263449"} roughness={0.55} />
                </mesh>

                {/* Ventana nocturna con cielo estrellado y luna */}
                <group position={[0.0, 2.15, -2.95]}>
                  <mesh>
                    <boxGeometry args={[1.65, 1.55, 0.08]} />
                    <ABSPlasticMaterial color="#090D16" emissive="#1E1B4B" emissiveIntensity={0.65} />
                  </mesh>
                  <mesh position={[0.38, 0.34, 0.05]}>
                    <sphereGeometry args={[0.18, 18, 16]} />
                    <ABSPlasticMaterial color="#FEF08A" emissive="#FACC15" emissiveIntensity={1.1} />
                  </mesh>
                  <mesh position={[0, 0, 0.06]}>
                    <boxGeometry args={[1.72, 0.07, 0.06]} />
                    <ABSPlasticMaterial color="#F8FAFC" />
                  </mesh>
                  <mesh position={[0, 0, 0.06]}>
                    <boxGeometry args={[0.07, 1.62, 0.06]} />
                    <ABSPlasticMaterial color="#F8FAFC" />
                  </mesh>
                  {/* Ojos brillantes de "monstruo imaginario" si hay alucinación */}
                  {hallucinationMode && (
                    <group position={[-0.36, -0.25 + Math.sin(t * 6) * 0.05, 0.07]}>
                      <mesh position={[-0.10, 0, 0]}>
                        <sphereGeometry args={[0.048, 12, 12]} />
                        <ABSPlasticMaterial color="#EF4444" emissive="#EF4444" emissiveIntensity={1.8} />
                      </mesh>
                      <mesh position={[0.10, 0, 0]}>
                        <sphereGeometry args={[0.048, 12, 12]} />
                        <ABSPlasticMaterial color="#EF4444" emissive="#EF4444" emissiveIntensity={1.8} />
                      </mesh>
                    </group>
                  )}
                </group>

                {/* Cama 3D a la izquierda + Mesita con lámpara cálida a la derecha (visibles en encuadres medios y holandeses) */}
                <group position={[-1.24, 0.34, -1.52]} rotation={[0, 0.28, 0]}>
                  <mesh castShadow receiveShadow>
                    <boxGeometry args={[1.28, 0.36, 1.95]} />
                    <ABSPlasticMaterial color="#78350F" />
                  </mesh>
                  <mesh position={[0, 0.26, 0.05]} castShadow>
                    <boxGeometry args={[1.20, 0.22, 1.76]} />
                    <ABSPlasticMaterial color="#2563EB" />
                  </mesh>
                  <mesh position={[0, 0.42, -0.62]} castShadow>
                    <boxGeometry args={[0.84, 0.15, 0.42]} />
                    <ABSPlasticMaterial color="#F8FAFC" />
                  </mesh>
                  <mesh position={[0, 0.58, -0.90]} castShadow>
                    <boxGeometry args={[1.28, 0.88, 0.12]} />
                    <ABSPlasticMaterial color="#5C2808" />
                  </mesh>
                </group>

                {/* Mesita de noche y lámpara encendida */}
                <group position={[1.22, 0.44, -1.55]} rotation={[0, -0.26, 0]}>
                  <mesh castShadow receiveShadow>
                    <boxGeometry args={[0.76, 0.86, 0.66]} />
                    <ABSPlasticMaterial color="#78350F" />
                  </mesh>
                  <mesh position={[0, 0.56, 0]}>
                    <cylinderGeometry args={[0.05, 0.08, 0.28, 14]} />
                    <ABSPlasticMaterial color="#F59E0B" />
                  </mesh>
                  <mesh position={[0, 0.82, 0]}>
                    <coneGeometry args={[0.26, 0.32, 20]} />
                    <ABSPlasticMaterial color="#FEF3C7" emissive="#F59E0B" emissiveIntensity={1.05} />
                  </mesh>
                </group>
              </group>
            );
          })()}
        </group>
      )}

      {/* 4. CLÍNICA / SALA MÉDICA (Monitor ECG animado, camilla, portasueros, vitrina) */}
      {showClinic && (
        <group>
          <mesh position={[0, 2.1, -3.1]} receiveShadow>
            <boxGeometry args={[7.6, 4.4, 0.2]} />
            <ABSPlasticMaterial color="#F1F5F9" roughness={0.38} />
          </mesh>
          {/* Franja azul médica horizontal */}
          <mesh position={[0, 1.35, -2.98]}>
            <boxGeometry args={[7.5, 0.34, 0.04]} />
            <ABSPlasticMaterial color="#0284C7" />
          </mesh>
          {/* Emblema cruz médica limpia */}
          <group position={[0, 2.55, -2.96]}>
            <mesh>
              <boxGeometry args={[0.56, 0.18, 0.05]} />
              <ABSPlasticMaterial color="#EF4444" />
            </mesh>
            <mesh>
              <boxGeometry args={[0.18, 0.56, 0.05]} />
              <ABSPlasticMaterial color="#EF4444" />
            </mesh>
          </group>
          {/* Monitor de signos vitales ECG a la izquierda */}
          <group position={[-1.55, 0, -1.55]} rotation={[0, 0.32, 0]}>
            <mesh position={[0, 0.72, 0]} castShadow>
              <cylinderGeometry args={[0.06, 0.08, 1.44, 16]} />
              <ABSPlasticMaterial color="#94A3B8" />
            </mesh>
            <mesh position={[0, 1.52, 0]} castShadow>
              <boxGeometry args={[0.86, 0.62, 0.16]} />
              <ABSPlasticMaterial color="#1E293B" />
            </mesh>
            <mesh position={[0, 1.52, 0.09]}>
              <planeGeometry args={[0.74, 0.48]} />
              <meshBasicMaterial color="#022C22" />
            </mesh>
            {[-0.24, -0.12, 0.0, 0.12, 0.24].map((bx, bi) => {
              const bh = 0.08 + 0.26 * Math.abs(Math.sin(t * 6.5 - bi * 0.9));
              return (
                <mesh key={bi} position={[bx, 1.52, 0.10]}>
                  <boxGeometry args={[0.06, bh, 0.01]} />
                  <meshBasicMaterial color="#34D399" />
                </mesh>
              );
            })}
          </group>
          {/* Camilla médica y portasueros a la derecha */}
          <group position={[1.68, 0.45, -1.75]} rotation={[0, -0.25, 0]}>
            <mesh castShadow receiveShadow>
              <boxGeometry args={[1.15, 0.22, 1.85]} />
              <ABSPlasticMaterial color="#FFFFFF" />
            </mesh>
            <mesh position={[0, -0.22, 0]}>
              <boxGeometry args={[1.05, 0.24, 1.75]} />
              <ABSPlasticMaterial color="#64748B" />
            </mesh>
          </group>
        </group>
      )}

      {/* 5. COCINA / COMEDOR ("olvida qué comió hace 5 minutos" / Nutrición / Digestión) */}
      {worldKind === "kitchen_diner" && (
        <group>
          {/* Piso ajedrezado estilo diner retro */}
          {Array.from({ length: 16 }).map((_, ti) => {
            const tx = ((ti % 4) - 1.5) * 1.25;
            const tz = -Math.floor(ti / 4) * 1.15 + 0.5;
            return (
              <mesh
                key={`tile-${ti}`}
                rotation={[-Math.PI / 2, 0, 0]}
                position={[tx, 0.009, tz]}
                receiveShadow
              >
                <planeGeometry args={[1.22, 1.12]} />
                <meshStandardMaterial
                  color={(ti + Math.floor(ti / 4)) % 2 === 0 ? "#1E293B" : "#F8FAFC"}
                  roughness={0.55}
                />
              </mesh>
            );
          })}
          <mesh position={[0, 2.1, -3.1]} receiveShadow>
            <boxGeometry args={[7.6, 4.4, 0.2]} />
            <ABSPlasticMaterial color="#FEF3C7" roughness={0.45} />
          </mesh>
          {/* Repisa superior con frascos de colores */}
          <group position={[-0.95, 2.08, -2.92]}>
            <mesh castShadow>
              <boxGeometry args={[2.1, 0.09, 0.32]} />
              <ABSPlasticMaterial color="#78350F" />
            </mesh>
            {[-0.65, -0.2, 0.25, 0.7].map((jx, ji) => (
              <mesh key={ji} position={[jx, 0.20, 0]} castShadow>
                <cylinderGeometry args={[0.11, 0.11, 0.28, 16]} />
                <ABSPlasticMaterial
                  color={["#EF4444", "#FACC15", "#22C55E", "#3B82F6"][ji]}
                />
              </mesh>
            ))}
          </group>
          {/* Mostrador rojo y refrigerador celeste con manija cromada */}
          <mesh position={[-1.35, 0.56, -2.35]} geometry={deskBox} scale={[1.45, 1.15, 1.1]} castShadow receiveShadow>
            <ABSPlasticMaterial color="#DC2626" />
          </mesh>
          <group position={[1.65, 1.18, -2.35]}>
            <mesh castShadow receiveShadow>
              <boxGeometry args={[1.18, 2.36, 0.92]} />
              <ABSPlasticMaterial color="#bae6fd" clearcoat={0.85} />
            </mesh>
            <mesh position={[-0.42, 0.15, 0.48]}>
              <boxGeometry args={[0.06, 0.58, 0.06]} />
              <ABSPlasticMaterial color="#F8FAFC" />
            </mesh>
          </group>
          {/* Mesa lateral desplazada a la derecha para no cruzar la mano izquierda del personaje */}
          <group position={[1.48, 0, -1.05]} rotation={[0, -0.25, 0]}>
            <mesh position={[0, 0.76, 0]} castShadow receiveShadow>
              <cylinderGeometry args={[0.58, 0.58, 0.08, 26]} />
              <ABSPlasticMaterial color="#F8FAFC" />
            </mesh>
            <mesh position={[0, 0.38, 0]} castShadow>
              <cylinderGeometry args={[0.08, 0.16, 0.76, 16]} />
              <ABSPlasticMaterial color="#475569" />
            </mesh>
            <mesh position={[0, 0.83, 0]}>
              <cylinderGeometry args={[0.24, 0.20, 0.04, 22]} />
              <ABSPlasticMaterial color="#FACC15" />
            </mesh>
          </group>
          {/* Lámparas colgantes altas y separadas del sombrero */}
          {[-1.75, 1.75].map((lx, li) => (
            <group key={li} position={[lx, 3.18, -1.85]}>
              <mesh position={[0, 0.35, 0]}>
                <cylinderGeometry args={[0.015, 0.015, 0.7, 8]} />
                <meshBasicMaterial color="#1E293B" />
              </mesh>
              <mesh>
                <coneGeometry args={[0.30, 0.26, 20]} />
                <ABSPlasticMaterial color="#F97316" />
              </mesh>
              <mesh position={[0, -0.13, 0]}>
                <sphereGeometry args={[0.10, 14, 14]} />
                <ABSPlasticMaterial color="#FEF9C3" emissive="#FACC15" emissiveIntensity={1.1} />
              </mesh>
            </group>
          ))}
        </group>
      )}

      {/* 6. CUMBRE TORMENTOSA / FRÍO EXTREMO / MONTAÑA */}
      {worldKind === "storm_peak" && (
        <group>
          {[
            [-2.6, -4.4, 2.4],
            [2.7, -4.8, 2.8],
            [0.1, -6.8, 3.6],
            [-1.6, -2.6, 1.1],
            [1.8, -2.8, 1.2],
          ].map(([rx, rz, sc], ri) => (
            <group key={ri} position={[rx, 0, rz]}>
              <mesh position={[0, sc * 0.55, 0]} castShadow receiveShadow>
                <coneGeometry args={[sc * 0.78, sc * 1.45, 7]} />
                <ABSPlasticMaterial color="#334155" roughness={0.62} />
              </mesh>
              <mesh position={[0, sc * 1.02, 0]}>
                <coneGeometry args={[sc * 0.36, sc * 0.52, 7]} />
                <ABSPlasticMaterial color="#F8FAFC" roughness={0.4} />
              </mesh>
            </group>
          ))}
          {/* Torre meteorológica / pararrayos */}
          <group position={[1.65, 0, -2.1]}>
            <mesh position={[0, 1.35, 0]} castShadow>
              <cylinderGeometry args={[0.05, 0.14, 2.7, 12]} />
              <ABSPlasticMaterial color="#94A3B8" />
            </mesh>
            <mesh position={[0, 2.78, 0]}>
              <sphereGeometry args={[0.12, 16, 16]} />
              <ABSPlasticMaterial color="#38BDF8" emissive="#38BDF8" emissiveIntensity={1.3} />
            </mesh>
          </group>
        </group>
      )}

      {/* 7. OCÉANO ABISAL / PRESIÓN SUBMARINA */}
      {worldKind === "deep_ocean" && (
        <group>
          {/* Escotilla amarilla de submarino científico al fondo */}
          <group position={[1.45, 1.35, -4.2]} rotation={[0, -0.35, 0]}>
            <mesh castShadow>
              <sphereGeometry args={[1.15, 26, 22]} />
              <ABSPlasticMaterial color="#FACC15" roughness={0.32} />
            </mesh>
            <mesh position={[0, 0.1, 1.02]}>
              <torusGeometry args={[0.38, 0.07, 14, 28]} />
              <ABSPlasticMaterial color="#334155" />
            </mesh>
            <mesh position={[0, 0.1, 1.02]}>
              <circleGeometry args={[0.34, 24]} />
              <ABSPlasticMaterial color="#67E8F9" emissive="#22D3EE" emissiveIntensity={0.85} />
            </mesh>
          </group>
          {/* Corales bioluminiscentes y rocas marinas */}
          {[
            [-1.85, -1.8, "#F472B6"],
            [-1.25, -3.1, "#22D3EE"],
            [1.85, -2.1, "#A855F7"],
          ].map(([cx, cz, col], ci) => (
            <group key={ci} position={[Number(cx), 0.35, Number(cz)]}>
              <mesh castShadow>
                <cylinderGeometry args={[0.10, 0.18, 0.85, 14]} />
                <ABSPlasticMaterial color={String(col)} emissive={String(col)} emissiveIntensity={0.45} />
              </mesh>
            </group>
          ))}
          {/* Columnas de burbujas ascendentes */}
          {Array.from({ length: 16 }).map((_, bi) => {
            const bx = (random(`bub-x-${bi}`) - 0.5) * 4.6;
            const bz = -0.8 - random(`bub-z-${bi}`) * 4.2;
            const by = ((t * 0.95 + bi * 0.27) % 3.6);
            return (
              <mesh key={`bub-${bi}`} position={[bx, by, bz]}>
                <sphereGeometry args={[0.055, 12, 12]} />
                <ABSPlasticMaterial color="#CFFAFE" transparent opacity={0.55} clearcoat={1} />
              </mesh>
            );
          })}
        </group>
      )}

      {/* 8. LABORATORIO CIENTÍFICO COMPLETO (Mesas laterales, matraces brillantes, pantallas) */}
      {showLab && (
        <group>
          <group position={[0, 1.9, -2.9]}>
            {[-2.3, -0.77, 0.77, 2.3].map((px, idx) => (
              <mesh key={idx} position={[px, 0, 0]} geometry={labPanel} receiveShadow>
                <ABSPlasticMaterial color={idx % 2 === 0 ? "#2A3B5E" : "#344973"} roughness={0.35} />
              </mesh>
            ))}
            {/* Pantallas científicas luminosas en la pared */}
            {[-1.35, 1.35].map((sx, si) => (
              <group key={si} position={[sx, 0.55, 0.14]}>
                <mesh>
                  <boxGeometry args={[1.25, 0.76, 0.08]} />
                  <ABSPlasticMaterial color="#0F172A" />
                </mesh>
                <mesh position={[0, 0, 0.05]}>
                  <planeGeometry args={[1.10, 0.62]} />
                  <meshBasicMaterial color="#082F49" />
                </mesh>
                {[-0.32, -0.1, 0.12, 0.34].map((bx, bi) => (
                  <mesh
                    key={bi}
                    position={[bx, -0.1 + 0.08 * Math.sin(t * 4 + bi + si), 0.06]}
                  >
                    <boxGeometry args={[0.12, 0.24 + 0.16 * Math.abs(Math.cos(t * 3 + bi)), 0.01]} />
                    <meshBasicMaterial color={si === 0 ? "#38BDF8" : "#34D399"} />
                  </mesh>
                ))}
              </group>
            ))}
          </group>
          {/* Mesas de laboratorio con matraces brillantes a izquierda y derecha */}
          {[-1.72, 1.72].map((dx, di) => (
            <group key={di} position={[dx, 0.39, -1.45]} rotation={[0, di === 0 ? 0.28 : -0.28, 0]}>
              <mesh geometry={deskBox} castShadow receiveShadow>
                <ABSPlasticMaterial color="#E2E8F0" />
              </mesh>
              <mesh position={[0, 0.52, 0]} castShadow>
                <coneGeometry args={[0.16, 0.30, 20]} />
                <ABSPlasticMaterial
                  color={di === 0 ? "#38BDF8" : "#A855F7"}
                  emissive={di === 0 ? "#0284C7" : "#9333EA"}
                  emissiveIntensity={0.75}
                />
              </mesh>
            </group>
          ))}
        </group>
      )}

      {/* 9. ARENA CÓSMICA / OBSERVATORIO ESPACIAL */}
      {worldKind === "cosmic_arena" && (
        <group>
          {/* Plataforma sci-fi circular con anillo luminoso */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.015, 0]} receiveShadow>
            <circleGeometry args={[2.8, 40]} />
            <ABSPlasticMaterial color="#1E1B4B" roughness={0.35} />
          </mesh>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0]}>
            <ringGeometry args={[2.68, 2.82, 40]} />
            <meshBasicMaterial color="#38BDF8" />
          </mesh>
          <group position={[1.75, 3.1, -7.2]}>
            <mesh>
              <sphereGeometry args={[0.98, 28, 24]} />
              <ABSPlasticMaterial color="#F59E0B" />
            </mesh>
            <mesh rotation={[1.15, 0.25, t * 0.2]}>
              <torusGeometry args={[1.62, 0.12, 14, 42]} />
              <ABSPlasticMaterial color="#38BDF8" emissive="#0284C7" emissiveIntensity={0.4} />
            </mesh>
          </group>
          {/* Asteroides 3D flotantes a media altura */}
          {[
            [-2.1, 1.4, -3.4],
            [2.2, 1.7, -3.8],
            [-1.5, 2.6, -5.2],
          ].map(([ax, ay, az], ai) => (
            <mesh
              key={ai}
              position={[ax, ay + Math.sin(t * 1.4 + ai) * 0.14, az]}
              rotation={[t * 0.5, t * 0.7, 0]}
              castShadow
            >
              <dodecahedronGeometry args={[0.32, 0]} />
              <ABSPlasticMaterial color="#64748B" roughness={0.65} />
            </mesh>
          ))}
        </group>
      )}

      {/* 10. MUNDO ONÍRICO ENRIQUECIDO (Portales luminosos a altura de torso + relojes + camas) */}
      {showNight && (
        <group>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, 0]} receiveShadow>
            <circleGeometry args={[2.6, 36]} />
            <meshStandardMaterial color="#312E81" roughness={0.68} />
          </mesh>
          {/* Arcos/portales oníricos y relojes flotantes visibles a altura media detrás del muñeco */}
          {[-1.75, 1.75].map((px, pi) => (
            <group
              key={`portal-${pi}`}
              position={[px, 1.32 + Math.sin(t * 1.5 + pi) * 0.12, -2.65]}
              rotation={[0, pi === 0 ? 0.28 : -0.28, 0]}
            >
              <mesh castShadow>
                <torusGeometry args={[0.58, 0.075, 14, 32]} />
                <ABSPlasticMaterial color="#818CF8" emissive="#6366F1" emissiveIntensity={0.55} />
              </mesh>
              <mesh rotation={[Math.PI / 2, 0, 0]}>
                <cylinderGeometry args={[0.50, 0.50, 0.03, 28]} />
                <ABSPlasticMaterial color="#FEF9C3" transparent opacity={0.85} />
              </mesh>
              <mesh position={[0, 0.12, 0.03]} rotation={[0, 0, -t * (pi + 1.5)]}>
                <boxGeometry args={[0.035, 0.28, 0.02]} />
                <meshBasicMaterial color="#0F172A" />
              </mesh>
            </group>
          ))}
          <mesh position={[0.92, 2.75, -4.8]}>
            <sphereGeometry args={[0.34, 22, 18]} />
            <ABSPlasticMaterial color="#FEF08A" emissive="#FACC15" emissiveIntensity={0.95} />
          </mesh>
          {[
            [-0.98, 2.15, -3.2, 0.18],
            [1.05, 2.35, -3.6, -0.22],
          ].map(([bx, by, bz, rot], idx) => (
            <group
              key={`bed-${idx}`}
              position={[bx, by + Math.sin(t * 1.6 + idx) * 0.12, bz]}
              rotation={[0.16, rot, 0]}
              scale={0.78}
            >
              <mesh castShadow>
                <boxGeometry args={[1.35, 0.26, 0.85]} />
                <ABSPlasticMaterial color="#78350F" />
              </mesh>
              <mesh position={[0, 0.20, 0]}>
                <boxGeometry args={[1.28, 0.18, 0.80]} />
                <ABSPlasticMaterial color="#2563EB" />
              </mesh>
              <mesh position={[-0.44, 0.32, 0]}>
                <boxGeometry args={[0.32, 0.10, 0.62]} />
                <ABSPlasticMaterial color="#F8FAFC" />
              </mesh>
            </group>
          ))}
          {Array.from({ length: 32 }).map((_, i) => (
            <mesh
              key={`star-${i}`}
              position={[
                (random(`ns-x-${i}`) - 0.5) * 5.8,
                0.9 + random(`ns-y-${i}`) * 3.8,
                -3.4 - random(`ns-z-${i}`) * 3.8,
              ]}
            >
              <sphereGeometry args={[0.036, 8, 8]} />
              <meshBasicMaterial color="#FEF08A" />
            </mesh>
          ))}
        </group>
      )}

      {/* 11. CALLEJÓN DE LADRILLOS DE INVESTIGACIÓN */}
      {worldKind === "brick_alley" && (
        <group>
          {[-1.62, 1.62].map((wx, i) => (
            <group key={i} position={[wx, 2.0, -1.2]}>
              <mesh receiveShadow castShadow>
                <boxGeometry args={[0.62, 4.2, 9.5]} />
                <ABSPlasticMaterial color="#B45309" roughness={0.55} />
              </mesh>
              {[-1.2, -0.4, 0.4, 1.2].map((by, bi) => (
                <mesh key={bi} position={[wx < 0 ? 0.32 : -0.32, by, 0]}>
                  <boxGeometry args={[0.03, 0.06, 9.2]} />
                  <meshBasicMaterial color="#78350F" />
                </mesh>
              ))}
            </group>
          ))}
          {/* Farol cálido en la pared del callejón */}
          <mesh position={[-1.18, 2.35, -1.8]}>
            <sphereGeometry args={[0.15, 16, 16]} />
            <ABSPlasticMaterial color="#FEF08A" emissive="#FACC15" emissiveIntensity={1.1} />
          </mesh>
          <group position={[0, 1.35, -3.6]}>
            <mesh castShadow receiveShadow>
              <boxGeometry args={[2.15, 2.75, 0.14]} />
              <ABSPlasticMaterial color="#F1F5F9" />
            </mesh>
            <mesh position={[-0.65, -0.05, 0.10]}>
              <sphereGeometry args={[0.085, 16, 16]} />
              <ABSPlasticMaterial color="#F59E0B" clearcoat={0.8} />
            </mesh>
          </group>
        </group>
      )}

      {/* Utilería de suelo adicional */}
      {floorClutter === "parcel_box" && (
        <group position={[0.78, 0.28, -1.35]} rotation={[0, -0.38, 0]}>
          <mesh castShadow receiveShadow>
            <boxGeometry args={[0.62, 0.56, 0.62]} />
            <ABSPlasticMaterial color="#D97706" roughness={0.48} />
          </mesh>
          <mesh position={[0, 0.285, 0]}>
            <boxGeometry args={[0.63, 0.018, 0.13]} />
            <ABSPlasticMaterial color="#FDE68A" />
          </mesh>
          <mesh position={[0, 0.46 + Math.sin(t * 4) * 0.05, 0]} rotation={[0, t * 2.2, 0]}>
            <octahedronGeometry args={[0.11, 0]} />
            <ABSPlasticMaterial color="#FACC15" emissive="#FACC15" emissiveIntensity={1.1} />
          </mesh>
        </group>
      )}

      {floorClutter === "books_stack" && (
        <group position={[-0.86, 0.08, 0.38]} rotation={[0, 0.35, 0]}>
          {["#EF4444", "#3B82F6", "#FACC15"].map((bc, bi) => (
            <mesh key={bi} position={[0, bi * 0.11, 0]} rotation={[0, bi * 0.18, 0]} castShadow>
              <boxGeometry args={[0.44, 0.095, 0.34]} />
              <ABSPlasticMaterial color={bc} />
            </mesh>
          ))}
        </group>
      )}

      {floorClutter === "medical_kit" && (
        <group position={[0.86, 0.18, 0.35]} rotation={[0, -0.35, 0]}>
          <mesh castShadow>
            <boxGeometry args={[0.48, 0.34, 0.26]} />
            <ABSPlasticMaterial color="#F8FAFC" />
          </mesh>
          <mesh position={[0, 0, 0.135]}>
            <boxGeometry args={[0.18, 0.06, 0.02]} />
            <ABSPlasticMaterial color="#EF4444" />
          </mesh>
          <mesh position={[0, 0, 0.135]}>
            <boxGeometry args={[0.06, 0.18, 0.02]} />
            <ABSPlasticMaterial color="#EF4444" />
          </mesh>
        </group>
      )}

      {floorClutter === "cookies" &&
        [
          [-0.65, 0.55],
          [0.62, 0.48],
          [-0.35, 0.92],
          [0.44, 0.88],
        ].map(([gx, gz], i) => (
          <group key={i} position={[gx, 0.03, gz]}>
            <mesh castShadow>
              <cylinderGeometry args={[0.14, 0.14, 0.045, 18]} />
              <ABSPlasticMaterial color="#B45309" />
            </mesh>
          </group>
        ))}

      {floorClutter === "warning_sign" && (
        <group position={[-1.08, 0, -0.65]} rotation={[0, 0.28, 0]}>
          <mesh position={[0, 0.55, 0]} castShadow>
            <cylinderGeometry args={[0.04, 0.04, 1.1, 12]} />
            <ABSPlasticMaterial color="#78350F" />
          </mesh>
          <mesh position={[0, 1.12, 0]} castShadow>
            <boxGeometry args={[0.62, 0.62, 0.06]} />
            <ABSPlasticMaterial color="#FFFFFF" />
          </mesh>
          <mesh position={[0, 1.12, 0.035]}>
            <torusGeometry args={[0.20, 0.038, 12, 24]} />
            <meshBasicMaterial color="#EF4444" />
          </mesh>
        </group>
      )}

      {floorClutter === "sparks" &&
        Array.from({ length: 8 }).map((_, idx) => {
          const ang = (idx / 8) * Math.PI * 2 + t * 2.4;
          const rad = 0.72 + 0.18 * Math.sin(t * 5 + idx);
          return (
            <mesh
              key={idx}
              position={[
                Math.cos(ang) * rad,
                0.25 + ((t * 0.9 + idx * 0.21) % 1.4),
                Math.sin(ang) * rad,
              ]}
            >
              <octahedronGeometry args={[0.055, 0]} />
              <ABSPlasticMaterial color="#FDE047" emissive="#FACC15" emissiveIntensity={1.2} />
            </mesh>
          );
        })}

      {floorClutter === "snow" &&
        Array.from({ length: 20 }).map((_, idx) => {
          const sx = (random(`${seed}-sx-${idx}`) - 0.5) * 4.8;
          const sz = (random(`${seed}-sz-${idx}`) - 0.5) * 4.8;
          const sy = 3.6 - ((t * 0.85 + idx * 0.31) % 3.4);
          return (
            <mesh key={idx} position={[sx, sy, sz]}>
              <sphereGeometry args={[0.04, 10, 10]} />
              <meshBasicMaterial color="#FFFFFF" />
            </mesh>
          );
        })}
    </group>
  );
};

/* ------------------------------------------------------------------ */
/* Multicámara Cinematográfica 9:16 (16 Ángulos Reales Diferenciados)  */
/* ------------------------------------------------------------------ */
const ScholarCinematicCamera: React.FC<{
  move: BlockyCameraMove;
  dramaLevel: DramaLevel;
  isCutaway: boolean;
  punchIn: boolean;
  shake: number;
}> = ({ move, dramaLevel, isCutaway, punchIn, shake }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();
  const cam = useThree((s) => s.camera) as THREE.PerspectiveCamera;

  const p = interpolate(frame, [0, Math.max(1, durationInFrames - 1)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const e = p * p * (3 - 2 * p);
  // Empuje dramático medido en los primeros 0.35s cuando el beat es de tensión o clímax
  const snapPush =
    dramaLevel === "climax"
      ? interpolate(frame, [0, Math.round(fps * 0.32)], [0, 0.22], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      : dramaLevel === "tension"
      ? interpolate(frame, [0, Math.round(fps * 0.45)], [0, 0.11], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      : 0;

  let pos = new THREE.Vector3(0, 1.52, 4.15);
  let look = new THREE.Vector3(0, 1.24, 0);
  let fov = punchIn ? 38 : 42;
  let rollZ = 0;

  if (move === "cutaway_macro" && isCutaway) {
    // Acercamiento diagonal en 3/4 hacia el mecanismo interno de la maqueta @shirusekaii
    pos = new THREE.Vector3(0.72 - 0.24 * e, 1.38 + 0.08 * e, 4.45 - 0.55 * e);
    look = new THREE.Vector3(0.24, 0.96, -0.18);
    fov = 40;
  } else if (isCutaway || move === "cutaway_focus") {
    pos = new THREE.Vector3(-0.14 + 0.22 * e, 1.48, 5.75 - 0.45 * e);
    look = new THREE.Vector3(-0.02, 1.10, -0.10);
    fov = punchIn ? 40 : 44;
  } else if (move === "establishing_wide") {
    // Gran plano general con descenso de grúa mostrando toda la arquitectura del mundo
    pos = new THREE.Vector3(-0.95 + 0.65 * e, 2.38 - 0.52 * e, 5.85 - 0.95 * e);
    look = new THREE.Vector3(0, 1.25, -0.85);
    fov = 46;
  } else if (move === "side_tracking_left") {
    // Travelling lateral 3/4 desde la izquierda con fuerte paralaje del fondo
    pos = new THREE.Vector3(-2.15 + 0.35 * e, 1.46, 3.35 - 0.25 * e);
    look = new THREE.Vector3(0.08, 1.22, -0.35);
    fov = 42;
  } else if (move === "side_tracking_right") {
    // Travelling lateral 3/4 desde la derecha
    pos = new THREE.Vector3(2.15 - 0.35 * e, 1.48, 3.35 - 0.25 * e);
    look = new THREE.Vector3(-0.08, 1.22, -0.35);
    fov = 42;
  } else if (move === "isometric_diorama") {
    // Plano elevado tipo set de juguete LEGO / Diorama 3D
    pos = new THREE.Vector3(1.85 - 0.45 * e, 2.55 - 0.25 * e, 4.65 - 0.45 * e);
    look = new THREE.Vector3(0, 1.08, -0.45);
    fov = 41;
  } else if (move === "dutch_nightmare") {
    // Plano holandés inclinado para pesadillas, alucinaciones o giros de shock
    pos = new THREE.Vector3(-0.55 + 0.35 * e, 1.32, 3.65 - 0.55 * e);
    look = new THREE.Vector3(0, 1.34, -0.2);
    fov = 43;
    rollZ = 0.095 * Math.cos(e * Math.PI * 0.5) + 0.04;
  } else if (move === "extreme_closeup_eyes") {
    // Primerísimo plano expresivo al rostro y reacción emocional
    pos = new THREE.Vector3(-0.18 + 0.18 * e, 1.62, 2.78 - 0.22 * e);
    look = new THREE.Vector3(0, 1.50, 0);
    fov = 37;
  } else if (move === "close_emotion") {
    pos = new THREE.Vector3(0.24 - 0.24 * e, 1.56, 3.40 - 0.32 * e);
    look = new THREE.Vector3(0, 1.38, 0);
    fov = 39;
  } else if (move === "prop_pov") {
    pos = new THREE.Vector3(0.42 - 0.22 * e, 1.52, 3.95 - 0.38 * e);
    look = new THREE.Vector3(0.06, 1.28, 0.04);
    fov = 42;
  } else if (move === "dramatic_low") {
    pos = new THREE.Vector3(-0.62 + 0.32 * e, 0.74 + 0.08 * e, 3.72 - 0.35 * e);
    look = new THREE.Vector3(0, 1.36, -0.15);
    fov = 43;
  } else if (move === "orbit_reveal") {
    const a = -0.68 + 1.36 * e;
    pos = new THREE.Vector3(Math.sin(a) * 4.25, 1.58, Math.cos(a) * 4.25);
    look = new THREE.Vector3(0, 1.24, -0.25);
  } else if (move === "over_shoulder") {
    pos = new THREE.Vector3(-0.92 + 0.18 * e, 1.92 - 0.08 * e, 3.45 - 0.42 * e);
    look = new THREE.Vector3(0.18, 1.08, -1.25);
    fov = 44;
  } else if (move === "corridor_sneak") {
    pos = new THREE.Vector3(0.32 - 0.32 * e, 1.90 - 0.14 * e, 4.35 - 0.55 * e);
    look = new THREE.Vector3(0, 1.24, -0.45);
    fov = 42;
  } else if (move === "wide_town") {
    pos = new THREE.Vector3(-0.65 + 0.65 * e, 1.82, 5.25 - 0.60 * e);
    look = new THREE.Vector3(0, 1.22, -0.5);
    fov = 44;
  } else if (move === "pullback_loop") {
    pos = new THREE.Vector3(0, 1.50 + 0.35 * e, 3.55 + 1.55 * e);
    look = new THREE.Vector3(0, 1.24, -0.2);
  } else {
    pos = new THREE.Vector3(0.28 - 0.28 * e, 1.56 - 0.04 * e, 4.35 - 0.65 * e);
    look = new THREE.Vector3(0, 1.28, -0.15);
  }

  const t = frame / fps;
  pos.z -= snapPush;
  pos.x += Math.sin(t * 32) * 0.03 * shake;
  pos.y += Math.cos(t * 38) * 0.022 * shake;

  const fovAdjust =
    dramaLevel === "climax" ? -2.2 : dramaLevel === "tension" ? -1.2 : 0;
  cam.up.set(Math.sin(rollZ), Math.cos(rollZ), 0);
  cam.position.copy(pos);
  cam.fov = fov + fovAdjust;
  cam.near = 0.1;
  cam.far = 80;
  cam.lookAt(look);
  cam.updateProjectionMatrix();
  return null;
};

/* ------------------------------------------------------------------ */
/* Composición Principal BlockyScholarStage                            */
/* ------------------------------------------------------------------ */
export const BlockyScholarStage: React.FC<BlockyScholarStageProps> = ({
  worldKind = "sunny_town",
  cutawayBackdrop = "lab",
  emotion = "panic_shock",
  action = "hero_present",
  cameraMove = "hero_push",
  propKind = "none",
  cutawayKind = "none",
  floorClutter = "none",
  costume = "investigator",
  glassesMode,
  brickPlaque = "",
  overheadBadge = "",
  skyCallout = "",
  speaking = true,
  wordTimings,
  dramaLevel = "intrigue",
  hallucinationMode = false,
  blush = false,
  sweatDrop = false,
  lightningFlash = false,
  crowdCount = 1,
  punchIn = false,
  seed = 11,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const t = frame / fps;

  const isCutaway = cutawayKind !== "none" || worldKind === "cutaway_toybox";
  const effectiveWorld: BlockyWorldKind = isCutaway ? "cutaway_toybox" : worldKind;

  // Si es maqueta abierta, hereda paleta del backdrop contextual para no repetir siempre el mismo cielo celeste
  const paletteKey: BlockyWorldKind = isCutaway
    ? cutawayBackdrop === "lab"
      ? "pastel_lab"
      : cutawayBackdrop === "night"
      ? "night_dream"
      : cutawayBackdrop === "clinic"
      ? "hospital_clinic"
      : "cutaway_toybox"
    : effectiveWorld;
  const palette = PALETTES[paletteKey] || PALETTES.sunny_town;

  const resolvedGlasses: "on" | "lifted" | "none" =
    glassesMode ||
    (costume === "astronaut"
      ? "none"
      : emotion === "panic_shock" || emotion === "dizzy_tired" || emotion === "pain_ouch"
      ? "lifted"
      : "on");

  const flashAmt =
    lightningFlash && (t % 2.4) < 0.28
      ? interpolate(t % 2.4, [0, 0.08, 0.18, 0.28], [0, 1, 0.45, 0])
      : 0;

  const badgeIntro = spring({
    frame,
    fps,
    config: { damping: 15, stiffness: 170, mass: 0.6 },
  });

  const boxAccent =
    cutawayKind === "glymphatic_wash"
      ? "#0284C7"
      : cutawayKind === "neural_sparks"
      ? "#7C3AED"
      : cutawayKind === "clock_gears"
      ? "#D97706"
      : "#E63946";

  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(180deg, ${palette.skyTop} 0%, ${palette.skyBottom} 100%)`,
        fontFamily: "'Montserrat Black', 'Montserrat', sans-serif",
      }}
    >
      <style>{EDITORIAL_FONT_FACE_CSS}</style>

      <ThreeCanvas
        width={width}
        height={height}
        shadows={{ type: THREE.PCFSoftShadowMap }}
        gl={{
          antialias: true,
          alpha: true,
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 1.08,
          outputColorSpace: THREE.SRGBColorSpace,
        }}
        style={{ position: "absolute", inset: 0 }}
      >
        <fog attach="fog" args={[palette.fogColor, 10, 32]} />
        <ScholarCinematicCamera
          move={cameraMove}
          dramaLevel={dramaLevel}
          isCutaway={isCutaway}
          punchIn={punchIn}
          shake={flashAmt}
        />

        {/* Iluminación con contraste cinematográfico medido según tensión narrativa (`dramaLevel`) */}
        <hemisphereLight
          args={[
            palette.hemiSky,
            palette.hemiGround,
            dramaLevel === "climax" ? 0.72 : dramaLevel === "tension" ? 0.80 : 0.92,
          ]}
        />
        <directionalLight
          position={[4.4, 7.6, 5.2]}
          intensity={
            (dramaLevel === "climax" ? 2.75 : dramaLevel === "tension" ? 2.55 : 2.38) +
            flashAmt * 1.6
          }
          color={palette.keyLight}
          castShadow
          shadow-mapSize={[2048, 2048]}
          shadow-camera-left={-6.5}
          shadow-camera-right={6.5}
          shadow-camera-top={6.5}
          shadow-camera-bottom={-6.5}
          shadow-camera-near={0.5}
          shadow-camera-far={24}
          shadow-bias={-0.0005}
        />
        <directionalLight
          position={[-4.5, 4.2, -3.5]}
          intensity={dramaLevel === "climax" ? 2.25 : dramaLevel === "tension" ? 1.95 : 1.68}
          color={dramaLevel === "climax" ? "#FB7185" : palette.rimLight}
        />
        <pointLight
          position={[0, 1.55, 2.3]}
          intensity={dramaLevel === "climax" ? 0.82 : 0.68}
          distance={6.5}
          color="#FFFFFF"
        />

        <LivingToyEnvironment
          worldKind={effectiveWorld}
          cutawayBackdrop={cutawayBackdrop}
          hallucinationMode={hallucinationMode}
          palette={palette}
          floorClutter={floorClutter}
          seed={seed}
          t={t}
        />

        <ToyBrickHeroMascot
          emotion={emotion}
          action={isCutaway ? "point_cutaway" : action}
          propKind={isCutaway ? "none" : propKind}
          costume={costume}
          glassesMode={resolvedGlasses}
          speaking={speaking}
          wordTimings={wordTimings}
          blush={blush}
          sweatDrop={sweatDrop}
          position={
            isCutaway
              ? [-0.76, 0, 0.36]
              : cameraMove === "over_shoulder"
              ? [-0.36, 0, 0.35]
              : [0, 0, 0]
          }
          rotationY={
            isCutaway
              ? 0.28
              : cameraMove === "over_shoulder"
              ? Math.PI * 0.82
              : cameraMove === "side_tracking_left"
              ? -0.26
              : cameraMove === "side_tracking_right"
              ? 0.26
              : 0
          }
          scale={isCutaway ? 0.82 : 1.0}
        />

        {isCutaway && (
          <ShirusekaiCutawayBox
            kind={cutawayKind === "none" ? "brain_bulbs" : cutawayKind}
            boxAccent={boxAccent}
            t={t}
          />
        )}

        {!isCutaway &&
          crowdCount > 1 &&
          Array.from({ length: Math.min(9, crowdCount - 1) }).map((_, idx) => {
            const col = (idx % 3) - 1;
            const row = Math.floor(idx / 3) + 1;
            return (
              <ToyBrickHeroMascot
                key={idx}
                emotion="curious"
                action="hero_present"
                propKind="none"
                costume={costume}
                speaking={false}
                blush={false}
                sweatDrop={false}
                position={[col * 1.08 + (row % 2) * 0.2, 0, -row * 1.45 - 0.5]}
                scale={0.82}
                dimmed={idx === crowdCount - 2}
                phaseOffset={idx * 0.6}
              />
            );
          })}
      </ThreeCanvas>

      {flashAmt > 0.02 && (
        <AbsoluteFill
          style={{
            backgroundColor: "#FEF9C3",
            opacity: flashAmt * 0.24,
            pointerEvents: "none",
          }}
        />
      )}

      {/* Viñeta cinematográfica medida: guía la mirada al centro y suma atmósfera en giros de tensión sin oscurecer el arte */}
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          background:
            dramaLevel === "climax"
              ? "radial-gradient(ellipse 78% 72% at 50% 48%, rgba(0,0,0,0) 54%, rgba(6,9,18,0.34) 100%)"
              : dramaLevel === "tension"
              ? "radial-gradient(ellipse 82% 76% at 50% 48%, rgba(0,0,0,0) 58%, rgba(6,9,18,0.24) 100%)"
              : dramaLevel === "intrigue"
              ? "radial-gradient(ellipse 86% 80% at 50% 48%, rgba(0,0,0,0) 64%, rgba(6,9,18,0.16) 100%)"
              : "radial-gradient(ellipse 90% 84% at 50% 48%, rgba(0,0,0,0) 70%, rgba(6,9,18,0.10) 100%)",
        }}
      />

      {/* 1. Ladrillo 3D de Respaldo Académico */}
      {brickPlaque ? (
        <div
          style={{
            position: "absolute",
            top: "162px",
            left: "64px",
            transform: `scale(${interpolate(badgeIntro, [0, 1], [0.86, 1])})`,
            opacity: badgeIntro,
            background: "linear-gradient(180deg, #3B82F6 0%, #1D4ED8 100%)",
            border: "4px solid #0F172A",
            borderBottomWidth: "9px",
            borderRadius: "16px",
            padding: "10px 20px",
            boxShadow: "0 8px 20px rgba(15, 23, 42, 0.35)",
            display: "flex",
            alignItems: "center",
            gap: "10px",
            pointerEvents: "none",
          }}
        >
          <span
            style={{
              width: "12px",
              height: "12px",
              borderRadius: "999px",
              backgroundColor: "#FACC15",
              border: "2px solid #0F172A",
              display: "inline-block",
            }}
          />
          <span
            style={{
              fontSize: "23px",
              fontWeight: 900,
              letterSpacing: "1.1px",
              color: "#FFFFFF",
              textTransform: "uppercase",
              textShadow: "0 2px 0 #0F172A",
            }}
          >
            {brickPlaque}
          </span>
        </div>
      ) : null}

      {/* 2. Rótulo Minimalista en el Cielo para Maquetas Abiertas */}
      {skyCallout && isCutaway ? (
        <div
          style={{
            position: "absolute",
            top: brickPlaque ? "236px" : "176px",
            left: "68px",
            right: "165px",
            opacity: badgeIntro,
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              fontSize: "46px",
              fontWeight: 900,
              lineHeight: 1.06,
              letterSpacing: "-0.5px",
              color: "#FFFFFF",
              textTransform: "uppercase",
              WebkitTextStroke: "10px #0F172A",
              paintOrder: "stroke fill",
              textShadow: "0 6px 14px rgba(15, 23, 42, 0.42)",
            }}
          >
            {cutawayKind.startsWith("gastric_") ? "Modelo · " : ""}{skyCallout}
          </div>
        </div>
      ) : null}

      {/* 3. Dato Flotante Vectorial */}
      {overheadBadge
        ? (() => {
            const lowBadge = overheadBadge.toLowerCase();
            const iconKind: "clock" | "shield" | "thermo" | "bolt" =
              /hora|d[ií]a|minuto|segund/.test(lowBadge)
                ? "clock"
                : /viven|escudo|sobreviv|proteg/.test(lowBadge)
                ? "shield"
                : /°c|grado|sol|calor|fr[ií]o/.test(lowBadge)
                ? "thermo"
                : "bolt";
            const cleanBadgeText = overheadBadge
              .replace(/[^\p{L}\p{N}\s.,:%°/+xX-]/gu, "")
              .replace(/\s+/g, " ")
              .trim();
            const topPx =
              skyCallout && isCutaway
                ? brickPlaque
                  ? 304
                  : 244
                : brickPlaque
                ? 242
                : 176;

            return (
              <div
                style={{
                  position: "absolute",
                  top: `${topPx}px`,
                  left: "64px",
                  maxWidth: "820px",
                  transform: `scale(${interpolate(badgeIntro, [0, 1], [0.85, 1])})`,
                  opacity: badgeIntro,
                  background: "linear-gradient(180deg, #FFE600 0%, #FFB703 100%)",
                  border: "4px solid #0F172A",
                  borderBottomWidth: "9px",
                  borderRadius: "999px",
                  padding: "9px 22px",
                  boxShadow: "0 8px 20px rgba(15, 23, 42, 0.38)",
                  display: "inline-flex",
                  alignItems: "center",
                  gap: "11px",
                  pointerEvents: "none",
                }}
              >
                <svg width="28" height="28" viewBox="0 0 24 24" fill="none" style={{ flexShrink: 0 }}>
                  {iconKind === "clock" ? (
                    <>
                      <circle cx="12" cy="12" r="9.5" fill="#FFFFFF" stroke="#0F172A" strokeWidth="2.6" />
                      <path d="M12 7V12.2L15.6 14.4" stroke="#0F172A" strokeWidth="2.6" strokeLinecap="round" />
                    </>
                  ) : iconKind === "shield" ? (
                    <path
                      d="M12 2.5L19.5 5.8V11.6C19.5 16.4 16.2 20.3 12 21.6C7.8 20.3 4.5 16.4 4.5 11.6V5.8L12 2.5Z"
                      fill="#38BDF8"
                      stroke="#0F172A"
                      strokeWidth="2.5"
                    />
                  ) : iconKind === "thermo" ? (
                    <>
                      <rect x="9.5" y="3" width="5" height="12" rx="2.5" fill="#FFFFFF" stroke="#0F172A" strokeWidth="2.4" />
                      <circle cx="12" cy="17.2" r="4.2" fill="#EF4444" stroke="#0F172A" strokeWidth="2.4" />
                    </>
                  ) : (
                    <path
                      d="M13.5 2L5.5 13H11.5L10.2 22L18.5 10.8H12.6L13.5 2Z"
                      fill="#EF233C"
                      stroke="#0F172A"
                      strokeWidth="2.2"
                      strokeLinejoin="round"
                    />
                  )}
                </svg>
                <span
                  style={{
                    fontSize: "29px",
                    fontWeight: 900,
                    letterSpacing: "0.8px",
                    color: "#0F172A",
                    textTransform: "uppercase",
                  }}
                >
                  {cleanBadgeText}
                </span>
              </div>
            );
          })()
        : null}
    </AbsoluteFill>
  );
};
