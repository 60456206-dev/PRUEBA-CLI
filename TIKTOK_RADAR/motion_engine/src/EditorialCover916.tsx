import React from "react";
import { Img } from "remotion";
import { EDITORIAL_FONT_FACE_CSS } from "./components/TactilePaperStage";

export interface CoverHeadlineLine {
  text: string;
  color: string;
}

export interface EditorialCover916Props {
  bgImageUrl?: string;
  badgeLabel?: string;
  accentColor?: string;
  headlineLines?: CoverHeadlineLine[];
}

/**
 * Portada oficial 9:16 (1080x1920) renderizada nativamente con Remotion (<Still>).
 * Cumple la Safe Zone 3:4 del grid de perfil de TikTok (Y: 480..1280) con estética
 * minimalista de brecha de curiosidad (cero cajas opacas ni rótulos de noticiero).
 */
export const EditorialCover916: React.FC<EditorialCover916Props> = ({
  bgImageUrl = "",
  badgeLabel = "AVIACIÓN · ANÁLISIS",
  accentColor = "#E5A93C",
  headlineLines = [
    { text: "EL GIRO", color: "#FFFFFF" },
    { text: "QUE EVITÓ", color: "#FFE500" },
    { text: "EL COLAPSO", color: "#FFFFFF" },
  ],
}) => {
  const longestLen = Math.max(
    1,
    ...headlineLines.map((ln) => (ln.text || "").trim().length)
  );
  const titleFontSize =
    longestLen > 16 ? 62 : longestLen > 13 ? 74 : longestLen > 10 ? 84 : 92;
  const startTop = headlineLines.length >= 3 ? 676 : 728;

  return (
    <div
      style={{
        position: "relative",
        width: "1080px",
        height: "1920px",
        backgroundColor: "#080B12",
        overflow: "hidden",
        fontFamily: "'Montserrat Black', 'Montserrat', sans-serif",
      }}
    >
      <style>{EDITORIAL_FONT_FACE_CSS}</style>

      {/* Fondo IA o telón claroscuro editorial */}
      {bgImageUrl ? (
        <Img
          src={bgImageUrl}
          style={{
            position: "absolute",
            inset: 0,
            width: "1080px",
            height: "1920px",
            objectFit: "cover",
          }}
        />
      ) : (
        <div
          style={{
            position: "absolute",
            inset: 0,
            background: `radial-gradient(circle at 50% 42%, ${accentColor}33 0%, rgba(18, 25, 38, 0.88) 46%, #070A10 92%)`,
          }}
        />
      )}

      {/* Gradientes y scrim editorial continuo de extremo a extremo (cero costuras horizontales) */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(180deg, rgba(6, 12, 24, 0.84) 0%, rgba(8, 11, 18, 0.22) 22%, rgba(8, 11, 18, 0.72) 42%, rgba(8, 11, 18, 0.72) 56%, rgba(8, 11, 18, 0.24) 74%, rgba(6, 12, 24, 0.88) 100%)",
        }}
      />

      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "radial-gradient(ellipse 92% 34% at 50% 45%, rgba(8, 11, 18, 0.56) 0%, rgba(8, 11, 18, 0.0) 100%)",
        }}
      />

      {/* Kicker editorial discreto */}
      <div
        style={{
          position: "absolute",
          top: "614px",
          left: "90px",
          right: "90px",
          textAlign: "center",
          fontSize: "23px",
          fontWeight: 800,
          letterSpacing: "2.4px",
          color: accentColor,
          textTransform: "uppercase",
          WebkitTextStroke: "5px #080B12",
          paintOrder: "stroke fill",
          textShadow: "0 4px 12px rgba(0, 0, 0, 0.9)",
        }}
      >
        {badgeLabel}
      </div>

      {/* Titular monumental de curiosidad en Safe Zone 3:4 */}
      <div
        style={{
          position: "absolute",
          top: `${startTop}px`,
          left: "90px",
          right: "90px",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: "8px",
          textAlign: "center",
        }}
      >
        {headlineLines.map((line, idx) => (
          <div
            key={`${idx}-${line.text}`}
            style={{
              fontSize: `${titleFontSize}px`,
              fontWeight: 900,
              lineHeight: 1.14,
              letterSpacing: "1.2px",
              color: line.color || "#FFFFFF",
              textTransform: "uppercase",
              WebkitTextStroke: "14px #080B12",
              paintOrder: "stroke fill",
              textShadow: "6px 8px 18px rgba(0, 0, 0, 0.92)",
            }}
          >
            {line.text}
          </div>
        ))}
      </div>
    </div>
  );
};
