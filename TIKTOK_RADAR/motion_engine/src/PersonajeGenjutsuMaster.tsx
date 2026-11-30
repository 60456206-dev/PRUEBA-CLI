import React from "react";
import {
  Img,
  OffthreadVideo,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { EDITORIAL_FONT_FACE_CSS } from "./components/TactilePaperStage";

export interface PersonajeWordToken {
  text: string;
  startSec: number;
  endSec: number;
  act?: number;
}

export interface PersonajeSubtitleBurst {
  startSec: number;
  endSec: number;
  act: number;
  words: PersonajeWordToken[];
}

export interface PersonajeGenjutsuMasterProps {
  durationInFrames?: number;
  kf1ImageUrl?: string;
  kf2ImageUrl?: string;
  i2vVideoUrl?: string;
  cueSec?: number;
  transitionDurSec?: number;
  subtitleBursts?: PersonajeSubtitleBurst[];
  marginBottomPx?: number;
}

/**
 * Motor Maestro Remotion para PERSONAJE_HIPERREALISTA (Candidato C · Genjutsu Live-Action).
 * Recibe los keyframes 9:16 con poros ya restaurados por separación de frecuencias (PNG sin pérdida)
 * o un clip I2V restaurado, y ejecuta en React/Remotion:
 * 1. Micro-respiración óptica 85mm natural (sin suavizar poros).
 * 2. Fractura óptica Genjutsu sincronizada a `cueSec` (aberración cromática R/B, pulso eclipse carmesí y micro-shake).
 * 3. Subtítulos Kinetic aislados por acto (Oro en Acto 1 -> Coral-Carmesí luminoso en Acto 2 sin cruzar el corte).
 */
export const PersonajeGenjutsuMaster: React.FC<PersonajeGenjutsuMasterProps> = ({
  kf1ImageUrl = "",
  kf2ImageUrl = "",
  i2vVideoUrl = "",
  cueSec = 5.5,
  transitionDurSec = 0.42,
  subtitleBursts = [],
  marginBottomPx = 340,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const tSec = frame / fps;
  const totalSec = Math.max(1.0, durationInFrames / fps);

  // Estado de transición Genjutsu idéntico a compute_transition_state()
  const preLead = 0.18;
  let blend = 0.0;
  let pulse = 0.0;
  let aberrationPx = 0.0;
  let shakeX = 0.0;
  let shakeY = 0.0;

  if (tSec >= cueSec - preLead && tSec < cueSec) {
    const preProgress = (tSec - (cueSec - preLead)) / preLead;
    pulse = 0.22 * preProgress;
    aberrationPx = 4.0 * preProgress;
  } else if (tSec >= cueSec && tSec <= cueSec + transitionDurSec) {
    const u = (tSec - cueSec) / Math.max(0.08, transitionDurSec);
    blend = u * u * (3 - 2 * u);
    pulse = Math.sin(Math.PI * u);
    aberrationPx = 18.0 * pulse;
    const damp = Math.exp(-4.2 * u);
    shakeX = Math.sin(tSec * 92.0) * 10.0 * damp;
    shakeY = Math.cos(tSec * 78.0) * 7.0 * damp;
  } else if (tSec > cueSec + transitionDurSec) {
    blend = 1.0;
  }

  // Micro-movimiento orgánico de cámara 85mm handheld
  const camScale =
    1.012 + 0.024 * (tSec / totalSec) + 0.022 * pulse;
  const breathX = Math.sin(tSec * 1.35) * 2.6 + shakeX;
  const breathY = Math.cos(tSec * 1.05) * 2.2 + shakeY;

  const baseTransform = `translate3d(${breathX.toFixed(2)}px, ${breathY.toFixed(2)}px, 0) scale(${camScale.toFixed(4)})`;

  const activeBurst = subtitleBursts.find(
    (b) => tSec >= b.startSec && tSec < b.endSec
  );

  return (
    <div
      style={{
        position: "relative",
        width: "1080px",
        height: "1920px",
        backgroundColor: "#050608",
        overflow: "hidden",
        fontFamily: "'Montserrat Black', 'Montserrat', sans-serif",
      }}
    >
      <style>{EDITORIAL_FONT_FACE_CSS}</style>

      {/* CAPA BASE: Clip I2V o Keyframe Acto 1 -> Acto 2 */}
      {i2vVideoUrl ? (
        <div
          style={{
            position: "absolute",
            inset: 0,
            transform: baseTransform,
            filter:
              blend > 0.02
                ? `contrast(${(1 + 0.1 * blend).toFixed(3)}) saturate(${(1 + 0.14 * blend).toFixed(3)})`
                : undefined,
          }}
        >
          <OffthreadVideo
            src={i2vVideoUrl}
            muted
            style={{
              width: "1080px",
              height: "1920px",
              objectFit: "cover",
            }}
          />
          {blend > 0.01 && (
            <div
              style={{
                position: "absolute",
                inset: 0,
                background:
                  "radial-gradient(ellipse at 50% 38%, rgba(190, 22, 38, 0.20) 0%, rgba(120, 8, 22, 0.46) 72%, rgba(18, 2, 6, 0.72) 100%)",
                opacity: blend,
                mixBlendMode: "multiply",
              }}
            />
          )}
        </div>
      ) : (
        <>
          {kf1ImageUrl && blend < 0.999 && (
            <Img
              src={kf1ImageUrl}
              style={{
                position: "absolute",
                inset: 0,
                width: "1080px",
                height: "1920px",
                objectFit: "cover",
                transform: baseTransform,
              }}
            />
          )}
          {kf2ImageUrl && blend > 0.001 && (
            <Img
              src={kf2ImageUrl}
              style={{
                position: "absolute",
                inset: 0,
                width: "1080px",
                height: "1920px",
                objectFit: "cover",
                transform: baseTransform,
                opacity: blend,
              }}
            />
          )}
        </>
      )}

      {/* FRACTURA CROMÁTICA ÓPTICA GENJUTSU EN EL INSTANTE DE CORTE */}
      {aberrationPx > 0.4 && (kf2ImageUrl || kf1ImageUrl) ? (
        <>
          <Img
            src={kf2ImageUrl || kf1ImageUrl}
            style={{
              position: "absolute",
              inset: 0,
              width: "1080px",
              height: "1920px",
              objectFit: "cover",
              transform: `translate3d(${(breathX + aberrationPx).toFixed(1)}px, ${breathY.toFixed(1)}px, 0) scale(${(camScale * 1.012).toFixed(4)})`,
              opacity: Math.min(0.46, pulse * 0.52),
              mixBlendMode: "screen",
              filter: "hue-rotate(-18deg) saturate(1.8)",
              pointerEvents: "none",
            }}
          />
          <div
            style={{
              position: "absolute",
              inset: 0,
              pointerEvents: "none",
              background: `radial-gradient(circle at 50% 40%, rgba(235, 38, 56, ${(0.34 * pulse).toFixed(3)}) 0%, rgba(150, 12, 26, ${(0.22 * pulse).toFixed(3)}) 48%, rgba(0, 0, 0, 0) 82%)`,
              mixBlendMode: "screen",
            }}
          />
        </>
      ) : null}

      {/* SUBTÍTULOS KINETIC AISLADOS POR ACTO (SAFE ZONE INFERIOR) */}
      {activeBurst && activeBurst.words.length > 0 ? (
        <PersonajeBurstOverlay
          burst={activeBurst}
          currentSec={tSec}
          fps={fps}
          marginBottomPx={marginBottomPx}
        />
      ) : null}
    </div>
  );
};

const PersonajeBurstOverlay: React.FC<{
  burst: PersonajeSubtitleBurst;
  currentSec: number;
  fps: number;
  marginBottomPx: number;
}> = ({ burst, currentSec, fps, marginBottomPx }) => {
  const localFrames = Math.max(0, Math.round((currentSec - burst.startSec) * fps));
  const pop = spring({
    frame: localFrames,
    fps,
    config: { damping: 14, mass: 0.55, stiffness: 215 },
  });
  const scale = interpolate(pop, [0, 1], [0.88, 1.0]);
  const isAct2 = burst.act >= 2;
  const highlightColor = isAct2 ? "#FF5C5A" : "#FFDC46";

  // Seleccionar palabra destacada (la más larga >=4 letras o la última)
  const lengths = burst.words.map(
    (w) => w.text.replace(/[^\p{L}\p{N}]/gu, "").length
  );
  const maxLen = Math.max(0, ...lengths);
  const hiIdx =
    maxLen >= 4 ? lengths.indexOf(maxLen) : Math.max(0, burst.words.length - 1);

  return (
    <div
      style={{
        position: "absolute",
        left: "55px",
        right: "55px",
        bottom: `${marginBottomPx}px`,
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
        zIndex: 50,
      }}
    >
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          gap: "14px",
          textAlign: "center",
          transform: `scale(${scale.toFixed(4)})`,
        }}
      >
        {burst.words.map((w, idx) => (
          <span
            key={`${idx}-${w.text}`}
            style={{
              fontSize: "64px",
              fontWeight: 900,
              lineHeight: 1.12,
              letterSpacing: "1px",
              textTransform: "uppercase",
              color: idx === hiIdx ? highlightColor : "#FFFFFF",
              WebkitTextStroke: "11px #0A0C10",
              paintOrder: "stroke fill",
              textShadow: "0 6px 18px rgba(0, 0, 0, 0.92)",
            }}
          >
            {w.text}
          </span>
        ))}
      </div>
    </div>
  );
};
