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
import { EditorialFlowClipStage } from "./components/EditorialFlowClipStage";
import {
  CaptionBurst,
  EditorialKineticCaptions,
} from "./components/EditorialKineticCaptions";
import { EditorialSourceBadge } from "./components/EditorialSourceBadge";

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
    | "editorial_story";
  compositionId?: string;
  componentProps?: Record<string, unknown>;
  mediaUrl?: string;
  rawDurationSec?: number;
  startTrimSec?: number;
  punchIn?: boolean;
  zoomDirection?: "in" | "out";
}

export interface TikTokRadarMasterProps {
  durationInFrames?: number;
  totalDurationSec?: number;
  beats: MasterTimelineBeat[];
  captionBursts: CaptionBurst[];
  sourceBadge?: {
    sourceName: string;
    genre?: string;
    startSec: number;
    endSec: number;
  } | null;
  accentColor?: string;
}

interface BeatFadeWrapperProps {
  fadeInFrames: number;
  zIndex: number;
  children: React.ReactNode;
}

const BeatFadeWrapper: React.FC<BeatFadeWrapperProps> = ({
  fadeInFrames,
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
    </div>
  );
};

function renderBeatContent(
  beat: MasterTimelineBeat,
  defaultAccent: string
): React.ReactNode {
  const props = (beat.componentProps || {}) as Record<string, unknown>;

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

  return (
    <Editorial25DStoryBeat
      shotId={beat.shotId}
      punchIn={Boolean(beat.punchIn)}
      {...(props as Editorial25DStoryBeatProps)}
    />
  );
}

/**
 * Composición NLE Maestra de Episodio Completo (TikTok Radar · 1080x1920 @ 24fps).
 * Ensambla en una sola pasada nativa de Remotion:
 * 1. Todos los beats Audio-First (hard cuts dentro del acto + cross-dissolves suaves entre actos, 0.00s de deriva).
 * 2. Escenas vectoriales Editorial 2.5D directas en React (cero re-codificación intermedia).
 * 3. Clips cinemáticos de Google Flow (<OffthreadVideo>) o dioramas narrativos 2.5D de respaldo.
 * 4. Tarjeta de fuente verificada y subtítulos cinéticos palabra a palabra en Safe Zone.
 */
export const TikTokRadarMaster: React.FC<TikTokRadarMasterProps> = ({
  beats = [],
  captionBursts = [],
  sourceBadge = null,
  accentColor = "#E5A93C",
}) => {
  const { fps, durationInFrames } = useVideoConfig();
  const DISSOLVE_FRAMES = 7; // ~0.29s @ 24fps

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
      {beats.map((beat, idx) => {
        const fromFrame =
          idx === 0 ? 0 : Math.max(0, Math.round(beat.startSec * fps));
        const rawNextFrame =
          idx + 1 < beats.length
            ? Math.max(fromFrame + 1, Math.round(beats[idx + 1].startSec * fps))
            : durationInFrames;

        const nextIsDissolve =
          idx + 1 < beats.length && beats[idx + 1].transitionIn === "dissolve";
        const tailFrames = nextIsDissolve ? DISSOLVE_FRAMES : 0;
        const seqDuration = Math.max(
          1,
          Math.min(durationInFrames - fromFrame, rawNextFrame - fromFrame + tailFrames)
        );
        const fadeInFrames =
          idx > 0 && beat.transitionIn === "dissolve" ? DISSOLVE_FRAMES : 0;

        return (
          <Sequence
            key={`${beat.beatId}-${idx}`}
            from={fromFrame}
            durationInFrames={seqDuration}
            name={`${beat.beatId}_${beat.shotId}`}
          >
            <BeatFadeWrapper fadeInFrames={fadeInFrames} zIndex={idx + 1}>
              {renderBeatContent(beat, accentColor)}
            </BeatFadeWrapper>
          </Sequence>
        );
      })}

      {sourceBadge && sourceBadge.sourceName ? (
        <EditorialSourceBadge
          sourceName={sourceBadge.sourceName}
          genre={sourceBadge.genre}
          startSec={sourceBadge.startSec}
          endSec={sourceBadge.endSec}
        />
      ) : null}

      <EditorialKineticCaptions bursts={captionBursts} safeBottomPx={545} />
    </div>
  );
};
