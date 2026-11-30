import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { EDITORIAL_FONT_FACE_CSS } from "./TactilePaperStage";

export interface CleanVerifiedBadgeProps {
  sourceName: string;
  startSec: number;
  endSec: number;
  accentColor?: string;
}

/**
 * Micro-sello de verificación minimalista para modo Clean 3D Cinema.
 * Ocupa <3% de la pantalla en la esquina superior izquierda de la Safe Zone (X=68, Y=168)
 * durante ~3 segundos sin tapar jamás al personaje NPC 3D ni los escenarios.
 */
export const CleanVerifiedBadge: React.FC<CleanVerifiedBadgeProps> = ({
  sourceName,
  startSec,
  endSec,
  accentColor = "#38BDF8",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentSec = frame / fps;

  if (currentSec < startSec || currentSec > endSec) {
    return null;
  }

  const fadeDur = 0.28;
  const opacity = interpolate(
    currentSec,
    [startSec, startSec + fadeDur, Math.max(startSec + fadeDur, endSec - fadeDur), endSec],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );
  const slideX = interpolate(
    currentSec,
    [startSec, startSec + fadeDur],
    [-16, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  const cleanSource = (sourceName || "CIENCIA VERIFICADA")
    .replace(/^✓\s*/i, "")
    .trim()
    .slice(0, 34)
    .toUpperCase();

  return (
    <div
      style={{
        position: "absolute",
        left: "68px",
        top: "168px",
        maxWidth: "810px",
        opacity,
        transform: `translateX(${slideX.toFixed(2)}px)`,
        pointerEvents: "none",
        zIndex: 55,
        fontFamily: "'Montserrat', sans-serif",
      }}
    >
      <style>{EDITORIAL_FONT_FACE_CSS}</style>
      <div
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: "12px",
          padding: "10px 20px",
          borderRadius: "999px",
          backgroundColor: "rgba(6, 11, 22, 0.62)",
          border: `1.5px solid ${accentColor}77`,
          boxShadow: "0 8px 22px rgba(0, 0, 0, 0.45)",
        }}
      >
        <div
          style={{
            width: "12px",
            height: "12px",
            borderRadius: "50%",
            backgroundColor: "#22C55E",
            boxShadow: "0 0 12px #22C55E",
            flexShrink: 0,
          }}
        />
        <span
          style={{
            color: "#F8FAFC",
            fontSize: "20px",
            fontWeight: 800,
            letterSpacing: "1.4px",
            whiteSpace: "nowrap",
            overflow: "hidden",
            textOverflow: "ellipsis",
          }}
        >
          ✓ VERIFICADO · {cleanSource}
        </span>
      </div>
    </div>
  );
};
