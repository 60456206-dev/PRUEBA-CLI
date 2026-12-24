import React from "react";
import {
  Easing,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import {
  DeckledPaperCutout,
  EditorialHeadline,
  TactilePaperStage,
} from "./components/TactilePaperStage";

export interface Editorial25DStoryBeatProps {
  shotId?: string;
  kicker?: string;
  headline?: string;
  narrativeExcerpt?: string;
  visualAction?: string;
  actNumber?: number;
  sceneTheme?: "aviation" | "cyber" | "hardware" | "space" | "universal";
  punchIn?: boolean;
  accentColor?: string;
  alertColor?: string;
  sourceStamp?: string;
}

/**
 * Escena narrativa Editorial 2.5D en papel archival y diorama claroscuro.
 * Sustituye al antiguo generador FFmpeg `drawbox`/`drawtext` cuando un plano
 * narrativo se renderiza directamente en Remotion (ej. `--skip-flow` o modo editorial puro),
 * manteniendo 100% de coherencia visual con `Editorial25DMap`, `Diagram`, `Receipt` y `FactSheet`.
 */
export const Editorial25DStoryBeat: React.FC<Editorial25DStoryBeatProps> = ({
  shotId = "SH02",
  kicker = "SECUENCIA DOCUMENTAL",
  headline = "RECONSTRUCCIÓN DEL CASO",
  narrativeExcerpt = "Los sistemas de respaldo operan bajo márgenes diseñados para contener cualquier desviación antes de que escale.",
  visualAction = "ESCENA DE CONTEXTO OPERATIVO",
  actNumber = 2,
  sceneTheme = "aviation",
  punchIn = false,
  accentColor = "#E5A93C",
  alertColor = "#E63946",
  sourceStamp = "ARCHIVO EDITORIAL",
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const headSpring = spring({
    frame,
    fps,
    config: { damping: 16, mass: 0.85, stiffness: 110 },
  });
  const headY = interpolate(headSpring, [0, 1], [22, 0]);
  const headOpacity = interpolate(frame, [0, 12], [0, 1], {
    extrapolateRight: "clamp",
  });

  const camProgress = interpolate(
    frame,
    [0, Math.max(1, durationInFrames - 1)],
    [0, 1],
    {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.inOut(Easing.quad),
    }
  );

  const baseZoom = punchIn ? 1.04 : 0.96;
  const endZoom = punchIn ? 1.13 : 1.05;
  const stageZoom = interpolate(camProgress, [0, 1], [baseZoom, endZoom]);
  const stagePanX = interpolate(camProgress, [0, 1], [-8, 10]);
  const stagePanY = interpolate(camProgress, [0, 1], [10, -14]);
  const tiltX = interpolate(camProgress, [0, 1], [7, 11]);

  const cardSpring = spring({
    frame: Math.max(0, frame - 8),
    fps,
    config: { damping: 15, mass: 0.9, stiffness: 100 },
  });
  const cardSlideY = interpolate(cardSpring, [0, 1], [48, 0]);

  const cleanExcerpt = (narrativeExcerpt || "").trim();
  const excerptSize =
    cleanExcerpt.length > 145 ? 25 : cleanExcerpt.length > 95 ? 28 : 32;

  const renderThemeDiorama = () => {
    const pulse = 0.5 + 0.5 * Math.sin(frame * 0.14);
    const sweep = interpolate(camProgress, [0, 1], [0, 1]);

    if (sceneTheme === "cyber") {
      return (
        <svg width="760" height="310" viewBox="0 0 760 310">
          <rect width="760" height="310" rx="14" fill="#101520" />
          {/* Red de nodos en perspectiva */}
          {[110, 250, 390, 530, 650].map((nx, idx) => {
            const ny = idx % 2 === 0 ? 115 : 195;
            const active = idx === 2 || idx === 3;
            return (
              <g key={nx}>
                {idx > 0 && (
                  <line
                    x1={idx === 1 ? 110 : [110, 250, 390, 530][idx - 1]}
                    y1={(idx - 1) % 2 === 0 ? 115 : 195}
                    x2={nx}
                    y2={ny}
                    stroke={active ? alertColor : accentColor}
                    strokeWidth="2.8"
                    strokeDasharray="8 6"
                    strokeDashoffset={-frame * 1.8}
                    opacity={0.78}
                  />
                )}
                <circle
                  cx={nx}
                  cy={ny}
                  r={active ? 22 + pulse * 5 : 15}
                  fill="none"
                  stroke={active ? alertColor : accentColor}
                  strokeWidth="2.2"
                  opacity={0.45}
                />
                <circle
                  cx={nx}
                  cy={ny}
                  r={active ? 9 : 7}
                  fill={active ? alertColor : "#EFE5CE"}
                />
              </g>
            );
          })}
          <line
            x1={60}
            y1={262}
            x2={60 + 640 * sweep}
            y2={262}
            stroke={accentColor}
            strokeWidth="3"
          />
        </svg>
      );
    }

    if (sceneTheme === "hardware") {
      return (
        <svg width="760" height="310" viewBox="0 0 760 310">
          <rect width="760" height="310" rx="14" fill="#0F1520" />
          {/* Oblea y matriz litográfica 2.5D */}
          <circle
            cx="380"
            cy="155"
            r="112"
            fill="rgba(56, 189, 248, 0.08)"
            stroke={accentColor}
            strokeWidth="2.5"
          />
          {[-60, -20, 20, 60].map((offset) => (
            <g key={offset}>
              <line
                x1={275}
                y1={155 + offset}
                x2={485}
                y2={155 + offset}
                stroke="rgba(239, 229, 206, 0.25)"
                strokeWidth="1.4"
              />
              <line
                x1={380 + offset}
                y1={50}
                x2={380 + offset}
                y2={260}
                stroke="rgba(239, 229, 206, 0.25)"
                strokeWidth="1.4"
              />
            </g>
          ))}
          <rect
            x={344}
            y={119}
            width={72}
            height={72}
            rx={8}
            fill="rgba(245, 158, 11, 0.22)"
            stroke={alertColor}
            strokeWidth={2.6}
          />
          <line
            x1={220}
            y1={55 + sweep * 200}
            x2={540}
            y2={55 + sweep * 200}
            stroke={accentColor}
            strokeWidth="2.4"
            opacity={0.85}
          />
        </svg>
      );
    }

    if (sceneTheme === "space") {
      const shipX = 120 + sweep * 490;
      const shipY = 225 - Math.sin(sweep * Math.PI) * 125;
      return (
        <svg width="760" height="310" viewBox="0 0 760 310">
          <rect width="760" height="310" rx="14" fill="#0D101B" />
          <path
            d="M 90 250 Q 380 45 670 190"
            fill="none"
            stroke="rgba(239, 229, 206, 0.28)"
            strokeWidth="2.2"
            strokeDasharray="7 7"
          />
          <path
            d="M 90 250 Q 380 45 670 190"
            fill="none"
            stroke={accentColor}
            strokeWidth="3.5"
            strokeDasharray="680"
            strokeDashoffset={680 * (1 - sweep)}
          />
          <circle cx="635" cy="182" r="34" fill="#1F293D" stroke={accentColor} strokeWidth="2" />
          <circle cx={shipX} cy={shipY} r={8 + pulse * 3} fill={alertColor} />
        </svg>
      );
    }

    // Default / Aviation / Universal chiaroscuro horizon diorama
    const planeX = 135 + sweep * 470;
    const planeY = 175 - Math.sin(sweep * Math.PI) * 44;
    return (
      <svg width="760" height="310" viewBox="0 0 760 310">
        <rect width="760" height="310" rx="14" fill="#101622" />
        {/* Capas de nubes / relieve en recorte de papel */}
        <path
          d="M 0 235 Q 190 195 380 228 T 760 212 L 760 310 L 0 310 Z"
          fill="#1B2434"
        />
        <path
          d="M 0 264 Q 240 232 470 258 T 760 246 L 760 310 L 0 310 Z"
          fill="#263246"
        />
        {/* Corredor / trayectoria */}
        <path
          d="M 105 192 Q 380 96 655 166"
          fill="none"
          stroke="rgba(239, 229, 206, 0.26)"
          strokeWidth="2"
          strokeDasharray="8 6"
        />
        <path
          d="M 105 192 Q 380 96 655 166"
          fill="none"
          stroke={accentColor}
          strokeWidth="3.4"
          strokeDasharray="620"
          strokeDashoffset={620 * (1 - sweep)}
        />
        <circle
          cx={planeX}
          cy={planeY}
          r={16 + pulse * 5}
          fill="none"
          stroke={alertColor}
          strokeWidth="2"
          opacity={0.55}
        />
        <circle cx={planeX} cy={planeY} r="7" fill="#F8F3E8" />
      </svg>
    );
  };

  return (
    <TactilePaperStage accentColor="rgba(229, 169, 60, 0.14)">
      <EditorialHeadline
        kicker={`${kicker} · ACTO 0${Math.max(1, Math.min(4, actNumber))}`}
        headline={headline}
        accentColor={accentColor}
        translateY={headY}
        opacity={headOpacity}
        top={214}
      />

      {/* DIORAMA 2.5D + LÁMINA NARRATIVA EN SAFE ZONE (X: 56..836, Y: 396..1150) */}
      <div
        style={{
          position: "absolute",
          top: "396px",
          left: "56px",
          width: "784px",
          height: "745px",
          perspective: "1350px",
        }}
      >
        <div
          style={{
            width: "100%",
            height: "100%",
            transform: `translate3d(${stagePanX.toFixed(2)}px, ${(stagePanY + cardSlideY).toFixed(2)}px, 0) scale(${stageZoom.toFixed(4)}) rotateX(${tiltX.toFixed(2)}deg)`,
            transformOrigin: "center center",
          }}
        >
          {/* Ventana de diorama superior */}
          <div
            style={{
              width: "760px",
              height: "310px",
              borderRadius: "16px",
              overflow: "hidden",
              border: "2px solid rgba(239, 229, 206, 0.22)",
              boxShadow: "0 22px 44px rgba(0, 0, 0, 0.62)",
              marginBottom: "22px",
              position: "relative",
            }}
          >
            {renderThemeDiorama()}
            <div
              style={{
                position: "absolute",
                top: "16px",
                left: "18px",
                padding: "5px 12px",
                borderRadius: "6px",
                backgroundColor: "rgba(11, 14, 20, 0.84)",
                border: `1.5px solid ${accentColor}`,
                color: accentColor,
                fontSize: "15px",
                fontWeight: 800,
                letterSpacing: "1.4px",
              }}
            >
              {shotId.toUpperCase()} · {sourceStamp.toUpperCase()}
            </div>
          </div>

          {/* Ficha de papel rasgado con el pulso narrativo del beat */}
          <DeckledPaperCutout
            width={760}
            height={365}
            rotationDeg={-0.9}
            paperColor="#F3EAD6"
            seed={31 + actNumber * 7}
          >
            <div
              style={{
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
                height: "100%",
                padding: "8px 14px 12px 14px",
                boxSizing: "border-box",
              }}
            >
              <div>
                <div
                  style={{
                    fontSize: "17px",
                    fontWeight: 800,
                    letterSpacing: "1.6px",
                    color: alertColor,
                    textTransform: "uppercase",
                    marginBottom: "10px",
                  }}
                >
                  {visualAction}
                </div>
                <div
                  style={{
                    height: "2px",
                    width: "100%",
                    backgroundColor: "rgba(21, 25, 32, 0.18)",
                    marginBottom: "16px",
                  }}
                />
                <div
                  style={{
                    fontSize: `${excerptSize}px`,
                    fontWeight: 800,
                    lineHeight: 1.32,
                    color: "#161A22",
                  }}
                >
                  {cleanExcerpt}
                </div>
              </div>

              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  paddingTop: "10px",
                  borderTop: "1.5px dashed rgba(21, 25, 32, 0.22)",
                  fontSize: "16px",
                  fontWeight: 800,
                  letterSpacing: "1.3px",
                  color: "#4A463D",
                }}
              >
                <span>SECUENCIA EDITORIAL 2.5D</span>
                <span style={{ color: "#161A22" }}>{shotId.toUpperCase()}</span>
              </div>
            </div>
          </DeckledPaperCutout>
        </div>
      </div>
    </TactilePaperStage>
  );
};
