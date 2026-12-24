import React, { useMemo } from "react";
import { AbsoluteFill, Img, OffthreadVideo, Sequence, useCurrentFrame } from "remotion";
import { EDITORIAL_FONT_FACE_CSS } from "./components/TactilePaperStage";

export type ColorGradePreset =
  | "interstellar_cold"
  | "melon_warm_romance"
  | "dust_dystopian_slate"
  | "alter_chiaroscuro"
  | "maker_amber_fable";

export type ShortFilmCut = {
  shotId: string;
  src: string;
  start: number;
  frames: number;
  act?: string;
};

export type ShortFilmMasterProps = {
  cuts: ShortFilmCut[];
  durationInFrames: number;
  colorGrade?: ColorGradePreset;
  energyCurve?: number[];
  reverseGravityParticles?: boolean;
};

export type ShortFilmCoverProps = {
  src: string;
  title: string;
  colorGrade?: ColorGradePreset;
};

const GRADE_STYLES: Record<
  ColorGradePreset,
  {
    filter: string;
    tintTop: string;
    tintBottom: string;
    particleColor: string;
    vignetteAlpha: number;
    accentHex: string;
  }
> = {
  interstellar_cold: {
    filter: "contrast(1.12) saturate(0.88) brightness(0.97)",
    tintTop: "rgba(18, 52, 92, 0.22)",
    tintBottom: "rgba(255, 180, 92, 0.10)",
    particleColor: "#b8dcff",
    vignetteAlpha: 0.56,
    accentHex: "#7cc4ff",
  },
  melon_warm_romance: {
    filter: "contrast(1.05) saturate(1.14) sepia(0.08) brightness(1.02)",
    tintTop: "rgba(255, 178, 122, 0.18)",
    tintBottom: "rgba(92, 34, 68, 0.16)",
    particleColor: "#ffd79a",
    vignetteAlpha: 0.38,
    accentHex: "#ff9e75",
  },
  dust_dystopian_slate: {
    filter: "contrast(1.16) saturate(0.62) brightness(0.94)",
    tintTop: "rgba(38, 48, 60, 0.26)",
    tintBottom: "rgba(14, 18, 24, 0.28)",
    particleColor: "#cfd8e3",
    vignetteAlpha: 0.58,
    accentHex: "#f5b951",
  },
  alter_chiaroscuro: {
    filter: "contrast(1.24) saturate(0.70) brightness(0.89)",
    tintTop: "rgba(8, 12, 20, 0.34)",
    tintBottom: "rgba(255, 196, 120, 0.08)",
    particleColor: "#9eb4d0",
    vignetteAlpha: 0.68,
    accentHex: "#d8a868",
  },
  maker_amber_fable: {
    filter: "contrast(1.10) saturate(1.04) sepia(0.14) brightness(0.98)",
    tintTop: "rgba(255, 190, 108, 0.18)",
    tintBottom: "rgba(36, 20, 12, 0.28)",
    particleColor: "#ffcf87",
    vignetteAlpha: 0.50,
    accentHex: "#ffcb6b",
  },
};

const clamp = (v: number, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v));

const AtmosphericParticles: React.FC<{
  color: string;
  energy: number;
  upward: boolean;
}> = ({ color, energy, upward }) => {
  const frame = useCurrentFrame();
  const seeds = useMemo(
    () =>
      Array.from({ length: 26 }, (_, i) => ({
        xBase: ((i * 173 + 41) % 1000) + 40,
        yBase: ((i * 293 + 97) % 1820) + 50,
        radius: 1.8 + (i % 4) * 1.15,
        speed: 0.55 + (i % 5) * 0.28,
        drift: 14 + (i % 6) * 6,
        phase: i * 0.75,
      })),
    []
  );

  const dir = upward ? -1 : 1;
  return (
    <svg
      width={1080}
      height={1920}
      style={{ position: "absolute", inset: 0, pointerEvents: "none" }}
    >
      {seeds.map((p, idx) => {
        const yRaw = p.yBase + dir * frame * p.speed * (1 + 0.85 * energy);
        const y = ((yRaw % 1920) + 1920) % 1920;
        const x = p.xBase + Math.sin(frame * 0.035 + p.phase) * p.drift;
        const alpha = clamp(0.14 + 0.30 * energy * (0.5 + 0.5 * Math.sin(frame * 0.06 + p.phase)));
        return (
          <circle
            key={idx}
            cx={x}
            cy={y}
            r={p.radius * (1 + 0.25 * energy)}
            fill={color}
            opacity={alpha}
          />
        );
      })}
    </svg>
  );
};

export const ShortFilmMaster: React.FC<ShortFilmMasterProps> = ({
  cuts,
  durationInFrames,
  colorGrade = "interstellar_cold",
  energyCurve = [],
  reverseGravityParticles,
}) => {
  const frame = useCurrentFrame();
  const preset = GRADE_STYLES[colorGrade] ?? GRADE_STYLES.interstellar_cold;
  const energy =
    energyCurve.length > 0
      ? clamp(energyCurve[Math.min(energyCurve.length - 1, Math.max(0, frame))] ?? 0.35)
      : 0.35;

  const upward =
    reverseGravityParticles ??
    (colorGrade === "interstellar_cold" || colorGrade === "dust_dystopian_slate");

  // Fundido cinematográfico de apertura (16 frames) y cierre para dejar eco emocional (22 frames)
  const fadeIn = clamp((frame + 1) / 16);
  const fadeOut = clamp((durationInFrames - frame) / 22);
  const masterVisibility = Math.min(fadeIn, fadeOut);

  return (
    <AbsoluteFill style={{ backgroundColor: "#05070c" }}>
      <AbsoluteFill style={{ filter: preset.filter, opacity: masterVisibility }}>
        {cuts.map((cut) => (
          <Sequence key={`${cut.shotId}-${cut.start}`} from={cut.start} durationInFrames={cut.frames}>
            {/* `muted` garantiza eliminar cualquier ruido o balbuceo crudo de clips IA externos */}
            <OffthreadVideo
              src={cut.src}
              muted
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
            />
          </Sequence>
        ))}

        {/* Etalonaje atmosférico reactivo a la intensidad musical (cero texto en pantalla) */}
        <AbsoluteFill
          style={{
            background: `linear-gradient(180deg, ${preset.tintTop} 0%, transparent 45%, ${preset.tintBottom} 100%)`,
            mixBlendMode: "screen",
            opacity: clamp(0.55 + 0.40 * energy),
            pointerEvents: "none",
          }}
        />

        <AtmosphericParticles color={preset.particleColor} energy={energy} upward={upward} />

        {/* Viñeta óptica cinematográfica 35mm */}
        <AbsoluteFill
          style={{
            background: `radial-gradient(ellipse at 50% 48%, transparent 50%, rgba(3, 6, 12, ${preset.vignetteAlpha}) 100%)`,
            pointerEvents: "none",
          }}
        />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const ShortFilmCover: React.FC<ShortFilmCoverProps> = ({
  src,
  title,
  colorGrade = "interstellar_cold",
}) => {
  const preset = GRADE_STYLES[colorGrade] ?? GRADE_STYLES.interstellar_cold;
  const words = title.trim().split(/\s+/);
  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#060910",
        fontFamily: "'Montserrat Black', 'Montserrat', sans-serif",
      }}
    >
      <style>{EDITORIAL_FONT_FACE_CSS}</style>
      {src && (
        <Img
          src={src}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            filter: preset.filter,
          }}
        />
      )}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(4,8,15,0.18) 0%, transparent 38%, rgba(5,10,18,0.72) 74%, rgba(4,7,14,0.95) 100%)",
        }}
      />
      <div style={{ position: "absolute", bottom: 350, left: 78, right: 78 }}>
        <div
          style={{
            display: "inline-block",
            padding: "9px 22px",
            borderRadius: 18,
            backgroundColor: "rgba(10, 16, 26, 0.82)",
            border: `2px solid ${preset.accentHex}`,
            color: preset.accentHex,
            fontSize: 27,
            fontWeight: 800,
            letterSpacing: 3,
            textTransform: "uppercase",
          }}
        >
          CORTOMETRAJE
        </div>
        <div
          style={{
            marginTop: 24,
            color: "#f7f3ea",
            fontSize: Math.min(92, Math.floor(560 / Math.sqrt(Math.max(1, title.length)))),
            fontWeight: 900,
            lineHeight: 1.06,
            letterSpacing: -1.5,
            textShadow: "0 8px 24px rgba(0,0,0,0.85)",
          }}
        >
          {words.map((w, idx) => (
            <span
              key={idx}
              style={{ color: idx >= words.length - 1 ? preset.accentHex : "#f7f3ea" }}
            >
              {w}{" "}
            </span>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};
