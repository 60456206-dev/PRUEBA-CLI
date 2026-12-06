import React from "react";
import {
  Sequence,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { Editorial25DMap, Editorial25DMapProps } from "./Editorial25DMap";
import {
  Editorial25DDiagram,
  Editorial25DDiagramProps,
} from "./Editorial25DDiagram";
import {
  Editorial25DFactSheet,
  Editorial25DFactSheetProps,
} from "./Editorial25DFactSheet";
import {
  Editorial25DReceipt,
  Editorial25DReceiptProps,
} from "./Editorial25DReceipt";
import { Editorial25DOutro, Editorial25DOutroProps } from "./Editorial25DOutro";
import {
  Editorial25DStoryBeat,
  Editorial25DStoryBeatProps,
} from "./Editorial25DStoryBeat";
import {
  Edutainment3DNpcStage,
  Edutainment3DNpcStageProps,
} from "./Edutainment3DNpcStage";
import { LowPoly3DStage, LowPoly3DStageProps } from "./LowPoly3DStage";
import {
  BlockyScholarStage,
  BlockyScholarStageProps,
} from "./BlockyScholarStage";
import { EditorialFlowClipStage } from "./components/EditorialFlowClipStage";
import {
  CaptionBurst,
  EditorialKineticCaptions,
} from "./components/EditorialKineticCaptions";
import { EditorialSourceBadge } from "./components/EditorialSourceBadge";
import { CleanVerifiedBadge } from "./components/CleanVerifiedBadge";

export interface MasterTimelineBeat {
  beatId: string;
  shotId: string;
  startSec: number;
  durationSec: number;
  transitionIn?: "cut" | "dissolve";
  renderKind:
    | "remotion_graphic"
    | "flow_video"
    | "flow_image"
    | "editorial_story"
    | "npc_3d_stage"
    | "blocky_scholar_stage";
  compositionId?: string;
  componentProps?: Record<string, unknown>;
  mediaUrl?: string;
  rawDurationSec?: number;
  startTrimSec?: number;
  punchIn?: boolean;
  zoomDirection?: "in" | "out";
}

export interface FloatingFactOverlayItem {
  startSec: number;
  endSec: number;
  metric: string;
  label?: string;
}

export interface TikTokRadarMasterProps {
  durationInFrames?: number;
  totalDurationSec?: number;
  visualStyle?: "editorial_25d" | "clean_3d_cinema" | "blocky_scholar_cinema";
  beats: MasterTimelineBeat[];
  captionBursts: CaptionBurst[];
  sourceBadge?: {
    sourceName: string;
    genre?: string;
    startSec: number;
    endSec: number;
  } | null;
  floatingFacts?: FloatingFactOverlayItem[];
  accentColor?: string;
}

interface BeatFadeWrapperProps {
  fadeInFrames: number;
  dramaticAccent?: boolean;
  zIndex: number;
  children: React.ReactNode;
}

const BeatFadeWrapper: React.FC<BeatFadeWrapperProps> = ({
  fadeInFrames,
  dramaticAccent = false,
  zIndex,
  children,
}) => {
  const frame = useCurrentFrame();
  const opacity =
    fadeInFrames > 0
      ? interpolate(frame, [0, fadeInFrames], [0, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      : 1;
  // Micro-acento óptico de 3 frames (~120ms, máx 14% opacidad) solo en revelaciones clave, sutil y cinematográfico
  const accentFlash = dramaticAccent
    ? interpolate(frame, [0, 3], [0.14, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      })
    : 0;

  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        opacity,
        zIndex,
      }}
    >
      {children}
      {accentFlash > 0.005 ? (
        <div
          style={{
            position: "absolute",
            inset: 0,
            background:
              "radial-gradient(circle at 50% 44%, rgba(255, 248, 220, 0.95) 0%, rgba(255, 215, 100, 0.25) 65%, rgba(0,0,0,0) 100%)",
            opacity: accentFlash,
            pointerEvents: "none",
          }}
        />
      ) : null}
    </div>
  );
};

function renderBeatContent(
  beat: MasterTimelineBeat,
  defaultAccent: string,
  visualStyle: "editorial_25d" | "clean_3d_cinema" | "blocky_scholar_cinema"
): React.ReactNode {
  const props = (beat.componentProps || {}) as Record<string, unknown>;
  const flowStyle =
    visualStyle === "editorial_25d" ? "editorial_25d" : "clean_3d_cinema";

  if (beat.renderKind === "flow_video" && beat.mediaUrl) {
    return (
      <EditorialFlowClipStage
        mediaUrl={beat.mediaUrl}
        mediaKind="video"
        rawDurationSec={beat.rawDurationSec || 6.0}
        startTrimSec={beat.startTrimSec || 0.0}
        punchIn={Boolean(beat.punchIn)}
        zoomDirection={beat.zoomDirection || "in"}
        accentColor={String(props.accentColor || defaultAccent)}
        visualStyle={flowStyle}
      />
    );
  }

  if (beat.renderKind === "flow_image" && beat.mediaUrl) {
    return (
      <EditorialFlowClipStage
        mediaUrl={beat.mediaUrl}
        mediaKind="image"
        punchIn={Boolean(beat.punchIn)}
        zoomDirection={beat.zoomDirection || "in"}
        accentColor={String(props.accentColor || defaultAccent)}
        visualStyle={flowStyle}
      />
    );
  }

  if (
    beat.renderKind === "blocky_scholar_stage" ||
    beat.compositionId === "BlockyScholarStage"
  ) {
    return (
      <BlockyScholarStage
        shotId={beat.shotId}
        punchIn={Boolean(beat.punchIn)}
        {...(props as BlockyScholarStageProps)}
      />
    );
  }

  if (beat.compositionId === "LowPoly3DStage") {
    return <LowPoly3DStage {...(props as LowPoly3DStageProps)} />;
  }

  if (
    beat.renderKind === "npc_3d_stage" ||
    beat.compositionId === "Edutainment3DNpcStage"
  ) {
    return (
      <Edutainment3DNpcStage
        shotId={beat.shotId}
        punchIn={Boolean(beat.punchIn)}
        {...(props as Edutainment3DNpcStageProps)}
      />
    );
  }

  if (beat.renderKind === "remotion_graphic") {
    switch (beat.compositionId) {
      case "Editorial25DMap":
        return <Editorial25DMap {...(props as Editorial25DMapProps)} />;
      case "Editorial25DDiagram":
        return <Editorial25DDiagram {...(props as Editorial25DDiagramProps)} />;
      case "Editorial25DReceipt":
        return <Editorial25DReceipt {...(props as Editorial25DReceiptProps)} />;
      case "Editorial25DOutro":
        return <Editorial25DOutro {...(props as Editorial25DOutroProps)} />;
      case "Editorial25DStoryBeat":
        return (
          <Editorial25DStoryBeat {...(props as Editorial25DStoryBeatProps)} />
        );
      case "Editorial25DFactSheet":
      default:
        return (
          <Editorial25DFactSheet {...(props as Editorial25DFactSheetProps)} />
        );
    }
  }

  if (visualStyle === "blocky_scholar_cinema") {
    return (
      <BlockyScholarStage
        shotId={beat.shotId}
        punchIn={Boolean(beat.punchIn)}
        {...(props as BlockyScholarStageProps)}
      />
    );
  }

  if (visualStyle === "clean_3d_cinema") {
    return (
      <Edutainment3DNpcStage
        shotId={beat.shotId}
        punchIn={Boolean(beat.punchIn)}
        {...(props as Edutainment3DNpcStageProps)}
      />
    );
  }

  return (
    <Editorial25DStoryBeat
      shotId={beat.shotId}
      punchIn={Boolean(beat.punchIn)}
      {...(props as Editorial25DStoryBeatProps)}
    />
  );
}

const FloatingFactOverlay: React.FC<{
  items: FloatingFactOverlayItem[];
  accentColor: string;
}> = ({ items, accentColor }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentSec = frame / fps;

  const active = items.find(
    (it) => currentSec >= it.startSec && currentSec <= it.endSec
  );
  if (!active || !active.metric) {
    return null;
  }

  const fade = 0.25;
  const opacity = interpolate(
    currentSec,
    [
      active.startSec,
      active.startSec + fade,
      Math.max(active.startSec + fade, active.endSec - fade),
      active.endSec,
    ],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <div
      style={{
        position: "absolute",
        top: "238px",
        left: "68px",
        width: "840px",
        pointerEvents: "none",
        opacity,
        zIndex: 52,
        fontFamily: "'Montserrat Black', 'Montserrat', sans-serif",
      }}
    >
      {active.label ? (
        <div
          style={{
            fontSize: "21px",
            fontWeight: 800,
            letterSpacing: "2.2px",
            textTransform: "uppercase",
            color: "#E2E8F0",
            WebkitTextStroke: "5px #050811",
            paintOrder: "stroke fill",
            marginBottom: "4px",
          }}
        >
          {active.label}
        </div>
      ) : null}
      <div
        style={{
          fontSize: "80px",
          fontWeight: 900,
          lineHeight: 1.02,
          letterSpacing: "1.4px",
          textTransform: "uppercase",
          color: "#FFE500",
          WebkitTextStroke: "12px #050811",
          paintOrder: "stroke fill",
          textShadow: `0 8px 24px rgba(0,0,0,0.92), 0 0 24px ${accentColor}55`,
        }}
      >
        {active.metric}
      </div>
    </div>
  );
};

/**
 * Composición NLE Maestra de Episodio Completo (TikTok Radar · 1080x1920 @ 24fps).
 * Soporta tanto `clean_3d_cinema` (Edutainment 3D con NPC animado, 90% arte 3D / 10% tipografía limpia)
 * como `editorial_25d` (modo legado de noticias).
 */
export const TikTokRadarMaster: React.FC<TikTokRadarMasterProps> = ({
  visualStyle = "editorial_25d",
  beats = [],
  captionBursts = [],
  sourceBadge = null,
  floatingFacts = [],
  accentColor = "#E5A93C",
}) => {
  const { fps, durationInFrames } = useVideoConfig();
  const DISSOLVE_FRAMES = 7; // ~0.29s @ 24fps
  const isBlockyScholar = visualStyle === "blocky_scholar_cinema";
  const isClean3D = visualStyle === "clean_3d_cinema" || isBlockyScholar;
  const hasAnyFlowClip = beats.some(
    (b) => b.renderKind === "flow_video" || b.renderKind === "flow_image"
  );

  return (
    <div
      style={{
        position: "relative",
        width: "1080px",
        height: "1920px",
        backgroundColor: "#060B14",
        overflow: "hidden",
      }}
    >
      {beats.map((beat, idx) => {
        const fromFrame =
          idx === 0 ? 0 : Math.max(0, Math.round(beat.startSec * fps));
        const rawNextFrame =
          idx + 1 < beats.length
            ? Math.max(fromFrame + 1, Math.round(beats[idx + 1].startSec * fps))
            : durationInFrames;

        const nextIsDissolve =
          !isClean3D &&
          idx + 1 < beats.length &&
          beats[idx + 1].transitionIn === "dissolve";
        const tailFrames = nextIsDissolve ? DISSOLVE_FRAMES : 0;
        const seqDuration = Math.max(
          1,
          Math.min(
            durationInFrames - fromFrame,
            rawNextFrame - fromFrame + tailFrames
          )
        );
        const fadeInFrames =
          !isClean3D && idx > 0 && beat.transitionIn === "dissolve"
            ? DISSOLVE_FRAMES
            : 0;

        const isClimaxBeat =
          isBlockyScholar &&
          Boolean(
            beat.componentProps &&
              (beat.componentProps as Record<string, unknown>).dramaLevel === "climax"
          );

        return (
          <Sequence
            key={`${beat.beatId}-${idx}`}
            from={fromFrame}
            durationInFrames={seqDuration}
            name={`${beat.beatId}_${beat.shotId}`}
          >
            <BeatFadeWrapper
              fadeInFrames={fadeInFrames}
              dramaticAccent={idx > 0 && isClimaxBeat}
              zIndex={idx + 1}
            >
              {renderBeatContent(beat, accentColor, visualStyle)}
            </BeatFadeWrapper>
          </Sequence>
        );
      })}

      {sourceBadge && sourceBadge.sourceName && (!isBlockyScholar || hasAnyFlowClip) ? (
        isClean3D ? (
          <CleanVerifiedBadge
            sourceName={sourceBadge.sourceName}
            startSec={sourceBadge.startSec}
            endSec={sourceBadge.endSec}
            accentColor={accentColor}
          />
        ) : (
          <EditorialSourceBadge
            sourceName={sourceBadge.sourceName}
            genre={sourceBadge.genre}
            startSec={sourceBadge.startSec}
            endSec={sourceBadge.endSec}
          />
        )
      ) : null}

      {isClean3D &&
      (!isBlockyScholar || hasAnyFlowClip) &&
      floatingFacts &&
      floatingFacts.length > 0 ? (
        <FloatingFactOverlay items={floatingFacts} accentColor={accentColor} />
      ) : null}

      <EditorialKineticCaptions
        bursts={captionBursts}
        safeBottomPx={isBlockyScholar ? 505 : 545}
        visualStyle={visualStyle}
      />
    </div>
  );
};
