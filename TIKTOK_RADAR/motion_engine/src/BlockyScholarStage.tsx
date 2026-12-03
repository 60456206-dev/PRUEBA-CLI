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
 * BlockyScholarStage · Motor 3D de Élite (Fusión @Sikelpa + @Chetitowcc + @martin_detective + @shirusekaii)
 * ========================================================================================================
 * 1. Protagonista mascota original "Toy-Brick" (100% IP propia):
 *    - Cabeza cilíndrica redondeada suave tipo malvavisco/vinilo con gorra multicolor de explorador + audífonos.
 *    - Rostro vectorial 3D curvo ultra-expresivo (cejas dinámicas, pupilas con doble brillo, rubor `///` estilo Chetito,
 *      gota de sudor animada, ojeras en fatiga y boca con dientes/lengua sincronizada al habla).
 *    - Torso y codos articulados en plástico ABS (`MeshPhysicalMaterial` clearcoat) + manos curvas en `C` estilo LEGO
 *      sosteniendo utilería física contextual (reloj despertador, lupa, rayo, corazón, hamburguesa, termómetro).
 * 2. Maquetas 3D Abiertas (`cutaway_toybox` estilo @shirusekaii):
 *    - Caja abierta con puerta abatible, contorno de tinta fina y analogías infantiles animadas (focos del cerebro
 *      apagándose por turnos, escudo desvía-rayos/ácido, capas de hamburguesa vs máquina, pistón de presión).
 * 3. Ladrillos 3D de Estudio Científico (`brickPlaque` estilo @Chetitowcc) y Medidores de Regla (`overheadBadge` estilo @martin_detective).
 */

export type BlockyWorldKind =
  | "sunny_town"
  | "pastel_lab"
  | "cutaway_toybox"
  | "cosmic_arena"
  | "night_dream"
  | "brick_alley";

export type BlockyEmotion =
  | "curious"
  | "happy"
  | "panic_shock"
  | "dizzy_tired"
  | "skeptical"
  | "pain_ouch"
  | "awe_sparkle"
  | "confident";

export type BlockyAction =
  | "hero_present"
  | "walk_story"
  | "panic_hands_head"
  | "hold_prop_closeup"
  | "point_cutaway"
  | "shiver_react"
  | "sleepwalk_awake"
  | "celebrate_loop";

export type BlockyCameraMove =
  | "hero_push"
  | "close_emotion"
  | "prop_pov"
  | "wide_town"
  | "cutaway_focus"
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
  | "mystery_box";

export type CutawayMechanismKind =
  | "none"
  | "brain_bulbs"
  | "heart_shield"
  | "burger_layers"
  | "pressure_piston";

export type FloorClutterKind = "cookies" | "warning_sign" | "sparks" | "snow" | "parcel_box" | "none";

export interface BlockyScholarStageProps {
  durationInFrames?: number;
  shotId?: string;
  worldKind?: BlockyWorldKind;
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
    skyTop: "#4A9FF5",
    skyBottom: "#C8E6FF",
    fogColor: "#B7DFFF",
    groundMain: "#6FD043",
    groundAlt: "#5BB832",
    keyLight: "#FFFDF7",
    rimLight: "#FFE066",
    hemiSky: "#8EC5FC",
    hemiGround: "#3B7A24",
    accent: "#FFB703",
  },
  pastel_lab: {
    skyTop: "#243352",
    skyBottom: "#3D527D",
    fogColor: "#2E3F63",
    groundMain: "#CBD5E1",
    groundAlt: "#94A3B8",
    keyLight: "#FFF8F0",
    rimLight: "#60A5FA",
    hemiSky: "#93C5FD",
    hemiGround: "#1E293B",
    accent: "#F472B6",
  },
  cutaway_toybox: {
    skyTop: "#55A6F8",
    skyBottom: "#DDF0FF",
    fogColor: "#CCE6FF",
    groundMain: "#78D64B",
    groundAlt: "#64C138",
    keyLight: "#FFFFFF",
    rimLight: "#FDE047",
    hemiSky: "#BAE6FD",
    hemiGround: "#3F6212",
    accent: "#EF4444",
  },
  cosmic_arena: {
    skyTop: "#0F1026",
    skyBottom: "#2D1B4E",
    fogColor: "#1D1436",
    groundMain: "#312E81",
    groundAlt: "#1E1B4B",
    keyLight: "#FEF9C3",
    rimLight: "#38BDF8",
    hemiSky: "#818CF8",
    hemiGround: "#090914",
    accent: "#FBBF24",
  },
  night_dream: {
    skyTop: "#172554",
    skyBottom: "#3B4C7A",
    fogColor: "#263763",
    groundMain: "#3F6212",
    groundAlt: "#365314",
    keyLight: "#FEF3C7",
    rimLight: "#60A5FA",
    hemiSky: "#93C5FD",
    hemiGround: "#1E293B",
    accent: "#FACC15",
  },
  brick_alley: {
    skyTop: "#7DD3FC",
    skyBottom: "#E0F2FE",
    fogColor: "#CBD5E1",
    groundMain: "#64748B",
    groundAlt: "#475569",
    keyLight: "#FFFBEB",
    rimLight: "#FDE047",
    hemiSky: "#BAE6FD",
    hemiGround: "#334155",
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
  roughness = 0.27,
  clearcoat = 0.44,
  emissive = "#000000",
  emissiveIntensity = 0,
  transparent = false,
  opacity = 1,
}) => (
  <meshPhysicalMaterial
    color={color}
    roughness={roughness}
    metalness={0.03}
    clearcoat={clearcoat}
    clearcoatRoughness={0.14}
    ior={1.48}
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

  if (kind === "none") return null;

  // Compensa la inclinación del antebrazo para que el accesorio siempre mire derecho a cámara
  const uprightX = -armPitch * 0.88;

  if (kind === "alarm_clock") {
    const ringShake = Math.sin(t * 36) * 0.12;
    return (
      <group position={[0, -0.04, 0.14]} rotation={[uprightX, -0.18, ringShake]}>
        <mesh position={[0, 0.10, 0]} geometry={clockBox} castShadow>
          <ABSPlasticMaterial color="#FACC15" />
        </mesh>
        {/* Esfera blanca frontal mirando a +Z */}
        <mesh position={[0, 0.10, 0.064]} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.105, 0.105, 0.016, 26]} />
          <meshBasicMaterial color="#FFFFFF" />
        </mesh>
        {/* Manecillas de hora y minutero */}
        <mesh position={[0, 0.125, 0.076]} rotation={[0, 0, -t * 4]}>
          <boxGeometry args={[0.015, 0.068, 0.008]} />
          <meshBasicMaterial color="#0F172A" />
        </mesh>
        <mesh position={[0.022, 0.10, 0.076]} rotation={[0, 0, Math.PI / 2 - 0.35]}>
          <boxGeometry args={[0.014, 0.052, 0.008]} />
          <meshBasicMaterial color="#EF4444" />
        </mesh>
        {/* Campanitas gemelas rojas arriba */}
        <mesh position={[-0.10, 0.27, 0]} rotation={[0, 0, 0.35]}>
          <sphereGeometry args={[0.058, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.6]} />
          <ABSPlasticMaterial color="#EF4444" />
        </mesh>
        <mesh position={[0.10, 0.27, 0]} rotation={[0, 0, -0.35]}>
          <sphereGeometry args={[0.058, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.6]} />
          <ABSPlasticMaterial color="#EF4444" />
        </mesh>
      </group>
    );
  }

  if (kind === "magnifying_glass") {
    return (
      <group position={[0, -0.02, 0.12]} rotation={[uprightX + 0.12, -0.22, 0.12]}>
        {/* Aro negro en el mismo plano XY que el lente */}
        <mesh position={[0, 0.24, 0]} rotation={[0, 0, 0]} castShadow>
          <torusGeometry args={[0.145, 0.026, 14, 28]} />
          <ABSPlasticMaterial color="#0F172A" roughness={0.2} />
        </mesh>
        {/* Cristal celeste traslúcido alineado con el aro */}
        <mesh position={[0, 0.24, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.135, 0.135, 0.016, 26]} />
          <ABSPlasticMaterial color="#7DD3FC" transparent opacity={0.58} clearcoat={0.95} />
        </mesh>
        {/* Brillo diagonal de cristal */}
        <mesh position={[-0.025, 0.25, 0.012]} rotation={[0, 0, 0.55]}>
          <boxGeometry args={[0.018, 0.14, 0.004]} />
          <meshBasicMaterial color="#FFFFFF" />
        </mesh>
        {/* Mango dorado */}
        <mesh position={[0, 0.02, 0]}>
          <cylinderGeometry args={[0.026, 0.030, 0.20, 14]} />
          <ABSPlasticMaterial color="#F59E0B" />
        </mesh>
      </group>
    );
  }

  if (kind === "lightning_orb") {
    const pulse = 1 + 0.14 * Math.sin(t * 14);
    return (
      <group position={[0, -0.04, 0.15]} rotation={[uprightX, 0, 0]} scale={pulse}>
        <mesh>
          <octahedronGeometry args={[0.15, 1]} />
          <ABSPlasticMaterial
            color="#38BDF8"
            emissive="#FDE047"
            emissiveIntensity={1.1}
          />
        </mesh>
      </group>
    );
  }

  if (kind === "heart_model") {
    const beat = 1 + 0.16 * Math.pow(Math.max(0, Math.sin(t * 8.5)), 3);
    return (
      <group position={[0, -0.02, 0.15]} rotation={[uprightX, -0.15, 0]} scale={beat}>
        <mesh position={[-0.055, 0.12, 0]}>
          <sphereGeometry args={[0.095, 18, 16]} />
          <ABSPlasticMaterial color="#FB7185" emissive="#E11D48" emissiveIntensity={0.45} />
        </mesh>
        <mesh position={[0.055, 0.12, 0]}>
          <sphereGeometry args={[0.095, 18, 16]} />
          <ABSPlasticMaterial color="#FB7185" emissive="#E11D48" emissiveIntensity={0.45} />
        </mesh>
        <mesh position={[0, 0.02, 0]} rotation={[Math.PI, 0, 0]}>
          <coneGeometry args={[0.145, 0.20, 18]} />
          <ABSPlasticMaterial color="#F43F5E" emissive="#E11D48" emissiveIntensity={0.45} />
        </mesh>
      </group>
    );
  }

  if (kind === "burger") {
    return (
      <group position={[0, -0.02, 0.16]} rotation={[uprightX, -0.15, 0]} scale={0.9}>
        <mesh position={[0, 0.0, 0]}>
          <cylinderGeometry args={[0.16, 0.14, 0.06, 22]} />
          <ABSPlasticMaterial color="#D97706" />
        </mesh>
        <mesh position={[0, 0.05, 0]}>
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
        <mesh position={[0, 0.13, 0]}>
          <sphereGeometry args={[0.16, 20, 14, 0, Math.PI * 2, 0, Math.PI * 0.52]} />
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

  // thermometer
  return (
    <group position={[0, -0.02, 0.14]} rotation={[uprightX, -0.12, -0.12]}>
      <mesh position={[0, 0.12, 0]} geometry={thermoTube}>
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
/* Rostro Vectorial 3D Curvo (Emociones @Sikelpa + @Chetitowcc)        */
/* ------------------------------------------------------------------ */
const BlockyExpressiveFace: React.FC<{
  emotion: BlockyEmotion;
  speaking: boolean;
  blush: boolean;
  sweatDrop: boolean;
  t: number;
}> = ({ emotion, speaking, blush, sweatDrop, t }) => {
  // Parpadeo natural determinista cada ~3.3s
  const blinkPhase = (t % 3.3) / 3.3;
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

  // Lip-sync determinista cuando habla o grita
  const talkWave = speaking
    ? 0.35 + 0.65 * Math.abs(Math.sin(t * 15.5) * Math.cos(t * 6.3))
    : 0;
  const mouthOpen =
    emotion === "panic_shock"
      ? Math.max(0.88, talkWave)
      : emotion === "pain_ouch"
      ? 0.72
      : emotion === "awe_sparkle"
      ? 0.62
      : speaking
      ? Math.max(0.22, talkWave * 0.78)
      : 0.16;

  const isSadOrFrown =
    emotion === "panic_shock" || emotion === "dizzy_tired" || emotion === "pain_ouch";

  const sweatY = 0.12 - ((t * 0.22) % 0.22);

  return (
    <group position={[0, 0.01, 0.286]}>
      {/* Ojeras suaves cuando lleva días sin dormir o agotado */}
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

      {/* Ojo Izquierdo y Derecho (Esclerótica blanca estilo Chetito en susto/asombro + pupila negra con doble brillo) */}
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
            {/* Pupila / Ojo clásico Sikelpa */}
            <mesh
              scale={[
                showWhiteSclera ? pupilScale * 0.62 : 0.82,
                showWhiteSclera ? baseEyeScaleY * pupilScale * 0.62 : baseEyeScaleY,
                1,
              ]}
              position={[0, 0, 0.005]}
            >
              <circleGeometry args={[0.046, 24]} />
              <meshBasicMaterial color="#090D16" />
            </mesh>
            {/* Doble puntito blanco de vida en los ojos */}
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
            {/* Ceja expresiva */}
            <mesh
              position={[0, browY, 0.006]}
              rotation={[0, 0, side * browTilt]}
            >
              <boxGeometry args={[0.082, 0.018, 0.008]} />
              <meshBasicMaterial color="#0F172A" />
            </mesh>
          </group>
        );
      })}

      {/* Rayitas de rubor `///` en las mejillas (firma visual @Chetitowcc) */}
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

      {/* Gota de sudor caricaturesca deslizándose */}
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

      {/* Boca expresiva con dientes blancos arriba y lengua coral (estilo Sikelpa MÁXIMO + Martin Detective) */}
      {mouthOpen > 0.24 ? (
        <group position={[0, -0.098, 0.004]}>
          <mesh scale={[1.15, 0.55 + mouthOpen * 0.65, 1]}>
            <circleGeometry args={[0.056, 24]} />
            <meshBasicMaterial color="#18090E" />
          </mesh>
          {/* Diente blanco superior */}
          <mesh position={[0, (0.55 + mouthOpen * 0.65) * 0.028, 0.002]}>
            <boxGeometry args={[0.076, 0.018, 0.004]} />
            <meshBasicMaterial color="#FFFFFF" />
          </mesh>
          {/* Lengua roja/coral inferior */}
          <mesh position={[0, -(0.55 + mouthOpen * 0.65) * 0.026, 0.002]} scale={[1, 0.65, 1]}>
            <circleGeometry args={[0.032, 18]} />
            <meshBasicMaterial color="#F43F5E" />
          </mesh>
        </group>
      ) : (
        /* Sonrisa limpia o mueca curva minimalista (estilo Sikelpa SEGURO) */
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
/* Protagonista Mascota Fijo "Toy-Brick" (Manos en C + Codos + Gorra)  */
/* ------------------------------------------------------------------ */
const ToyBrickHeroMascot: React.FC<{
  emotion: BlockyEmotion;
  action: BlockyAction;
  propKind: BlockyPropKind;
  costume: "investigator" | "explorer" | "sleep_subject" | "scientist" | "astronaut";
  glassesMode?: "on" | "lifted" | "none";
  speaking: boolean;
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
  const t = frame / fps + phaseOffset;

  const geoms = useMemo(() => {
    // Cabeza cilíndrica con domos biselados estilo malvavisco/minifigura original (sin botón LEGO)
    const pts: THREE.Vector2[] = [];
    const r = 0.285;
    const halfH = 0.255;
    const bev = 0.075;
    pts.push(new THREE.Vector2(0, -halfH));
    for (let i = 0; i <= 8; i++) {
      const a = -Math.PI / 2 + (i / 8) * (Math.PI / 2);
      pts.push(
        new THREE.Vector2(r - bev + Math.cos(a) * bev, -halfH + bev + Math.sin(a) * bev)
      );
    }
    for (let i = 0; i <= 8; i++) {
      const a = (i / 8) * (Math.PI / 2);
      pts.push(
        new THREE.Vector2(r - bev + Math.cos(a) * bev, halfH - bev + Math.sin(a) * bev)
      );
    }
    pts.push(new THREE.Vector2(0, halfH));
    const head = new THREE.LatheGeometry(pts, 36);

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

  // Colores icónicos de marca según rol (fusión Gelo + Sikelpa + Chetito)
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
    : "#EF233C";

  const pantsColor = dimmed
    ? "#334155"
    : costume === "astronaut"
    ? "#CBD5E1"
    : costume === "investigator"
    ? "#9B0E1A"
    : "#1E293B";
  const skinColor = dimmed ? "#94A3B8" : "#FFF3E6";

  // Cinemática elástica "Snappy + Overshoot"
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
      // Brazos extendidos al frente como sonámbulo despierto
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
  } else if (action === "panic_hands_head") {
    const jit = Math.sin(t * 18) * 0.06;
    bobY = Math.abs(Math.sin(t * 9)) * 0.05;
    bodyLeanX = -0.12;
    headPitch = -0.12;
    headYaw = 0.18 * Math.sin(t * 5.5);
    lShoulderX = -2.15 + jit;
    rShoulderX = -2.15 - jit;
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
    const sh = Math.sin(t * 32) * 0.045;
    bodyYaw = sh * 1.8;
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
      {/* Sombra de contacto suave en el piso */}
      <mesh position={[0, 0.012, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[0.48, 28]} />
        <meshBasicMaterial color="#090D16" transparent opacity={0.28} />
      </mesh>

      {/* Pelvis (altura 0.72m) */}
      <group position={[0, 0.72, 0]}>
        <mesh geometry={geoms.pelvis} castShadow receiveShadow>
          <ABSPlasticMaterial color={pantsColor} />
        </mesh>

        {/* Torso articulado + Hoodie */}
        <group position={[0, 0.08, 0]} rotation={[bodyLeanX, bodyYaw, 0]}>
          <mesh position={[0, 0.34, 0]} geometry={geoms.torso} castShadow receiveShadow>
            <ABSPlasticMaterial color={hoodieColor} />
          </mesh>

          {/* Detalles de Vestuario: Solapa/Corbata (Gelo Investigator), Pijama de Estrellas (Gelo Sleep) o Hoodie */}
          {costume === "investigator" || costume === "scientist" ? (
            <group position={[0, 0.44, 0.184]}>
              {/* Camisa blanca en V */}
              <mesh position={[0, 0.08, 0]} rotation={[0, 0, Math.PI]}>
                <coneGeometry args={[0.13, 0.24, 3]} />
                <meshBasicMaterial color="#FFFFFF" />
              </mesh>
              {/* Corbata carmesí/oscura */}
              <mesh position={[0, 0.02, 0.008]}>
                <boxGeometry args={[0.048, 0.24, 0.01]} />
                <ABSPlasticMaterial color={costume === "scientist" ? "#EF233C" : "#1E293B"} />
              </mesh>
            </group>
          ) : costume === "sleep_subject" ? (
            <group position={[0, 0.34, 0.184]}>
              {/* Botones centrales y estrellitas doradas de pijama (guiño Gelo sueño) */}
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
                <ABSPlasticMaterial color="#D90429" />
              </mesh>
              {[-0.065, 0.065].map((dx, idx) => (
                <mesh key={idx} position={[dx, 0.46, 0.186]}>
                  <cylinderGeometry args={[0.014, 0.014, 0.24, 10]} />
                  <ABSPlasticMaterial color="#FFFFFF" roughness={0.2} />
                </mesh>
              ))}
            </>
          )}

          {/* Cuello corto + Cabeza Cilíndrica Suave */}
          <mesh position={[0, 0.70, 0]}>
            <cylinderGeometry args={[0.13, 0.14, 0.10, 24]} />
            <ABSPlasticMaterial color={skinColor} />
          </mesh>

          <group position={[0, 0.96, 0]} rotation={[headPitch, headYaw, headRoll]}>
            <mesh geometry={geoms.head} castShadow receiveShadow>
              <ABSPlasticMaterial color={skinColor} roughness={0.24} clearcoat={0.5} />
            </mesh>

            {/* Rostro 2D/3D Curvo Hiper-Expresivo */}
            {!dimmed && (
              <BlockyExpressiveFace
                emotion={emotion}
                speaking={speaking}
                blush={blush}
                sweatDrop={sweatDrop}
                t={t}
              />
            )}

            {/* Lentes Redondos Dorados de Investigador con Reflejos `//` (Firma Gelo: sobre ojos o subidos a la frente en shock) */}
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
                    {/* Doble línea diagonal blanca de brillo en el cristal (`//`) */}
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
                {/* Puente central de los lentes */}
                <mesh position={[0, 0.01, 0]}>
                  <boxGeometry args={[0.052, 0.012, 0.01]} />
                  <meshBasicMaterial color="#0F172A" />
                </mesh>
              </group>
            )}

            {/* Sombrero Fedora Carmesí de Investigador Curioso (Identidad de Marca Propia inspirada en Gelo/Detective) */}
            {!dimmed && costume !== "astronaut" && (
              <group position={[0, 0.23, 0]} rotation={[-0.05, 0, 0]}>
                {/* Ala curva del sombrero */}
                <mesh position={[0, 0, 0]} castShadow>
                  <cylinderGeometry args={[0.44, 0.46, 0.032, 32]} />
                  <ABSPlasticMaterial color="#D90429" roughness={0.32} />
                </mesh>
                {/* Cinta negra elegante */}
                <mesh position={[0, 0.045, 0]}>
                  <cylinderGeometry args={[0.295, 0.305, 0.058, 28]} />
                  <ABSPlasticMaterial color="#0F172A" roughness={0.4} />
                </mesh>
                {/* Insignia dorada frontal sutil */}
                <mesh position={[0, 0.045, 0.302]}>
                  <boxGeometry args={[0.065, 0.038, 0.014]} />
                  <ABSPlasticMaterial color="#FACC15" />
                </mesh>
                {/* Copa biselada del sombrero */}
                <mesh position={[0, 0.135, 0]} castShadow>
                  <cylinderGeometry args={[0.255, 0.292, 0.16, 28]} />
                  <ABSPlasticMaterial color="#EF233C" roughness={0.3} />
                </mesh>
              </group>
            )}

            {/* Casco burbuja transparente si es astronauta */}
            {costume === "astronaut" && (
              <mesh position={[0, 0.02, 0]}>
                <sphereGeometry args={[0.39, 28, 24]} />
                <ABSPlasticMaterial color="#BAE6FD" transparent opacity={0.32} clearcoat={1} />
              </mesh>
            )}

            {/* Audífonos laterales oscuros */}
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

          {/* Brazo Izquierdo Articulado + Mano Curva en "C" Estilo LEGO */}
          <group position={[-0.42, 0.58, 0]} rotation={[lShoulderX, 0, lShoulderZ]}>
            <mesh position={[0, -0.14, 0]} geometry={geoms.upperArm} castShadow>
              <ABSPlasticMaterial color={hoodieColor} />
            </mesh>
            <group position={[0, -0.30, 0]} rotation={[lElbowX, 0, 0]}>
              <mesh position={[0, -0.13, 0]} geometry={geoms.foreArm} castShadow>
                <ABSPlasticMaterial color={hoodieColor} />
              </mesh>
              {/* Muñeca y Mano en C */}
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

          {/* Brazo Derecho Articulado + Mano Curva en "C" + Utilería */}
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
                {!dimmed && (
                  <HeldToyProp
                    kind={propKind}
                    t={t}
                    armPitch={rShoulderX + rElbowX}
                  />
                )}
              </group>
            </group>
          </group>
        </group>

        {/* Pierna Izquierda */}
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

        {/* Pierna Derecha */}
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
/* Maqueta 3D Abierta Estilo @shirusekaii (Cutaway Toy-Box Feynman)    */
/* ------------------------------------------------------------------ */
const ShirusekaiCutawayBox: React.FC<{
  kind: CutawayMechanismKind;
  t: number;
}> = ({ kind, t }) => {
  const wallH = useMemo(() => new RoundedBoxGeometry(1.64, 0.10, 1.12, 3, 0.03), []);
  const wallV = useMemo(() => new RoundedBoxGeometry(0.10, 1.54, 1.12, 3, 0.03), []);
  const wallBack = useMemo(() => new RoundedBoxGeometry(1.64, 1.54, 0.09, 3, 0.03), []);

  if (kind === "none") return null;

  return (
    <group position={[0.34, 0.84, -0.22]} rotation={[0, -0.14, 0]}>
      {/* Contorno limpio + Caja abierta roja estilo @shirusekaii calibrada a 9:16 */}
      <mesh position={[0, -0.76, 0]} geometry={wallH} castShadow receiveShadow>
        <ABSPlasticMaterial color="#E63946" />
      </mesh>
      <mesh position={[0, 0.76, 0]} geometry={wallH} castShadow>
        <ABSPlasticMaterial color="#E63946" />
      </mesh>
      <mesh position={[-0.77, 0, 0]} geometry={wallV} castShadow>
        <ABSPlasticMaterial color="#D62828" />
      </mesh>
      <mesh position={[0.77, 0, 0]} geometry={wallV} castShadow>
        <ABSPlasticMaterial color="#D62828" />
      </mesh>
      <mesh position={[0, 0, -0.52]} geometry={wallBack} receiveShadow>
        <ABSPlasticMaterial color="#0F172A" roughness={0.42} />
      </mesh>

      {/* Tapa frontal abatida en el suelo (firma exacta de @shirusekaii) */}
      <mesh position={[0, -0.80, 0.94]} rotation={[0.12, 0, 0]}>
        <boxGeometry args={[1.58, 0.07, 0.82]} />
        <ABSPlasticMaterial color="#EF4444" />
      </mesh>

      {/* Plaquita remachada blanca lateral */}
      <mesh position={[0.83, -0.35, 0.20]}>
        <boxGeometry args={[0.03, 0.24, 0.42]} />
        <meshBasicMaterial color="#F8FAFC" />
      </mesh>

      {/* 1. ANALOGÍA DE FOCOS DEL CEREBRO APAGÁNDOSE POR TURNOS (Privación de sueño / Neurociencia) */}
      {kind === "brain_bulbs" && (
        <group position={[0, -0.02, -0.04]}>
          {/* Cerebro caricaturesco de dos hemisferios acolchados con pliegues */}
          <group position={[0, 0.02, -0.28]}>
            <mesh position={[-0.22, 0, 0]} scale={[0.92, 1.05, 0.78]}>
              <sphereGeometry args={[0.44, 22, 18]} />
              <ABSPlasticMaterial color="#FB7185" roughness={0.38} />
            </mesh>
            <mesh position={[0.22, 0, 0]} scale={[0.92, 1.05, 0.78]}>
              <sphereGeometry args={[0.44, 22, 18]} />
              <ABSPlasticMaterial color="#F43F5E" roughness={0.38} />
            </mesh>
            {[
              [-0.28, 0.26],
              [0.28, 0.26],
              [-0.32, -0.18],
              [0.32, -0.18],
            ].map(([gx, gy], gi) => (
              <mesh key={gi} position={[gx, gy, 0.16]}>
                <sphereGeometry args={[0.18, 16, 14]} />
                <ABSPlasticMaterial color="#FDA4AF" roughness={0.36} />
              </mesh>
            ))}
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

      {/* 2. ESCUDO EXTERNO VS CORAZÓN / ÁCIDO (Contorneo de rayo o barrera mucosa) */}
      {kind === "heart_shield" && (
        <group position={[0, -0.02, 0]}>
          <mesh rotation={[0, 0, t * 1.2]}>
            <torusGeometry args={[0.52, 0.046, 16, 36]} />
            <ABSPlasticMaterial
              color="#38BDF8"
              emissive="#38BDF8"
              emissiveIntensity={0.65}
            />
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
          {[0, 1, 2, 3].map((k) => {
            const ang = t * 4.2 + k * (Math.PI / 2);
            return (
              <mesh key={k} position={[Math.cos(ang) * 0.54, Math.sin(ang) * 0.54, 0.08]}>
                <sphereGeometry args={[0.062, 14, 14]} />
                <ABSPlasticMaterial color="#FDE047" emissive="#FACC15" emissiveIntensity={1.4} />
              </mesh>
            );
          })}
        </group>
      )}

      {/* 3. CAPAS DE HAMBURGUESA FEYNMAN (@shirusekaii clásico explicando capas) */}
      {kind === "burger_layers" && (
        <group position={[0, -0.06, 0.06]}>
          {(() => {
            const spread = 1 + 0.22 * Math.sin(t * 2.6);
            return (
              <>
                {/* Pan inferior tostado */}
                <mesh position={[0, -0.36 * spread, 0]} castShadow>
                  <cylinderGeometry args={[0.42, 0.38, 0.11, 28]} />
                  <ABSPlasticMaterial color="#D97706" />
                </mesh>
                {/* Carne jugosa */}
                <mesh position={[0, -0.16 * spread, 0]} castShadow>
                  <cylinderGeometry args={[0.44, 0.44, 0.12, 28]} />
                  <ABSPlasticMaterial color="#78350F" roughness={0.48} />
                </mesh>
                {/* Queso cheddar en rombo */}
                <mesh position={[0, 0.01 * spread, 0]} rotation={[0, 0.42, 0]} castShadow>
                  <boxGeometry args={[0.68, 0.045, 0.68]} />
                  <ABSPlasticMaterial color="#FACC15" />
                </mesh>
                {/* Lechuga verde fresca */}
                <mesh position={[0, 0.15 * spread, 0]} castShadow>
                  <cylinderGeometry args={[0.46, 0.44, 0.075, 16]} />
                  <ABSPlasticMaterial color="#65A30D" />
                </mesh>
                {/* Domo redondeado de pan superior con ajonjolí */}
                <group position={[0, 0.26 * spread, 0]}>
                  <mesh castShadow>
                    <sphereGeometry args={[0.43, 26, 18, 0, Math.PI * 2, 0, Math.PI * 0.52]} />
                    <ABSPlasticMaterial color="#F59E0B" />
                  </mesh>
                  {[
                    [-0.14, 0.34, 0.16],
                    [0.14, 0.35, 0.14],
                    [0.0, 0.39, 0.08],
                    [-0.08, 0.30, 0.26],
                    [0.10, 0.29, 0.25],
                  ].map(([sx, sy, sz], si) => (
                    <mesh key={si} position={[sx, sy, sz]} rotation={[0.4, 0.2, 0]}>
                      <sphereGeometry args={[0.022, 10, 8]} />
                      <meshBasicMaterial color="#FEF9C3" />
                    </mesh>
                  ))}
                </group>
              </>
            );
          })()}
        </group>
      )}

      {/* 4. PISTÓN DE PRESIÓN (Estornudo / Fosa Abisal / Compresión Física) */}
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
/* Escenario Diurno / Laboratorio / Utilería de Suelo (@Sikelpa)       */
/* ------------------------------------------------------------------ */
const LivingToyEnvironment: React.FC<{
  worldKind: BlockyWorldKind;
  palette: Palette;
  floorClutter: FloorClutterKind;
  seed: number;
  t: number;
}> = ({ worldKind, palette, floorClutter, seed, t }) => {
  const houseBody = useMemo(() => new RoundedBoxGeometry(2.2, 1.9, 1.8, 3, 0.06), []);
  const labPanel = useMemo(() => new RoundedBoxGeometry(1.5, 3.6, 0.16, 3, 0.05), []);

  return (
    <group>
      {/* Suelo vibrante limpio */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow>
        <planeGeometry args={[48, 48]} />
        <meshStandardMaterial color={palette.groundMain} roughness={0.78} />
      </mesh>

      {/* Acera / Pasarela estilo @Sikelpa & @martin_detective en pueblo soleado */}
      {(worldKind === "sunny_town" || worldKind === "cutaway_toybox") && (
        <>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.008, 0.4]}>
            <planeGeometry args={[3.4, 26]} />
            <meshStandardMaterial color="#E2E8F0" roughness={0.65} />
          </mesh>
          {/* Casitas pastel y árboles redondeados al fondo */}
          {[
            { x: -3.2, z: -5.2, c: "#60A5FA", roof: "#1E3A8A" },
            { x: 3.3, z: -5.8, c: "#FBBF24", roof: "#B45309" },
            { x: -3.4, z: -9.4, c: "#F472B6", roof: "#831843" },
          ].map((h, i) => (
            <group key={i} position={[h.x, 0.95, h.z]}>
              <mesh geometry={houseBody}>
                <ABSPlasticMaterial color={h.c} roughness={0.38} />
              </mesh>
              <mesh position={[0, 1.38, 0]} rotation={[0, Math.PI / 4, 0]}>
                <coneGeometry args={[1.65, 1.05, 4]} />
                <ABSPlasticMaterial color={h.roof} roughness={0.45} />
              </mesh>
              <mesh position={[0, -0.25, 0.92]}>
                <boxGeometry args={[0.52, 0.88, 0.04]} />
                <ABSPlasticMaterial color="#FFFFFF" />
              </mesh>
            </group>
          ))}
          {/* Árboles de juguete estilo @shirusekaii / @martin_detective */}
          {[
            [-2.4, -3.2],
            [2.5, -3.5],
            [-4.2, -2.5],
            [4.1, -2.8],
          ].map(([tx, tz], idx) => (
            <group key={`tree-${idx}`} position={[tx, 0, tz]}>
              <mesh position={[0, 0.45, 0]}>
                <cylinderGeometry args={[0.12, 0.16, 0.9, 12]} />
                <ABSPlasticMaterial color="#78350F" />
              </mesh>
              <mesh position={[0, 1.32, 0]}>
                <sphereGeometry args={[0.68, 18, 16]} />
                <ABSPlasticMaterial color="#22C55E" />
              </mesh>
            </group>
          ))}
          {/* Nubes esponjosas 3D en el cielo */}
          {[-2.4, 0.6, 2.8].map((cx, idx) => (
            <group
              key={`cloud-${idx}`}
              position={[cx + Math.sin(t * 0.25 + idx) * 0.25, 4.2 + (idx % 2) * 0.45, -8.5]}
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

      {/* Pared de Bloques Pastel Biselados estilo @Chetitowcc en modo laboratorio */}
      {worldKind === "pastel_lab" && (
        <group position={[0, 1.8, -2.2]}>
          {[-2.3, -0.77, 0.77, 2.3].map((px, idx) => (
            <mesh key={idx} position={[px, 0, 0]} geometry={labPanel}>
              <ABSPlasticMaterial color={idx % 2 === 0 ? "#3B4E76" : "#475D8C"} roughness={0.35} />
            </mesh>
          ))}
          {/* Ladrillos decorativos 3D en la pared superior (firma chetito_es_4) */}
          <mesh position={[-0.85, 0.85, 0.14]}>
            <boxGeometry args={[1.15, 0.42, 0.14]} />
            <ABSPlasticMaterial color="#A855F7" />
          </mesh>
          <mesh position={[0.85, 0.85, 0.14]}>
            <boxGeometry args={[1.15, 0.42, 0.14]} />
            <ABSPlasticMaterial color="#38BDF8" />
          </mesh>
        </group>
      )}

      {/* Planeta con anillos y bloques flotantes en modo cósmico */}
      {worldKind === "cosmic_arena" && (
        <group position={[1.8, 3.4, -7.5]}>
          <mesh>
            <sphereGeometry args={[0.95, 24, 20]} />
            <ABSPlasticMaterial color="#F59E0B" />
          </mesh>
          <mesh rotation={[1.15, 0.25, 0]}>
            <torusGeometry args={[1.55, 0.11, 12, 36]} />
            <ABSPlasticMaterial color="#38BDF8" />
          </mesh>
        </group>
      )}

      {/* Escenario Nocturno Onírico con Camas Flotantes y Estrellas (Firma @Gelo2MC Sueños/Cerebro) */}
      {worldKind === "night_dream" && (
        <group>
          {/* Luna creciente luminosa en el cielo nocturno */}
          <mesh position={[0.92, 2.75, -4.8]}>
            <sphereGeometry args={[0.32, 20, 18]} />
            <ABSPlasticMaterial color="#FEF08A" emissive="#FACC15" emissiveIntensity={0.85} />
          </mesh>
          {[
            [-0.95, 2.15, -3.1, 0.18],
            [1.02, 2.38, -3.5, -0.22],
            [-0.12, 2.88, -4.6, 0.10],
          ].map(([bx, by, bz, rot], idx) => (
            <group
              key={`bed-${idx}`}
              position={[bx, by + Math.sin(t * 1.6 + idx) * 0.12, bz]}
              rotation={[0.14, rot, 0]}
              scale={0.78}
            >
              <mesh>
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
          {Array.from({ length: 26 }).map((_, i) => (
            <mesh
              key={`star-${i}`}
              position={[
                (random(`ns-x-${i}`) - 0.5) * 5.2,
                1.4 + random(`ns-y-${i}`) * 3.4,
                -3.8 - random(`ns-z-${i}`) * 3.5,
              ]}
            >
              <sphereGeometry args={[0.036, 8, 8]} />
              <meshBasicMaterial color="#FEF08A" />
            </mesh>
          ))}
        </group>
      )}

      {/* Callejón / Pasillo Estrecho de Ladrillos Rojos de Investigación (Firma @Gelo2MC "lo encontré") */}
      {worldKind === "brick_alley" && (
        <group>
          {[-1.56, 1.56].map((wx, i) => (
            <group key={i} position={[wx, 2.0, -1.2]}>
              <mesh>
                <boxGeometry args={[0.62, 4.2, 9.5]} />
                <ABSPlasticMaterial color="#B45309" roughness={0.58} />
              </mesh>
              {/* Relieve sutil de ladrillos en las paredes laterales */}
              {[ -1.2, -0.4, 0.4, 1.2 ].map((by, bi) => (
                <mesh key={bi} position={[wx < 0 ? 0.32 : -0.32, by, 0]}>
                  <boxGeometry args={[0.03, 0.06, 9.2]} />
                  <meshBasicMaterial color="#78350F" />
                </mesh>
              ))}
            </group>
          ))}
          {/* Puerta blanca misteriosa al fondo con pomo dorado */}
          <group position={[0, 1.35, -3.6]}>
            <mesh>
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

      {/* Caja de Paquete Misterioso adelante en el Camino (Firma @Gelo2MC "la caja") */}
      {floorClutter === "parcel_box" && (
        <group position={[0.78, 0.28, -1.35]} rotation={[0, -0.38, 0]}>
          <mesh castShadow>
            <boxGeometry args={[0.62, 0.56, 0.62]} />
            <ABSPlasticMaterial color="#D97706" roughness={0.48} />
          </mesh>
          {/* Cinta adhesiva cruzada dorada */}
          <mesh position={[0, 0.285, 0]}>
            <boxGeometry args={[0.63, 0.018, 0.13]} />
            <ABSPlasticMaterial color="#FDE68A" />
          </mesh>
          <mesh position={[0, 0.02, 0.312]}>
            <boxGeometry args={[0.13, 0.54, 0.015]} />
            <ABSPlasticMaterial color="#FDE68A" />
          </mesh>
          {/* Insignia luminosa de misterio sobre la caja */}
          <mesh position={[0, 0.46 + Math.sin(t * 4) * 0.05, 0]} rotation={[0, t * 2.2, 0]}>
            <octahedronGeometry args={[0.11, 0]} />
            <ABSPlasticMaterial color="#FACC15" emissive="#FACC15" emissiveIntensity={1.1} />
          </mesh>
        </group>
      )}

      {/* Utilería Contextual en el Piso (`Show, Don't Tell` estilo @Sikelpa) */}
      {floorClutter === "cookies" &&
        [
          [-0.65, 0.55],
          [0.62, 0.48],
          [-0.35, 0.92],
          [0.44, 0.88],
        ].map(([gx, gz], i) => (
          <group key={i} position={[gx, 0.03, gz]}>
            <mesh>
              <cylinderGeometry args={[0.14, 0.14, 0.045, 18]} />
              <ABSPlasticMaterial color="#B45309" />
            </mesh>
            <mesh position={[0.04, 0.026, 0.02]}>
              <sphereGeometry args={[0.022, 10, 10]} />
              <meshBasicMaterial color="#271206" />
            </mesh>
            <mesh position={[-0.04, 0.026, -0.03]}>
              <sphereGeometry args={[0.022, 10, 10]} />
              <meshBasicMaterial color="#271206" />
            </mesh>
          </group>
        ))}

      {floorClutter === "warning_sign" && (
        <group position={[-1.08, 0, -0.65]} rotation={[0, 0.28, 0]}>
          <mesh position={[0, 0.55, 0]}>
            <cylinderGeometry args={[0.04, 0.04, 1.1, 12]} />
            <ABSPlasticMaterial color="#78350F" />
          </mesh>
          <mesh position={[0, 1.12, 0]}>
            <boxGeometry args={[0.62, 0.62, 0.06]} />
            <ABSPlasticMaterial color="#FFFFFF" />
          </mesh>
          <mesh position={[0, 1.12, 0.035]}>
            <torusGeometry args={[0.20, 0.038, 12, 24]} />
            <meshBasicMaterial color="#EF4444" />
          </mesh>
          <mesh position={[0, 1.12, 0.038]} rotation={[0, 0, -Math.PI / 4]}>
            <boxGeometry args={[0.38, 0.048, 0.01]} />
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
              <ABSPlasticMaterial
                color="#FDE047"
                emissive="#FACC15"
                emissiveIntensity={1.2}
              />
            </mesh>
          );
        })}

      {floorClutter === "snow" &&
        Array.from({ length: 18 }).map((_, idx) => {
          const sx = (random(`${seed}-sx-${idx}`) - 0.5) * 4.5;
          const sz = (random(`${seed}-sz-${idx}`) - 0.5) * 4.5;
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
/* Cámara Cinematográfica 9:16                                         */
/* ------------------------------------------------------------------ */
const ScholarCinematicCamera: React.FC<{
  move: BlockyCameraMove;
  isCutaway: boolean;
  punchIn: boolean;
  shake: number;
}> = ({ move, isCutaway, punchIn, shake }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();
  const cam = useThree((s) => s.camera) as THREE.PerspectiveCamera;

  const p = interpolate(frame, [0, Math.max(1, durationInFrames - 1)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const e = p * p * (3 - 2 * p);

  let pos = new THREE.Vector3(0, 1.52, 4.15);
  let look = new THREE.Vector3(0, 1.24, 0);
  let fov = punchIn ? 38 : 42;

  if (isCutaway || move === "cutaway_focus") {
    // Encuadre 9:16 calibrado para ver protagonista completo a la izq + maqueta @shirusekaii completa a la der
    pos = new THREE.Vector3(-0.04 + 0.08 * e, 1.48, 5.85 - 0.40 * e);
    look = new THREE.Vector3(-0.04, 1.12, -0.08);
    fov = punchIn ? 40 : 44;
  } else if (move === "close_emotion") {
    pos = new THREE.Vector3(0.12 - 0.12 * e, 1.56, 3.45 - 0.30 * e);
    look = new THREE.Vector3(0, 1.38, 0);
    fov = 39;
  } else if (move === "prop_pov") {
    // Primer plano expresivo con aire superior libre para ladrillo académico + camas flotantes visibles detrás
    pos = new THREE.Vector3(0.22 - 0.12 * e, 1.54, 4.15 - 0.38 * e);
    look = new THREE.Vector3(0.04, 1.28, 0.04);
    fov = 42;
  } else if (move === "dramatic_low") {
    pos = new THREE.Vector3(0.38 - 0.22 * e, 0.86, 3.85 - 0.35 * e);
    look = new THREE.Vector3(0, 1.32, 0);
    fov = 42;
  } else if (move === "orbit_reveal") {
    const a = -0.48 + 0.96 * e;
    pos = new THREE.Vector3(Math.sin(a) * 4.15, 1.54, Math.cos(a) * 4.15);
    look = new THREE.Vector3(0, 1.24, 0);
  } else if (move === "over_shoulder") {
    // Plano 3ra persona sobre el hombro/espalda caminando hacia la caja misteriosa adelante (firma @Gelo2MC)
    pos = new THREE.Vector3(-0.82 + 0.14 * e, 1.92 - 0.08 * e, 3.45 - 0.42 * e);
    look = new THREE.Vector3(0.16, 1.06, -1.18);
    fov = 44;
  } else if (move === "corridor_sneak") {
    // Picado dramático en callejón de ladrillos con puerta al fondo y sombrero bajo Safe Zone
    pos = new THREE.Vector3(0.16 - 0.16 * e, 1.88 - 0.12 * e, 4.25 - 0.48 * e);
    look = new THREE.Vector3(0, 1.24, -0.35);
    fov = 42;
  } else if (move === "wide_town") {
    pos = new THREE.Vector3(-0.35 + 0.35 * e, 1.78, 5.15 - 0.55 * e);
    look = new THREE.Vector3(0, 1.22, -0.4);
    fov = 43;
  } else if (move === "pullback_loop") {
    pos = new THREE.Vector3(0, 1.52 + 0.28 * e, 3.65 + 1.35 * e);
    look = new THREE.Vector3(0, 1.26, 0);
  } else {
    // hero_push
    pos = new THREE.Vector3(0.18 - 0.18 * e, 1.56 - 0.04 * e, 4.35 - 0.65 * e);
    look = new THREE.Vector3(0, 1.28, 0);
  }

  const t = frame / fps;
  pos.x += Math.sin(t * 38) * 0.04 * shake;
  pos.y += Math.cos(t * 44) * 0.03 * shake;

  cam.position.copy(pos);
  cam.fov = fov;
  cam.near = 0.1;
  cam.far = 70;
  cam.lookAt(look);
  cam.updateProjectionMatrix();
  return null;
};

/* ------------------------------------------------------------------ */
/* Composición Principal BlockyScholarStage                            */
/* ------------------------------------------------------------------ */
export const BlockyScholarStage: React.FC<BlockyScholarStageProps> = ({
  worldKind = "sunny_town",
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
  const palette = PALETTES[effectiveWorld] || PALETTES.sunny_town;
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
        gl={{
          antialias: true,
          alpha: true,
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 1.08,
          outputColorSpace: THREE.SRGBColorSpace,
        }}
        style={{ position: "absolute", inset: 0 }}
      >
        <fog attach="fog" args={[palette.fogColor, 11, 34]} />
        <ScholarCinematicCamera
          move={cameraMove}
          isCutaway={isCutaway}
          punchIn={punchIn}
          shake={flashAmt}
        />

        {/* Iluminación de estudio vibrante tipo juguete ABS + Rim Light */}
        <hemisphereLight args={[palette.hemiSky, palette.hemiGround, 0.95]} />
        <directionalLight
          position={[4.2, 7.2, 5.4]}
          intensity={2.35 + flashAmt * 1.8}
          color={palette.keyLight}
        />
        <directionalLight
          position={[-4.5, 4.0, -3.5]}
          intensity={1.65}
          color={palette.rimLight}
        />
        <pointLight
          position={[0, 1.5, 2.2]}
          intensity={0.65}
          distance={6}
          color="#FFFFFF"
        />

        <LivingToyEnvironment
          worldKind={effectiveWorld}
          palette={palette}
          floorClutter={floorClutter}
          seed={seed}
          t={t}
        />

        {/* Protagonista: a la izquierda cuando señala la maqueta abierta, al centro en acción */}
        <ToyBrickHeroMascot
          emotion={emotion}
          action={isCutaway ? "point_cutaway" : action}
          propKind={isCutaway ? "none" : propKind}
          costume={costume}
          glassesMode={resolvedGlasses}
          speaking={speaking}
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
              : 0
          }
          scale={isCutaway ? 0.82 : 1.0}
        />

        {/* Maqueta Abierta @shirusekaii si el beat explica el mecanismo */}
        {isCutaway && (
          <ShirusekaiCutawayBox
            kind={cutawayKind === "none" ? "brain_bulbs" : cutawayKind}
            t={t}
          />
        )}

        {/* Multitud comparativa estilo escala real (ej: 9 de 10 sobreviven) */}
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

      {/* Destello limpio si hay descarga eléctrica */}
      {flashAmt > 0.02 && (
        <AbsoluteFill
          style={{
            backgroundColor: "#FEF9C3",
            opacity: flashAmt * 0.28,
            pointerEvents: "none",
          }}
        />
      )}

      {/* 1. Ladrillo 3D de Respaldo Académico (Estilo @Chetitowcc · Safe Zone Superior) */}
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

      {/* 2. Rótulo Minimalista de 2-3 Palabras en el Cielo para Maquetas Abiertas (Estilo @shirusekaii) */}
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
            {skyCallout}
          </div>
        </div>
      ) : null}

      {/* 3. Contador / Dato Flotante con Icono Vectorial Nítido (Estilo @martin_detective · Cero cajas ▯ de emoji) */}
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
                <svg
                  width="28"
                  height="28"
                  viewBox="0 0 24 24"
                  fill="none"
                  style={{ flexShrink: 0 }}
                >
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
