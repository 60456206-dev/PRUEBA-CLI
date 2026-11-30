import React from "react";
import {
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { EDITORIAL_FONT_FACE_CSS } from "./TactilePaperStage";

export interface EditorialSourceBadgeProps {
  sourceName: string;
  genre?: string;
  startSec: number;
  endSec: number;
}

function resolveBadgePalette(genre: string): { border: string; tagBg: string } {
  const g = (genre || "").toUpperCase();
  if (g.includes("G2") || g.includes("CIBER") || g.includes("CYBER")) {
    return { border: "rgba(230, 57, 70, 0.88)", tagBg: "#B4141E" };
  }
  if (g.includes("G4") || g.includes("ESPACIO") || g.includes("SPACE")) {
    return { border: "rgba(255, 183, 3, 0.88)", tagBg: "#7823B4" };
  }
  if (
    g.includes("G3") ||
    g.includes("HARDWARE") ||
    g.includes("IA") ||
    g.includes("ROBOT")
  ) {
    return { border: "rgba(244, 162, 97, 0.88)", tagBg: "#C84B28" };
  }
  return { border: "rgba(229, 169, 60, 0.88)", tagBg: "#C32A20" };
}

/**
 * Tarjeta editorial compacta de acreditación de fuente oficial en Safe Zone superior
 * (top: 168px, left: 68px, ancho máx 760px < 930px).
 */
export const EditorialSourceBadge: React.FC<EditorialSourceBadgeProps> = ({
  sourceName,
  genre = "G1",
  startSec,
  endSec,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tSec = frame / fps;

  if (!sourceName || tSec < startSec || tSec > endSec) {
    return null;
  }

  const inFrames = Math.max(0, Math.round((tSec - startSec) * fps));
  const enterSpring = spring({
    frame: inFrames,
    fps,
    config: { damping: 16, mass: 0.75, stiffness: 130 },
  });
  const slideX = interpolate(enterSpring, [0, 1], [-28, 0]);
  const fadeIn = interpolate(tSec, [startSec, startSec + 0.28], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const fadeOut = interpolate(tSec, [Math.max(startSec + 0.3, endSec - 0.3), endSec], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const opacity = Math.min(fadeIn, fadeOut);

  const palette = resolveBadgePalette(genre);
  const cleanSource = sourceName.trim().toUpperCase();
  const displaySource =
    cleanSource.length > 34 ? `${cleanSource.slice(0, 32)}...` : cleanSource;

  return (
    <div
      style={{
        position: "absolute",
        top: "168px",
        left: "68px",
        width: "740px",
        padding: "12px 18px 14px 18px",
        borderRadius: "12px",
        backgroundColor: "rgba(14, 18, 26, 0.90)",
        border: `2px solid ${palette.border}`,
        boxShadow: "0 14px 32px rgba(0, 0, 0, 0.55)",
        transform: `translate3d(${slideX.toFixed(2)}px, 0, 0)`,
        opacity,
        pointerEvents: "none",
        fontFamily: "'Montserrat', sans-serif",
        zIndex: 55,
        boxSizing: "border-box",
      }}
    >
      <style>{EDITORIAL_FONT_FACE_CSS}</style>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: "12px",
          marginBottom: "6px",
        }}
      >
        <span
          style={{
            backgroundColor: palette.tagBg,
            color: "#FFFFFF",
            fontSize: "15px",
            fontWeight: 800,
            letterSpacing: "1.1px",
            padding: "4px 10px",
            borderRadius: "6px",
          }}
        >
          • FUENTE VERIFICADA
        </span>
        <span
          style={{
            color: "#CDDAEB",
            fontSize: "15px",
            fontWeight: 700,
            letterSpacing: "1.2px",
          }}
        >
          COBERTURA OFICIAL
        </span>
      </div>
      <div
        style={{
          color: "#F8F3E8",
          fontSize: "26px",
          fontWeight: 800,
          letterSpacing: "0.6px",
          lineHeight: 1.15,
        }}
      >
        {displaySource}
      </div>
    </div>
  );
};
