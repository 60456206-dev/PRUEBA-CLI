import React from "react";
import {
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { EDITORIAL_FONT_FACE_CSS } from "./TactilePaperStage";

export interface CaptionWordToken {
  text: string;
  startSec: number;
  endSec: number;
  tone?: "white" | "yellow" | "cyan" | "crimson";
}

export interface CaptionBurst {
  startSec: number;
  endSec: number;
  words: CaptionWordToken[];
}

export interface EditorialKineticCaptionsProps {
  bursts: CaptionBurst[];
  safeBottomPx?: number;
  visualStyle?: "editorial_25d" | "clean_3d_cinema" | "blocky_scholar_cinema";
}

const TONE_COLORS: Record<string, string> = {
  white: "#FFFDF8",
  yellow: "#FFE500",
  cyan: "#38BDF8",
  crimson: "#FF5A67",
};

/**
 * Subtítulos cinéticos nativos en React/Remotion sincronizados palabra a palabra
 * con WORD_BOUNDARIES.json / SENTENCE_BOUNDARIES.json.
 * Acotados estrictamente a la Safe Zone de TikTok 9:16:
 * - X: 65px .. 910px (a la izquierda de los iconos derechos de TikTok en X >= 930)
 * - Y: ~1230px .. 1385px (por encima del pie de cuenta/descripción en Y >= 1400)
 */
export const EditorialKineticCaptions: React.FC<EditorialKineticCaptionsProps> = ({
  bursts,
  safeBottomPx = 545,
  visualStyle = "editorial_25d",
}) => {
  const isBlocky = visualStyle === "blocky_scholar_cinema";
  const isClean3D = visualStyle === "clean_3d_cinema" || isBlocky;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentSec = frame / fps;

  if (!bursts || bursts.length === 0) {
    return null;
  }

  const activeBurst = bursts.find(
    (b) => currentSec >= b.startSec && currentSec < b.endSec
  );
  if (!activeBurst || !activeBurst.words || activeBurst.words.length === 0) {
    return null;
  }

  const localFrame = Math.max(0, Math.round((currentSec - activeBurst.startSec) * fps));
  const popSpring = spring({
    frame: localFrame,
    fps,
    config: isBlocky
      ? { damping: 11, mass: 0.48, stiffness: 260 }
      : { damping: 14, mass: 0.55, stiffness: 210 },
  });
  const popScale = interpolate(popSpring, [0, 1], [isBlocky ? 0.78 : 0.88, 1.0]);
  const fadeOutFrames = Math.max(
    0,
    Math.round((activeBurst.endSec - currentSec) * fps)
  );
  const opacity = interpolate(fadeOutFrames, [0, 2], [0.45, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const joinedLen = activeBurst.words
    .map((w) => w.text || "")
    .join(" ")
    .trim().length;
  const fontSize = isBlocky
    ? joinedLen > 16
      ? 60
      : joinedLen > 10
      ? 72
      : 82
    : joinedLen > 24
    ? 50
    : joinedLen > 17
    ? 57
    : 64;

  return (
    <div
      style={{
        position: "absolute",
        left: "65px",
        width: "845px",
        bottom: `${safeBottomPx}px`,
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        pointerEvents: "none",
        fontFamily: "'Montserrat Black', 'Montserrat', sans-serif",
        zIndex: 60,
      }}
    >
      <style>{EDITORIAL_FONT_FACE_CSS}</style>
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "baseline",
        columnGap: isBlocky ? "40px" : "30px",
          rowGap: "10px",
          textAlign: "center",
          transform: `scale(${popScale.toFixed(4)})`,
          opacity,
          padding: "8px 18px",
          borderRadius: "16px",
          background: isClean3D
            ? "transparent"
            : "radial-gradient(ellipse at center, rgba(6, 9, 15, 0.52) 0%, rgba(6, 9, 15, 0.0) 80%)",
        }}
      >
        {activeBurst.words.map((w, idx) => {
          const isSpeakingNow =
            currentSec >= w.startSec - 0.025 && currentSec <= w.endSec + 0.035;
          const baseTone = w.tone || "white";
          const isImpactBlocky =
            isBlocky && (baseTone !== "white" || (activeBurst.words.length === 1 && w.text.length >= 5));
          const fillColor = isImpactBlocky
            ? "#FFB800"
            : isClean3D && isSpeakingNow
            ? "#FFE500"
            : TONE_COLORS[baseTone] ||
              (isSpeakingNow ? "#FFE500" : TONE_COLORS.white);
          const wordScale = isSpeakingNow ? (isBlocky ? 1.11 : isClean3D ? 1.08 : 1.05) : 1.0;

          return (
            <span
              key={`${idx}-${w.text}`}
              style={{
                display: "inline-block",
                fontSize: `${fontSize}px`,
                fontWeight: 900,
                lineHeight: 1.10,
                letterSpacing: isBlocky ? "1.6px" : "1.1px",
                textTransform: "uppercase",
                color: fillColor,
                WebkitTextStroke: isBlocky ? "14px #080B12" : "11px #06080D",
                paintOrder: "stroke fill",
                textShadow:
                  "0 7px 18px rgba(0, 0, 0, 0.92), 0 3px 4px rgba(0, 0, 0, 0.96)",
                transform: `scale(${wordScale})`,
              }}
            >
              {w.text}
            </span>
          );
        })}
      </div>
    </div>
  );
};
