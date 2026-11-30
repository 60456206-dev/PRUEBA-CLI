import React from "react";
import {
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { EDITORIAL_FONT_FACE_CSS } from "./components/TactilePaperStage";

export type EdutainmentWorldKind =
  | "bio_cutaway"
  | "abyss_pressure"
  | "history_arena"
  | "machine_core"
  | "cosmos_planet";

export type EdutainmentSceneVariant =
  | "hook_danger"
  | "world_orbit"
  | "cutaway_scan"
  | "npc_closeup"
  | "macro_dive"
  | "analogy_action"
  | "critical_escalation"
  | "micro_detail"
  | "twist_reveal"
  | "mechanism_core"
  | "scale_compare"
  | "resolution_wide"
  | "loop_outro";

export interface Edutainment3DNpcStageProps {
  durationInFrames?: number;
  shotId?: string;
  worldKind?: EdutainmentWorldKind;
  sceneVariant?: EdutainmentSceneVariant;
  floatingMetric?: string;
  floatingLabel?: string;
  verificationBadge?: string;
  punchIn?: boolean;
  accentColor?: string;
}

interface WorldPalette {
  bgTop: string;
  bgMid: string;
  bgBottom: string;
  primary: string;
  secondary: string;
  rim: string;
  suitMain: string;
  suitTrim: string;
  floorGlow: string;
}

const WORLD_PALETTES: Record<EdutainmentWorldKind, WorldPalette> = {
  bio_cutaway: {
    bgTop: "#091428",
    bgMid: "#132342",
    bgBottom: "#050A14",
    primary: "#38BDF8",
    secondary: "#FF5A67",
    rim: "#7DD3FC",
    suitMain: "#1E3A8A",
    suitTrim: "#38BDF8",
    floorGlow: "rgba(56, 189, 248, 0.28)",
  },
  abyss_pressure: {
    bgTop: "#041A2E",
    bgMid: "#083352",
    bgBottom: "#020B14",
    primary: "#22D3EE",
    secondary: "#F59E0B",
    rim: "#A5F3FC",
    suitMain: "#0F4C5C",
    suitTrim: "#22D3EE",
    floorGlow: "rgba(34, 211, 238, 0.28)",
  },
  history_arena: {
    bgTop: "#1A110B",
    bgMid: "#2F1D12",
    bgBottom: "#0B0705",
    primary: "#F59E0B",
    secondary: "#EF4444",
    rim: "#FDE68A",
    suitMain: "#78350F",
    suitTrim: "#FBBF24",
    floorGlow: "rgba(245, 158, 11, 0.26)",
  },
  machine_core: {
    bgTop: "#0B1626",
    bgMid: "#172A45",
    bgBottom: "#060B14",
    primary: "#38BDF8",
    secondary: "#FB923C",
    rim: "#BAE6FD",
    suitMain: "#1E293B",
    suitTrim: "#FB923C",
    floorGlow: "rgba(251, 146, 60, 0.25)",
  },
  cosmos_planet: {
    bgTop: "#0E0924",
    bgMid: "#1E1442",
    bgBottom: "#05030E",
    primary: "#FBBF24",
    secondary: "#A855F7",
    rim: "#FDE68A",
    suitMain: "#E2E8F0",
    suitTrim: "#F59E0B",
    floorGlow: "rgba(168, 85, 247, 0.30)",
  },
};

/**
 * Escenario 3D Estilizado Fantástico con Personaje NPC 3D Animado (Clean 3D Cinema · 1080x1920).
 * Cumple la regla 90% Arte y Acción 3D / 10% Tipografía Flotante Verificada:
 * - Cero cajas ni tarjetas opacas que tapen el escenario.
 * - Personaje NPC 3D con iluminación volumétrica subsurface + especular, postura reactiva y corte transversal.
 * - Cámara orbital / dolly determinista y partículas en paralaje 3D.
 */
export const Edutainment3DNpcStage: React.FC<Edutainment3DNpcStageProps> = ({
  shotId = "SH03",
  worldKind = "bio_cutaway",
  sceneVariant = "cutaway_scan",
  floatingMetric = "",
  floatingLabel = "",
  punchIn = false,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const pal = WORLD_PALETTES[worldKind] || WORLD_PALETTES.bio_cutaway;
  const progress = interpolate(
    frame,
    [0, Math.max(1, durationInFrames - 1)],
    [0, 1],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  const introSpring = spring({
    frame,
    fps,
    config: { damping: 16, mass: 0.7, stiffness: 130 },
  });

  // Cinemática de cámara 3D según variante narrativa
  let camScaleStart = punchIn ? 1.16 : 1.02;
  let camScaleEnd = punchIn ? 1.28 : 1.14;
  let camYStart = 18;
  let camYEnd = -20;
  let orbitDeg = interpolate(progress, [0, 1], [-5, 6]);

  if (sceneVariant === "hook_danger") {
    camScaleStart = 1.04;
    camScaleEnd = 1.22;
    camYStart = 28;
    camYEnd = -16;
  } else if (sceneVariant === "npc_closeup" || sceneVariant === "micro_detail") {
    camScaleStart = 1.24;
    camScaleEnd = 1.36;
    camYStart = 82;
    camYEnd = 46;
  } else if (sceneVariant === "scale_compare" || sceneVariant === "resolution_wide") {
    camScaleStart = 0.94;
    camScaleEnd = 1.04;
    camYStart = -18;
    camYEnd = 10;
  } else if (sceneVariant === "loop_outro") {
    camScaleStart = 1.12;
    camScaleEnd = 0.96;
    camYStart = 0;
    camYEnd = 24;
    orbitDeg = interpolate(progress, [0, 1], [6, 0]);
  } else if (sceneVariant === "twist_reveal") {
    orbitDeg = interpolate(progress, [0, 1], [-12, 12]);
    camScaleStart = 1.08;
    camScaleEnd = 1.20;
  }

  const camScale = interpolate(progress, [0, 1], [camScaleStart, camScaleEnd]);
  const camY = interpolate(progress, [0, 1], [camYStart, camYEnd]);
  const camX = 16 * Math.sin(progress * Math.PI * 1.4);

  // Cinemática del NPC 3D (respiración, flotación/tensión, brazos articulados y parpadeo natural)
  const tSec = frame / fps;
  const npcHoverY =
    worldKind === "cosmos_planet" || worldKind === "abyss_pressure"
      ? 18 * Math.sin(tSec * 2.4)
      : 7 * Math.sin(tSec * 3.1);
  const armRaise =
    sceneVariant === "hook_danger" ||
    sceneVariant === "critical_escalation" ||
    sceneVariant === "twist_reveal"
      ? 26 + 10 * Math.sin(tSec * 5.2)
      : 10 + 7 * Math.sin(tSec * 2.6);
  const headTilt = 4.5 * Math.sin(tSec * 2.1);
  const isBlinking = frame % 68 >= 64;
  const eyeScaleY = isBlinking ? 0.14 : 1.0;

  // Escáner de corte transversal 3D (activo en cutaway_scan, bio_cutaway, micro_detail, mechanism_core)
  const showCutaway =
    sceneVariant === "cutaway_scan" ||
    sceneVariant === "macro_dive" ||
    sceneVariant === "micro_detail" ||
    sceneVariant === "mechanism_core" ||
    sceneVariant === "twist_reveal";
  const scanY = interpolate(
    (frame % 72) / 71,
    [0, 0.5, 1],
    [600, 980, 600]
  );

  const uid = `npc3d-${shotId}-${worldKind}`;
  const hasFloatingText = Boolean(
    (floatingMetric && floatingMetric.trim()) ||
      (floatingLabel && floatingLabel.trim())
  );
  const metricOpacity = interpolate(introSpring, [0, 1], [0, 1]);
  const metricTranslateY = interpolate(introSpring, [0, 1], [-18, 0]);

  return (
    <div
      style={{
        position: "relative",
        width: "1080px",
        height: "1920px",
        overflow: "hidden",
        background: `linear-gradient(180deg, ${pal.bgTop} 0%, ${pal.bgMid} 52%, ${pal.bgBottom} 100%)`,
        perspective: "1200px",
        fontFamily: "'Montserrat Black', 'Montserrat', sans-serif",
      }}
    >
      <style>{EDITORIAL_FONT_FACE_CSS}</style>

      {/* Luz volumétrica superior (God-rays de estudio Unreal/Pixar) */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: `radial-gradient(ellipse 68% 48% at ${50 + orbitDeg * 0.8}% 28%, ${pal.primary}33 0%, transparent 72%)`,
          pointerEvents: "none",
        }}
      />

      {/* Escena 3D principal con cámara orbital y paralaje */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          transformStyle: "preserve-3d",
          transform: `translate3d(${camX.toFixed(2)}px, ${camY.toFixed(2)}px, 0) scale(${camScale.toFixed(4)}) rotateY(${orbitDeg.toFixed(2)}deg)`,
          transformOrigin: "540px 840px",
        }}
      >
        <svg width="1080" height="1920" viewBox="0 0 1080 1920">
          <defs>
            {/* Sombreado 3D Subsurface para cabeza/piel porcelana estilizada del NPC */}
            <radialGradient id={`${uid}-head`} cx="36%" cy="30%" r="68%">
              <stop offset="0%" stopColor="#FFFFFF" />
              <stop offset="42%" stopColor="#E2E8F0" />
              <stop offset="82%" stopColor="#94A3B8" />
              <stop offset="100%" stopColor={pal.rim} />
            </radialGradient>

            {/* Sombreado cilíndrico 3D del traje del NPC */}
            <linearGradient id={`${uid}-suit`} x1="12%" y1="10%" x2="88%" y2="92%">
              <stop offset="0%" stopColor={pal.rim} stopOpacity="0.95" />
              <stop offset="22%" stopColor={pal.suitMain} />
              <stop offset="78%" stopColor="#090F1C" />
              <stop offset="100%" stopColor={pal.secondary} stopOpacity="0.85" />
            </linearGradient>

            {/* Núcleo energético / anatómico interno 3D */}
            <radialGradient id={`${uid}-core`} cx="50%" cy="50%" r="55%">
              <stop offset="0%" stopColor="#FFFFFF" />
              <stop offset="35%" stopColor={pal.secondary} />
              <stop offset="75%" stopColor={pal.primary} stopOpacity="0.7" />
              <stop offset="100%" stopColor={pal.primary} stopOpacity="0" />
            </radialGradient>

            {/* Sombra de contacto suave en el suelo del diorama 3D */}
            <radialGradient id={`${uid}-shadow`} cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="rgba(2, 6, 14, 0.82)" />
              <stop offset="65%" stopColor="rgba(2, 6, 14, 0.32)" />
              <stop offset="100%" stopColor="rgba(2, 6, 14, 0)" />
            </radialGradient>
          </defs>

          {/* Fondo arquitectónico / orgánico 3D según el pilar */}
          {worldKind === "cosmos_planet" ? (
            <g>
              <circle
                cx={540 - orbitDeg * 6}
                cy={520}
                r={340}
                fill="none"
                stroke={pal.primary}
                strokeWidth="3"
                strokeOpacity="0.28"
              />
              <ellipse
                cx={540 - orbitDeg * 5}
                cy={520}
                rx={470}
                ry={125}
                fill="none"
                stroke={pal.secondary}
                strokeWidth="12"
                strokeOpacity="0.34"
                transform={`rotate(${-14 + progress * 8} 540 520)`}
              />
              <circle
                cx={540}
                cy={1680}
                r={680}
                fill={pal.bgTop}
                stroke={pal.rim}
                strokeWidth="4"
                strokeOpacity="0.45"
              />
            </g>
          ) : worldKind === "history_arena" ? (
            <g opacity="0.52">
              {[-340, -190, 190, 340].map((offsetX, idx) => (
                <g key={idx}>
                  <rect
                    x={540 + offsetX - 34}
                    y={360}
                    width={68}
                    height={820}
                    rx={12}
                    fill="#1C120C"
                    stroke={pal.primary}
                    strokeOpacity="0.32"
                    strokeWidth="2"
                  />
                  <circle
                    cx={540 + offsetX}
                    cy={430 + 6 * Math.sin(tSec * 4 + idx)}
                    r={22}
                    fill={`url(#${uid}-core)`}
                  />
                </g>
              ))}
            </g>
          ) : (
            <g opacity="0.45">
              {/* Anillos de túnel / cámara de simulación 3D en perspectiva */}
              {[490, 380, 275].map((rad, idx) => (
                <circle
                  key={idx}
                  cx={540 + orbitDeg * (idx + 1) * 2.2}
                  cy={790}
                  r={rad + 10 * Math.sin(tSec * 1.8 + idx)}
                  fill="none"
                  stroke={idx % 2 === 0 ? pal.primary : pal.secondary}
                  strokeWidth={idx === 0 ? 2.5 : 4}
                  strokeDasharray={idx === 1 ? "28 18" : undefined}
                  transform={`rotate(${(frame * (idx % 2 === 0 ? 0.45 : -0.6)) % 360} 540 790)`}
                />
              ))}
            </g>
          )}

          {/* Plataforma / Suelo en perspectiva 3D */}
          <g>
            <ellipse
              cx="540"
              cy="1185"
              rx="430"
              ry="108"
              fill={pal.floorGlow}
            />
            <ellipse
              cx="540"
              cy="1185"
              rx="390"
              ry="92"
              fill="none"
              stroke={pal.primary}
              strokeWidth="3"
              strokeOpacity="0.55"
            />
            <ellipse
              cx="540"
              cy="1185"
              rx="250"
              ry="56"
              fill="none"
              stroke={pal.rim}
              strokeWidth="2"
              strokeDasharray="16 12"
              strokeOpacity="0.45"
            />
            {/* Sombra proyectada por el NPC 3D */}
            <ellipse
              cx="540"
              cy="1182"
              rx={135 - npcHoverY * 0.9}
              ry={34 - npcHoverY * 0.25}
              fill={`url(#${uid}-shadow)`}
            />
          </g>

          {/* Monumento de escala comparativa si sceneVariant === "scale_compare" */}
          {sceneVariant === "scale_compare" && (
            <g opacity="0.72">
              <rect
                x="695"
                y="340"
                width="150"
                height="825"
                rx="28"
                fill={`url(#${uid}-suit)`}
                stroke={pal.primary}
                strokeWidth="3"
              />
              <line
                x1="665"
                y1="340"
                x2="665"
                y2="1165"
                stroke={pal.rim}
                strokeWidth="3"
                strokeDasharray="10 8"
              />
            </g>
          )}

          {/* =============================================================== */}
          {/* PERSONAJE NPC 3D ESTILIZADO (RIG ARTICULADO CON SOMBREADO 3D)   */}
          {/* =============================================================== */}
          <g
            transform={`translate(${sceneVariant === "scale_compare" ? -95 : 0}, ${npcHoverY.toFixed(2)})`}
          >
            {/* Aura de energía física detrás del NPC */}
            <circle
              cx="540"
              cy="835"
              r={195 + 14 * Math.sin(tSec * 3.6)}
              fill={`url(#${uid}-core)`}
              opacity={
                sceneVariant === "hook_danger" ||
                sceneVariant === "critical_escalation" ||
                sceneVariant === "twist_reveal"
                  ? 0.58
                  : 0.30
              }
            />

            {/* Pierna izquierda y derecha 3D */}
            <rect
              x="476"
              y="955"
              width="50"
              height="205"
              rx="25"
              fill={`url(#${uid}-suit)`}
              stroke={pal.rim}
              strokeWidth="2"
              strokeOpacity="0.5"
              transform={`rotate(${3 * Math.sin(tSec * 2.4)} 501 960)`}
            />
            <rect
              x="554"
              y="955"
              width="50"
              height="205"
              rx="25"
              fill={`url(#${uid}-suit)`}
              stroke={pal.rim}
              strokeWidth="2"
              strokeOpacity="0.5"
              transform={`rotate(${-3 * Math.sin(tSec * 2.4)} 579 960)`}
            />

            {/* Botas 3D */}
            <ellipse cx="498" cy="1164" rx="34" ry="18" fill="#0F172A" stroke={pal.suitTrim} strokeWidth="2.5" />
            <ellipse cx="582" cy="1164" rx="34" ry="18" fill="#0F172A" stroke={pal.suitTrim} strokeWidth="2.5" />

            {/* Brazo izquierdo articulado */}
            <g transform={`rotate(${armRaise.toFixed(2)} 448 748)`}>
              <rect
                x="398"
                y="736"
                width="46"
                height="186"
                rx="23"
                fill={`url(#${uid}-suit)`}
                stroke={pal.rim}
                strokeWidth="2"
                strokeOpacity="0.6"
              />
              <circle cx="421" cy="928" r="22" fill={`url(#${uid}-head)`} />
            </g>

            {/* Brazo derecho articulado */}
            <g transform={`rotate(${(-armRaise).toFixed(2)} 632 748)`}>
              <rect
                x="636"
                y="736"
                width="46"
                height="186"
                rx="23"
                fill={`url(#${uid}-suit)`}
                stroke={pal.rim}
                strokeWidth="2"
                strokeOpacity="0.6"
              />
              <circle cx="659" cy="928" r="22" fill={`url(#${uid}-head)`} />
            </g>

            {/* Torso 3D con bisel y peto luminoso */}
            <rect
              x="442"
              y="714"
              width="196"
              height="258"
              rx="68"
              fill={`url(#${uid}-suit)`}
              stroke={pal.rim}
              strokeWidth="3"
              strokeOpacity="0.72"
            />
            {/* Cinturón y costuras luminosas del traje de pruebas */}
            <rect
              x="456"
              y="912"
              width="168"
              height="20"
              rx="10"
              fill={pal.suitTrim}
              opacity="0.88"
            />

            {/* Vista interna 3D Cutaway (órganos/sistema nervioso/núcleo luminoso estilo Zack D. Films) */}
            {showCutaway ? (
              <g>
                <rect
                  x="468"
                  y="742"
                  width="144"
                  height="156"
                  rx="44"
                  fill="#071022"
                  stroke={pal.primary}
                  strokeWidth="2.5"
                />
                {/* Ramificaciones nerviosas / conductos internos */}
                <path
                  d="M540 756 L540 882 M540 788 L492 824 M540 788 L588 824 M540 832 L500 868 M540 832 L580 868"
                  stroke={pal.primary}
                  strokeWidth="4"
                  strokeLinecap="round"
                  opacity="0.85"
                />
                {/* Corazón / núcleo pulsante 3D */}
                <circle
                  cx="552"
                  cy="808"
                  r={22 + 5 * Math.sin(tSec * 7.5)}
                  fill={`url(#${uid}-core)`}
                />
              </g>
            ) : (
              <circle
                cx="540"
                cy="804"
                r={26 + 3 * Math.sin(tSec * 4.0)}
                fill={`url(#${uid}-core)`}
              />
            )}

            {/* Cuello 3D */}
            <rect x="516" y="676" width="48" height="48" rx="18" fill="#CBD5E1" />

            {/* Cabeza 3D estilizada expresiva + casco transparente opcional */}
            <g transform={`rotate(${headTilt.toFixed(2)} 540 605)`}>
              {(worldKind === "cosmos_planet" || worldKind === "abyss_pressure") && (
                <circle
                  cx="540"
                  cy="596"
                  r="118"
                  fill="rgba(186, 230, 253, 0.10)"
                  stroke={pal.rim}
                  strokeWidth="3.5"
                  strokeOpacity="0.65"
                />
              )}
              <circle
                cx="540"
                cy="598"
                r="94"
                fill={`url(#${uid}-head)`}
              />
              {/* Ojos expresivos animados del NPC */}
              <g transform={`translate(0, 0)`}>
                <ellipse
                  cx="506"
                  cy="592"
                  rx="15"
                  ry={18 * eyeScaleY}
                  fill="#0F172A"
                />
                <ellipse
                  cx="574"
                  cy="592"
                  rx="15"
                  ry={18 * eyeScaleY}
                  fill="#0F172A"
                />
                {!isBlinking && (
                  <>
                    <circle cx="511" cy="586" r="5.5" fill="#FFFFFF" />
                    <circle cx="579" cy="586" r="5.5" fill="#FFFFFF" />
                  </>
                )}
              </g>
              {/* Cejas expresivas según tensión */}
              <path
                d={
                  sceneVariant === "hook_danger" || sceneVariant === "critical_escalation"
                    ? "M486 562 Q506 550 524 566 M556 566 Q574 550 594 562"
                    : "M488 564 Q506 556 522 564 M558 564 Q574 556 592 564"
                }
                stroke="#1E293B"
                strokeWidth="5.5"
                strokeLinecap="round"
                fill="none"
              />
            </g>

            {/* Plano láser de corte transversal 3D barriendo al NPC */}
            {showCutaway && (
              <g>
                <ellipse
                  cx="540"
                  cy={scanY}
                  rx="225"
                  ry="28"
                  fill="none"
                  stroke={pal.primary}
                  strokeWidth="4"
                  strokeOpacity="0.88"
                />
                <ellipse
                  cx="540"
                  cy={scanY}
                  rx="225"
                  ry="28"
                  fill={pal.primary}
                  fillOpacity="0.12"
                />
              </g>
            )}
          </g>

          {/* Partículas volumétricas 3D en primer plano para profundidad real */}
          {Array.from({ length: 18 }).map((_, idx) => {
            const px = ((idx * 137 + frame * (idx % 2 === 0 ? 1.8 : -1.4)) % 980) + 50;
            const py = ((idx * 193 - frame * (1.5 + (idx % 3) * 0.7)) % 1500 + 1500) % 1500 + 180;
            const pr = idx % 4 === 0 ? 5.5 : 3.2;
            return (
              <circle
                key={idx}
                cx={px}
                cy={py}
                r={pr}
                fill={idx % 3 === 0 ? pal.rim : pal.primary}
                opacity={0.42 + 0.25 * Math.sin(tSec * 3 + idx)}
              />
            );
          })}
        </svg>
      </div>

      {/* Viñeteado suave solo en los bordes para contraste limpio sin oscurecer el 3D */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          pointerEvents: "none",
          background:
            "radial-gradient(ellipse at 50% 48%, transparent 56%, rgba(3, 6, 14, 0.58) 100%)",
        }}
      />

      {/* Micro-telemetría flotante limpia (10% tipografía, CERO cajas/fondos pesados, Safe Zone superior) */}
      {hasFloatingText && (
        <div
          style={{
            position: "absolute",
            top: "212px",
            left: "68px",
            width: "844px",
            pointerEvents: "none",
            opacity: metricOpacity,
            transform: `translateY(${metricTranslateY.toFixed(2)}px)`,
            display: "flex",
            flexDirection: "column",
            alignItems: "flex-start",
            gap: "6px",
          }}
        >
          {floatingLabel ? (
            <div
              style={{
                fontSize: "22px",
                fontWeight: 800,
                letterSpacing: "2.4px",
                textTransform: "uppercase",
                color: pal.rim,
                WebkitTextStroke: "5px #050811",
                paintOrder: "stroke fill",
                textShadow: "0 4px 14px rgba(0, 0, 0, 0.85)",
              }}
            >
              {floatingLabel}
            </div>
          ) : null}
          {floatingMetric ? (
            <div
              style={{
                fontSize: "84px",
                fontWeight: 900,
                lineHeight: 1.0,
                letterSpacing: "1.5px",
                textTransform: "uppercase",
                color: "#FFE500",
                WebkitTextStroke: "12px #050811",
                paintOrder: "stroke fill",
                textShadow: `0 8px 26px rgba(0, 0, 0, 0.92), 0 0 28px ${pal.primary}55`,
              }}
            >
              {floatingMetric}
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
};
