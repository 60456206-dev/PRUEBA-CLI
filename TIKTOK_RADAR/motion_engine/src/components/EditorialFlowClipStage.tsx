import React from "react";
import {
  Img,
  Loop,
  OffthreadVideo,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

export interface EditorialFlowClipStageProps {
  mediaUrl: string;
  mediaKind?: "video" | "image";
  rawDurationSec?: number;
  startTrimSec?: number;
  punchIn?: boolean;
  zoomDirection?: "in" | "out";
  accentColor?: string;
  visualStyle?: "editorial_25d" | "clean_3d_cinema";
}

/**
 * Renderiza clips cinemáticos de Google Flow (<OffthreadVideo>) o fotogramas ancla (<Img>)
 * directamente dentro del timeline maestro de Remotion con:
 * - Ken Burns subpíxel fluido o reencuadre punch-in sin saltos.
 * - Bucle limpio (<Loop>) si la duración del beat supera la del clip crudo.
 * - Etalonaje editorial chiaroscuro unificado, viñeteado y grano analógico dinámico.
 */
export const EditorialFlowClipStage: React.FC<EditorialFlowClipStageProps> = ({
  mediaUrl,
  mediaKind = "video",
  rawDurationSec = 6.0,
  startTrimSec = 0.0,
  punchIn = false,
  zoomDirection = "in",
  accentColor = "#E5A93C",
  visualStyle = "editorial_25d",
}) => {
  const isClean3D = visualStyle === "clean_3d_cinema";
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const progress = interpolate(
    frame,
    [0, Math.max(1, durationInFrames - 1)],
    [0, 1],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  let baseScale = 1.12;
  let endScale = 1.19;
  let driftX = 10 * Math.sin(Math.PI * progress);
  let driftY = 16 - 34 * progress;

  if (punchIn) {
    baseScale = 1.24;
    endScale = 1.32;
    driftX = 10 * Math.sin(Math.PI * progress);
    driftY = 18 - 36 * progress;
  } else if (zoomDirection === "out") {
    baseScale = 1.19;
    endScale = 1.11;
    driftX = -10 * Math.sin(Math.PI * progress);
    driftY = -14 + 30 * progress;
  }

  const scale = interpolate(progress, [0, 1], [baseScale, endScale]);

  const rawFrames = Math.max(fps * 2, Math.round((rawDurationSec || 6.0) * fps));
  const requestedTrim = Math.max(0, Math.round((startTrimSec || 0.0) * fps));
  const safeTrimFrames = Math.min(
    requestedTrim,
    Math.max(0, rawFrames - Math.round(fps * 1.5))
  );
  const usableClipFrames = Math.max(24, rawFrames - safeTrimFrames);

  const mediaStyle: React.CSSProperties = {
    width: "1080px",
    height: "1920px",
    objectFit: "cover",
    transform: `translate3d(${driftX.toFixed(2)}px, ${driftY.toFixed(2)}px, 0) scale(${scale.toFixed(4)})`,
    transformOrigin: "center center",
    filter: isClean3D
      ? "contrast(1.05) saturate(1.08) brightness(1.01)"
      : "contrast(1.06) saturate(0.92) brightness(0.98)",
    willChange: "transform",
  };

  const renderVideoElement = () => (
    <OffthreadVideo
      src={mediaUrl}
      muted
      startFrom={safeTrimFrames}
      style={mediaStyle}
    />
  );

  const grainOffsetX = (frame * 29) % 160;
  const grainOffsetY = (frame * 43) % 160;

  return (
    <div
      style={{
        position: "relative",
        width: "1080px",
        height: "1920px",
        backgroundColor: "#0B0E14",
        overflow: "hidden",
      }}
    >
      {mediaKind === "image" ? (
        <Img src={mediaUrl} style={mediaStyle} />
      ) : durationInFrames > usableClipFrames ? (
        <Loop durationInFrames={usableClipFrames}>{renderVideoElement()}</Loop>
      ) : (
        renderVideoElement()
      )}

      {/* Split-tone editorial sutil (solo en modo editorial 2.5D; Clean 3D conserva iluminación pura) */}
      {!isClean3D && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            pointerEvents: "none",
            background: `linear-gradient(168deg, rgba(229, 169, 60, 0.06) 0%, rgba(14, 19, 28, 0.16) 65%, rgba(8, 10, 15, 0.34) 100%)`,
            mixBlendMode: "soft-light",
          }}
        />
      )}

      {/* Grano analógico en deriva temporal (solo en modo editorial 2.5D) */}
      {!isClean3D && (
        <svg
          width="1080"
          height="1920"
          viewBox="0 0 1080 1920"
          style={{
            position: "absolute",
            inset: 0,
            pointerEvents: "none",
            opacity: 0.24,
            mixBlendMode: "overlay",
          }}
        >
          <defs>
            <pattern
              id={`flow-grain-${safeTrimFrames}`}
              width="160"
              height="160"
              patternUnits="userSpaceOnUse"
              patternTransform={`translate(${grainOffsetX}, ${grainOffsetY})`}
            >
              {Array.from({ length: 36 }).map((_, idx) => {
                const gx = ((idx * 37) % 154) + 3;
                const gy = ((idx * 73) % 154) + 3;
                const bright = idx % 2 === 0;
                return (
                  <circle
                    key={idx}
                    cx={gx}
                    cy={gy}
                    r={idx % 3 === 0 ? 1.2 : 0.85}
                    fill={bright ? "rgba(255,244,220,0.28)" : "rgba(10,14,20,0.32)"}
                  />
                );
              })}
            </pattern>
          </defs>
          <rect width="1080" height="1920" fill={`url(#flow-grain-${safeTrimFrames})`} />
        </svg>
      )}

      {/* Viñeteado suave (en Clean 3D despeja todo el centro para ver al NPC 3D con nitidez cristalina) */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          pointerEvents: "none",
          background: isClean3D
            ? "linear-gradient(180deg, rgba(4, 8, 16, 0.18) 0%, transparent 22%, transparent 64%, rgba(3, 6, 12, 0.58) 100%)"
            : "radial-gradient(ellipse at 50% 44%, transparent 50%, rgba(5, 7, 11, 0.56) 86%, rgba(2, 4, 7, 0.86) 100%)",
        }}
      />

      {/* Luz de borde sutil acorde a la categoría */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: "3px",
          background: `linear-gradient(90deg, transparent 0%, ${accentColor}55 45%, transparent 100%)`,
          pointerEvents: "none",
        }}
      />
    </div>
  );
};
