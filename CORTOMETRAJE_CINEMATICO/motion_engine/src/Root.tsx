import {KarloCover, KarloHybrid, HybridProps} from "./KarloHybrid";
import {
  ShortFilmCover,
  ShortFilmCoverProps,
  ShortFilmMaster,
  ShortFilmMasterProps,
} from "./ShortFilmMaster";
import {SerieMiga, MigaProps} from "./SerieMiga";
import React from "react";
import { Composition, Still } from "remotion";
import { VeritasiumAltimeter, AltimeterProps } from "./VeritasiumAltimeter";
import { VeritasiumTechChip, TechChipProps } from "./VeritasiumTechChip";
import { VeritasiumCyberRadar, CyberRadarProps } from "./VeritasiumCyberRadar";
import { VeritasiumStatComparison, StatComparisonProps } from "./VeritasiumStatComparison";
import { VeritasiumDocumentaryOutro, DocumentaryOutroProps } from "./VeritasiumDocumentaryOutro";
import { VeritasiumBlueprint, BlueprintProps } from "./VeritasiumBlueprint";
import { Editorial25DMap, Editorial25DMapProps } from "./Editorial25DMap";
import { Editorial25DDiagram, Editorial25DDiagramProps } from "./Editorial25DDiagram";
import { Editorial25DFactSheet, Editorial25DFactSheetProps } from "./Editorial25DFactSheet";
import { Editorial25DOutro, Editorial25DOutroProps } from "./Editorial25DOutro";
import { Editorial25DReceipt, Editorial25DReceiptProps } from "./Editorial25DReceipt";
import { Editorial25DStoryBeat, Editorial25DStoryBeatProps } from "./Editorial25DStoryBeat";
import {
  Edutainment3DNpcStage,
  Edutainment3DNpcStageProps,
} from "./Edutainment3DNpcStage";
import { TikTokRadarMaster, TikTokRadarMasterProps } from "./TikTokRadarMaster";
import { LowPoly3DStage, LowPoly3DStageProps } from "./LowPoly3DStage";
import {
  BlockyScholarStage,
  BlockyScholarStageProps,
} from "./BlockyScholarStage";
import { EditorialCover916, EditorialCover916Props } from "./EditorialCover916";
import {
  PersonajeGenjutsuMaster,
  PersonajeGenjutsuMasterProps,
} from "./PersonajeGenjutsuMaster";

export const Root: React.FC = () => {
  return (
    <>
      <Composition id="ShortFilmMaster" component={ShortFilmMaster} fps={24} width={1080} height={1920}
        durationInFrames={24} defaultProps={{cuts:[], durationInFrames:24, colorGrade:"interstellar_cold", energyCurve:[]} as ShortFilmMasterProps}
        calculateMetadata={({props})=>({durationInFrames:Math.max(24, Math.round(props.durationInFrames || 24))})}/>
      <Still id="ShortFilmCover" component={ShortFilmCover} width={1080} height={1920}
        defaultProps={{src:"", title:"", colorGrade:"interstellar_cold"} as ShortFilmCoverProps}/>
      <Composition id="KarloHybrid" component={KarloHybrid} fps={24} width={1080} height={1920}
        durationInFrames={24} defaultProps={{cuts:[], durationInFrames:24} as HybridProps}
        calculateMetadata={({props})=>({durationInFrames:props.durationInFrames})}/>
      <Still id="KarloCover" component={KarloCover} width={1080} height={1920} defaultProps={{src:"",title:""}}/>
      <Composition id="SerieMiga" component={SerieMiga} fps={24} width={1080} height={1920}
        durationInFrames={24} defaultProps={{scenes:[], starts:[0], durationInFrames:24} as MigaProps}
        calculateMetadata={({props})=>({durationInFrames:props.durationInFrames})}/>
      {/* Escena 3D Élite Toy-Brick + Ciencia Académica (Sikelpa + Chetito + Shirusekaii + Gelo) */}
      <Composition
        id="BlockyScholarStage"
        component={BlockyScholarStage}
        durationInFrames={96}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const p = props as BlockyScholarStageProps;
          return { durationInFrames: p.durationInFrames || 96 };
        }}
        defaultProps={{
          worldKind: "sunny_town",
          costume: "investigator",
          emotion: "curious",
          action: "hero_present",
          cameraMove: "hero_push",
          propKind: "none",
          cutawayKind: "none",
          floorClutter: "none",
          brickPlaque: "",
          overheadBadge: "",
          skyCallout: "",
          speaking: true,
          blush: false,
          sweatDrop: false,
          lightningFlash: false,
          crowdCount: 1,
          seed: 11,
        } as BlockyScholarStageProps}
      />
      {/* Escena 3D REAL low-poly (WebGL/Three.js) con personaje rigged animado */}
      <Composition
        id="LowPoly3DStage"
        component={LowPoly3DStage}
        durationInFrames={96}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const p = props as LowPoly3DStageProps;
          return { durationInFrames: p.durationInFrames || 96 };
        }}
        defaultProps={{
          world: "storm_field",
          action: "shock_react",
          camera: "low_hero",
          lightningAtSec: [0.6],
          floatingLabel: "DESCARGA REAL MEDIDA",
          floatingMetric: "300 M VOLTIOS",
          seed: 7,
        } as LowPoly3DStageProps}
      />
      {/* ================================================================= */}
      {/* COMPOSICIONES NLE MAESTRAS DE EPISODIO COMPLETO (100% REMOTION)   */}
      {/* ================================================================= */}
      <Composition
        id="TikTokRadarMaster"
        component={TikTokRadarMaster}
        durationInFrames={1488}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as TikTokRadarMasterProps;
          if (customProps.durationInFrames && customProps.durationInFrames >= 24) {
            return { durationInFrames: Math.round(customProps.durationInFrames) };
          }
          if (customProps.totalDurationSec && customProps.totalDurationSec >= 1) {
            return { durationInFrames: Math.max(24, Math.round(customProps.totalDurationSec * 24)) };
          }
          return { durationInFrames: 1488 };
        }}
        defaultProps={{
          durationInFrames: 1488,
          totalDurationSec: 62.0,
          beats: [
            {
              beatId: "B01",
              shotId: "SH01",
              startSec: 0,
              durationSec: 4.0,
              transitionIn: "cut",
              renderKind: "remotion_graphic",
              compositionId: "Editorial25DMap",
              componentProps: {
                kicker: "CORREDOR AÉREO",
                headline: "DESVÍO PREVENTIVO EN RUTA",
                markerIcon: "plane",
                origin: { name: "MADRID", code: "MAD", lon: -3.7038, lat: 40.4168 },
                highlightCountries: ["Spain"],
              },
            },
          ],
          captionBursts: [],
          sourceBadge: null,
          accentColor: "#E5A93C",
        }}
      />

      <Composition
        id="PersonajeGenjutsuMaster"
        component={PersonajeGenjutsuMaster}
        durationInFrames={288}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as PersonajeGenjutsuMasterProps;
          return { durationInFrames: Math.max(24, Math.round(customProps.durationInFrames || 288)) };
        }}
        defaultProps={{
          durationInFrames: 288,
          kf1ImageUrl: "",
          kf2ImageUrl: "",
          i2vVideoUrl: "",
          cueSec: 5.5,
          transitionDurSec: 0.42,
          subtitleBursts: [],
          marginBottomPx: 340,
        }}
      />

      <Still
        id="EditorialCover916"
        component={EditorialCover916 as React.FC<EditorialCover916Props>}
        width={1080}
        height={1920}
        defaultProps={{
          bgImageUrl: "",
          badgeLabel: "AVIACIÓN · ANÁLISIS",
          accentColor: "#E5A93C",
          headlineLines: [
            { text: "EL GIRO", color: "#FFFFFF" },
            { text: "QUE EVITÓ", color: "#FFE500" },
            { text: "EL COLAPSO", color: "#FFFFFF" },
          ],
        }}
      />

      {/* ================================================================= */}
      {/* SUITE PRINCIPAL: ANIMACIÓN EDITORIAL 2.5D TÁCTIL                  */}
      {/* ================================================================= */}
      <Composition
        id="Editorial25DMap"
        component={Editorial25DMap}
        durationInFrames={120}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as Editorial25DMapProps & { durationInFrames?: number };
          return { durationInFrames: customProps.durationInFrames || 120 };
        }}
        defaultProps={{
          kicker: "LOCALIZACIÓN DEL REPORTE",
          headline: "MAPA EDITORIAL EN PERSPECTIVA",
          markerIcon: "plane",
          origin: { name: "MADRID", code: "MAD", lon: -3.7038, lat: 40.4168 },
          highlightCountries: ["Spain"],
          stampText: "REGISTRO ACTIVO",
          cardKicker: "COORDENADAS VERIFICADAS",
          cardHeadline: "CONTEXTO GEOGRÁFICO",
          cardLines: [
            "UBICACIÓN REPORTADA EN PRENSA OFICIAL",
            "SEGUIMIENTO CARTOGRÁFICO EN TIEMPO REAL",
          ],
          accentColor: "#E5A93C",
          alertColor: "#E63946",
        }}
      />

      <Composition
        id="Editorial25DDiagram"
        component={Editorial25DDiagram}
        durationInFrames={120}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as Editorial25DDiagramProps & { durationInFrames?: number };
          return { durationInFrames: customProps.durationInFrames || 120 };
        }}
        defaultProps={{
          kicker: "DECONSTRUCCIÓN TÉCNICA",
          headline: "EL MECANISMO DETRÁS DE LA NOTICIA",
          diagramKind: "aircraft",
          calloutTitle: "PUNTO CRÍTICO",
          calloutDetail: "ALERTA PREVENTIVA",
          secondaryLabel: "RESPUESTA TÉCNICA",
          secondaryCallout: "PROTOCOLO DE SEGURIDAD",
          bottomStamp: "CLAVE OPERATIVA",
          bottomTakeaway: "PRIORIZAR EL MARGEN ANTE LO INCIERTO",
          accentColor: "#E5A93C",
          alertColor: "#E63946",
        }}
      />

      <Composition
        id="Editorial25DFactSheet"
        component={Editorial25DFactSheet}
        durationInFrames={120}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as Editorial25DFactSheetProps & { durationInFrames?: number };
          return { durationInFrames: customProps.durationInFrames || 120 };
        }}
        defaultProps={{
          kicker: "EVIDENCIA DEL REPORTE",
          headline: "EL DATO QUE EXPLICA EL CASO",
          mode: "comparison",
          heroValue: "CLAVE",
          heroUnit: "DATO REPORTADO",
          heroCaption: "PARÁMETRO CONTRASTADO EN EL REPORTE",
          leftLabel: "CONDICIÓN PREVISTA",
          leftValue: "OPERACIÓN ESTÁNDAR",
          leftRatio: 42,
          rightLabel: "HECHO CONFIRMADO",
          rightValue: "MANIOBRA PREVENTIVA",
          rightRatio: 88,
          sourceStamp: "FUENTE OFICIAL",
          bottomTakeaway: "EL MARGEN DE SEGURIDAD DEFINE EL DESENLACE",
          accentColor: "#E5A93C",
          alertColor: "#E63946",
        }}
      />

      <Composition
        id="Editorial25DReceipt"
        component={Editorial25DReceipt}
        durationInFrames={120}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as Editorial25DReceiptProps & { durationInFrames?: number };
          return { durationInFrames: customProps.durationInFrames || 120 };
        }}
        defaultProps={{
          kicker: "EVIDENCIA DOCUMENTAL",
          headline: "LO QUE CONFIRMA EL REPORTE",
          sourceName: "PRENSA OFICIAL",
          publicationDate: "REGISTRO CONTRASTADO",
          articleTitle: "Reporte técnico verificado en fuentes primarias",
          receiptQuote: "Los registros operativos confirman la detección temprana de una anomalía antes de comprometer la seguridad del sistema.",
          highlightPhrase: "detección temprana de una anomalía",
          keyMetricBadge: "",
          bottomTakeaway: "LA EVIDENCIA DOCUMENTAL EXPLICA EL GIRO DEL CASO",
          accentColor: "#E5A93C",
          alertColor: "#E63946",
        }}
      />

      <Composition
        id="Editorial25DOutro"
        component={Editorial25DOutro}
        durationInFrames={144}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as Editorial25DOutroProps & { durationInFrames?: number };
          return { durationInFrames: customProps.durationInFrames || 144 };
        }}
        defaultProps={{
          kicker: "PRIMEROS PRINCIPIOS",
          headline: "LO QUE DEJA ESTE CASO",
          quote: "La seguridad moderna no depende de esperar la falla, sino de actuar antes de perder el margen.",
          takeaway: "CRITERIO PREVENTIVO ANTE LO IMPREVISTO",
          sourceTag: "PRENSA OFICIAL VERIFICADA",
          accentColor: "#E5A93C",
          alertColor: "#E63946",
        }}
      />

      <Composition
        id="Editorial25DStoryBeat"
        component={Editorial25DStoryBeat}
        durationInFrames={120}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as Editorial25DStoryBeatProps & { durationInFrames?: number };
          return { durationInFrames: customProps.durationInFrames || 120 };
        }}
        defaultProps={{
          shotId: "SH02",
          kicker: "SECUENCIA DOCUMENTAL",
          headline: "RECONSTRUCCIÓN DEL CASO",
          narrativeExcerpt: "Los sistemas de respaldo operan bajo márgenes diseñados para contener cualquier desviación antes de que escale.",
          visualAction: "ESCENA DE CONTEXTO OPERATIVO",
          actNumber: 2,
          sceneTheme: "aviation",
          punchIn: false,
          accentColor: "#E5A93C",
          alertColor: "#E63946",
          sourceStamp: "ARCHIVO EDITORIAL",
        }}
      />

      {/* ================================================================= */}
      {/* SUITE CLEAN 3D CINEMA: ESCENARIOS FANTÁSTICOS + NPC 3D ANIMADO    */}
      {/* ================================================================= */}
      <Composition
        id="Edutainment3DNpcStage"
        component={Edutainment3DNpcStage}
        durationInFrames={120}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as Edutainment3DNpcStageProps & { durationInFrames?: number };
          return { durationInFrames: customProps.durationInFrames || 120 };
        }}
        defaultProps={{
          shotId: "SH03",
          worldKind: "bio_cutaway",
          sceneVariant: "cutaway_scan",
          floatingMetric: "30,000 °C",
          floatingLabel: "TEMPERATURA VERIFICADA",
          verificationBadge: "✓ CIENCIA VERIFICADA",
          punchIn: false,
          accentColor: "#38BDF8",
        }}
      />

      {/* ALIAS DE COMPATIBILIDAD LEGADA (NO USADOS POR EL ROUTER POR DEFECTO) */}
      <Composition
        id="VeritasiumAltimeter"
        component={VeritasiumAltimeter}
        durationInFrames={120}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as AltimeterProps & { durationInFrames?: number };
          return { durationInFrames: customProps.durationInFrames || 120 };
        }}
        defaultProps={{
          title: "REGISTRO DE TELEMETRÍA DE CABINA",
          subtitle: "ALTITUD Y TASA DE DESCENSO CRÍTICA",
          initialAlt: 35000,
          finalAlt: 3200,
          flightNumber: "FL-892 MAYDAY",
          warningText: "ALERTA: PULL UP · TERRAIN AHEAD",
          descentRate: "-3,400 FPM",
        }}
      />
      <Composition
        id="VeritasiumTechChip"
        component={VeritasiumTechChip}
        durationInFrames={120}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as TechChipProps & { durationInFrames?: number };
          return { durationInFrames: customProps.durationInFrames || 120 };
        }}
        defaultProps={{
          title: "ARQUITECTURA DE SILICIO 2NM",
          subtitle: "LITOGRAFÍA EXTREMA EUV Y NANOSHEETS GAA",
          nodeSize: "2 NM",
          transistorCount: "33.7 BILLONES",
          efficiencyGain: "+30% EFICIENCIA / +15% VELOCIDAD",
          architectureTag: "GAA NANOSHEET 3D",
        }}
      />
      <Composition
        id="VeritasiumCyberRadar"
        component={VeritasiumCyberRadar}
        durationInFrames={120}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as CyberRadarProps & { durationInFrames?: number };
          return { durationInFrames: customProps.durationInFrames || 120 };
        }}
        defaultProps={{
          title: "ATAQUE DDOS MULTIVECTORIAL DETECTADO",
          subtitle: "COLAPSO DE ENRUTAMIENTO BGP Y SOBRECARGA DE NODOS",
          packetRate: "14.8 M PPS",
          cveSeverity: "CVSS 9.8 · CRÍTICO",
          threatVector: "ZERO-DAY EXPLOITATION",
          targetCount: "184 NODOS COMPROMETIDOS",
        }}
      />
      <Composition
        id="VeritasiumStatComparison"
        component={VeritasiumStatComparison}
        durationInFrames={120}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as StatComparisonProps & { durationInFrames?: number };
          return { durationInFrames: customProps.durationInFrames || 120 };
        }}
        defaultProps={{
          title: "ESCALA DE IMPACTO Y TELEMETRÍA",
          subtitle: "COMPARATIVA DE MAGNITUD TÉCNICA Y OPERATIVA",
          labelA: "PARÁMETRO BASE",
          valA: "FASE 01",
          percentA: 28,
          labelB: "UMBRAL REPORTADO",
          valB: "FASE 02",
          percentB: 94,
          multiplierTag: "COMPARATIVA TÉCNICA DOCUMENTADA",
          sourceTag: "AUDITORÍA OFICIAL REGISTRADA",
          theme: "universal",
        }}
      />
      <Composition
        id="VeritasiumBlueprint"
        component={VeritasiumBlueprint}
        durationInFrames={120}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as BlueprintProps & { durationInFrames?: number };
          return { durationInFrames: customProps.durationInFrames || 120 };
        }}
        defaultProps={{
          title: "ARQUITECTURA Y ESQUEMA TÉCNICO",
          subtitle: "ANÁLISIS DE SUBSISTEMAS Y SUPERFICIES CRÍTICAS",
          primaryLabel: "SISTEMA PRIMARIO",
          primaryValue: "INTEGRIDAD ESTRUCTURAL VERIFICADA",
          secondaryLabel: "PROTOCOLO DE CONTROL",
          secondaryValue: "REDUNDANCIA OPERATIVA ACTIVA",
          blueprintTag: "ESQUEMA TÉCNICO · SH03",
          sourceTag: "DOCUMENTACIÓN OFICIAL",
          theme: "universal",
        }}
      />
      <Composition
        id="VeritasiumDocumentaryOutro"
        component={VeritasiumDocumentaryOutro}
        durationInFrames={144}
        fps={24}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          const customProps = props as DocumentaryOutroProps & { durationInFrames?: number };
          return { durationInFrames: customProps.durationInFrames || 144 };
        }}
        defaultProps={{
          quote: "La frontera tecnológica no espera permisos: redefine cada sistema crítico en tiempo real.",
          takeaway: "ANÁLISIS DOCUMENTAL VERIFICADO",
          sourceTag: "COBERTURA OFICIAL · TIKTOK RADAR",
        }}
      />
    </>
  );
};
