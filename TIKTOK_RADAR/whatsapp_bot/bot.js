#!/usr/bin/env node
/**
 * TIKTOK RADAR · Bot Nativo y Permanente de WhatsApp Web para Servidor AWS
 * 1. Funciona 100% en tu servidor AWS, sin intermediarios ni servicios de terceros.
 * 2. Guarda la sesión en disco (.wwebjs_auth) para no volver a pedir QR tras reiniciar.
 * 3. Identidad: El número vinculado en AWS (+51902893413) es el AGENTE ANTIGRAVITY.
 * 4. El usuario le escribe desde su número personal y Antigravity le responde:
 *    - Enviar vídeos MP4 generados (!video).
 *    - Condición del proyecto y planos completados (!condicion / !proyecto).
 *    - Reporte de fallas y estabilidad (!fallas / !reporte).
 *    - Estado del servidor AWS (!estado / !servidor).
 *    - Comandos de producción (!generar / !parar).
 *    - Inteligencia Artificial: Responde dudas en lenguaje natural con Antigravity (`agy`).
 * 5. Expone API local HTTP (puerto 5050) para que Python envíe alertas automáticas y vídeos al dueño.
 */

const express = require('express');
const { Chat, Client, LocalAuth, MessageMedia } = require('whatsapp-web.js');
const qrcode = require('qrcode-terminal');
const fs = require('fs');
const path = require('path');
const os = require('os');
const { exec, spawn } = require('child_process');

const {
  findSentDocument,
  findSentCover,
  serializedMessageId,
  hasApprovedVisualReview,
  readApprovedDelivery,
  deliverReviewedCover,
  readReceipt,
  writeReceipt,
  confirmsMessage,
  BoundedIdSet,
  RecentConversationBuffer,
  buildAgyWhatsAppPrompt,
  resolveWorkspaceDir,
  resolveChromePath,
  authorizeMessage,
  parseGenerateCommand,
  classifyWhatsAppIntent,
  resolveNaturalIntentWithGemini,
} = require('./bot_helpers');
const { loadEnvVarsFromFiles, transcribeAudioBase64 } = require('./audio_transcriber');

const PORT = process.env.PORT || 5050;
const AUTH_DIR = path.join(os.homedir(), '.wwebjs_auth');
const OWNER_FILE = path.join(os.homedir(), '.whatsapp_owner.json');
const STATUS_FILE = path.join(os.homedir(), '.tiktok_radar_status.json');
const QR_FILE = path.join(__dirname, 'qr_ascii.txt');
const WORKSPACE_DIR = resolveWorkspaceDir(__dirname);
const AGY_BIN = path.join(os.homedir(), '.local/bin/agy');

let isReady = false;
let currentQR = null;
let ownerWid = null;
let botWid = null;
let botLid = null;
let activeProductionChild = null;
let activeAgyChild = null;
let activeRecoveryPromise = null;
const productionQueue = [];
const sentMessageIds = new BoundedIdSet(500);
const processedMsgIds = new BoundedIdSet(500);
const recentChatBuffer = new RecentConversationBuffer(8, 280);
const agyQueue = [];
let agyRunning = false;

// Cargar número de dueño si ya estaba guardado
function loadOwner() {
  ownerWid = readReceipt(OWNER_FILE)?.ownerWid || null;
}
loadOwner();

function isProductionProcessRunning() {
  if (activeProductionChild && activeProductionChild.exitCode === null && !activeProductionChild.killed) {
    return Promise.resolve(true);
  }
  return new Promise((resolve) => {
    exec('ps aux | grep -E "ejecutar_todo\\.py|pipeline_autonomo\\.py|flow_generator\\.py|ensamblador_final\\.py" | grep -v grep', (err, stdout) => {
      resolve(Boolean(stdout && stdout.trim()));
    });
  });
}

// -----------------------------------------------------------------------------
// Funciones de Inspección del Proyecto y Servidor
// -----------------------------------------------------------------------------

function findLatestVideos(limit = 1) {
  const entregasDir = path.join(WORKSPACE_DIR, 'entregas');
  if (!fs.existsSync(entregasDir)) return [];

  let candidates = [];
  function walk(dir, depth = 0) {
    try {
      const items = fs.readdirSync(dir);
      for (const item of items) {
        if (item === '_build_nle' || item === 'shots' || item === 'fuentes' || item.startsWith('.')) continue;
        const full = path.join(dir, item);
        const stat = fs.statSync(full);
        if (stat.isDirectory() && depth < 1) {
          walk(full, depth + 1);
        } else if (!stat.isDirectory() && item.endsWith('.mp4') && !item.includes('_QC_')) {
          candidates.push({ path: full, size: stat.size, mtime: stat.mtimeMs, name: item });
        }
      }
    } catch (e) {}
  }
  walk(entregasDir);

  if (candidates.length === 0) return [];

  // Priorizar NOTICIERO_FINAL_62S.mp4 si existe, luego *FINAL*.mp4, luego más reciente
  candidates.sort((a, b) => {
    const aExact = a.name === 'NOTICIERO_FINAL_62S.mp4' ? 2 : (a.name.includes('FINAL') ? 1 : 0);
    const bExact = b.name === 'NOTICIERO_FINAL_62S.mp4' ? 2 : (b.name.includes('FINAL') ? 1 : 0);
    if (aExact !== bExact) return bExact - aExact;
    return b.mtime - a.mtime;
  });

  const approved = [];
  const seenDirs = new Set();
  const maxItems = Math.max(1, Math.min(10, Number(limit) || 1));
  for (const video of candidates) {
    const dir = path.dirname(video.path);
    if (seenDirs.has(dir)) continue;
    if (hasApprovedVisualReview(dir)) {
      seenDirs.add(dir);
      approved.push(video);
      if (approved.length >= maxItems) break;
    }
  }
  return approved;
}

function findLatestVideo() {
  return findLatestVideos(1)[0] || null;
}

function readProductionStatus() {
  try {
    if (fs.existsSync(STATUS_FILE)) {
      const parsed = JSON.parse(fs.readFileSync(STATUS_FILE, 'utf8'));
      if (parsed && typeof parsed === 'object') return parsed;
    }
  } catch (e) {}
  return {};
}

function isDetachedFrameError(err) {
  const msg = String((err && err.message) || err || '');
  return /detached Frame|Execution context was destroyed|Target closed|Session closed|Protocol error/i.test(msg);
}

async function recoverWhatsAppClient(reason = 'sesión desconectada') {
  if (activeRecoveryPromise) {
    return activeRecoveryPromise;
  }
  activeRecoveryPromise = (async () => {
    console.warn(`[WA-BOT SELF-HEAL] 🔄 Auto-recuperando cliente WhatsApp (${reason})...`);
    isReady = false;
    try {
      await client.destroy();
    } catch (e) {}
    cleanStaleChromeLocks(AUTH_DIR);
    await new Promise((r) => setTimeout(r, 1800));
    try {
      await client.initialize();
    } catch (initErr) {
      console.error('[WA-BOT SELF-HEAL] Error al reinicializar cliente:', initErr.message);
    }
    for (let i = 0; i < 40; i++) {
      if (isReady) break;
      await new Promise((r) => setTimeout(r, 1000));
    }
    return isReady;
  })().finally(() => {
    activeRecoveryPromise = null;
  });
  return activeRecoveryPromise;
}

async function trackAndSend(targetWid, content, options = undefined) {
  try {
    const sent = await client.sendMessage(targetWid, content, options);
    sentMessageIds.add(serializedMessageId(sent?.id));
    return sent;
  } catch (err) {
    if (isDetachedFrameError(err)) {
      const recovered = await recoverWhatsAppClient(err.message);
      if (recovered) {
        const retrySent = await client.sendMessage(targetWid, content, options);
        sentMessageIds.add(serializedMessageId(retrySent?.id));
        return retrySent;
      }
    }
    throw err;
  }
}

const activeDeliveries = new Map();

function sendDeliveryPackage(targetWid, deliveryDir, reuseSent = false) {
  const key = JSON.stringify([targetWid, path.resolve(deliveryDir)]);
  if (!activeDeliveries.has(key)) {
    activeDeliveries.set(key, deliverPackage(targetWid, deliveryDir, reuseSent)
      .finally(() => activeDeliveries.delete(key)));
  }
  return activeDeliveries.get(key);
}

async function deliverPackage(targetWid, deliveryDir, reuseSent) {
  const approved = readApprovedDelivery(deliveryDir);
  if (!approved) {
    throw new Error('Entrega bloqueada. Comprueba el QC, la revisión visual y las huellas del MP4 y la portada.');
  }
  const {master, cover, masterHash, coverHash, meta, qc} = approved;
  const newsTitle = meta.title || meta.noticia?.titulo || path.basename(deliveryDir);
  let tiktokCaption = meta.tiktok_caption || '';
  const hashtags = meta.hashtags_str || '#tiktoknoticias #parati #fyp #ultimahora #noticiashoy';
  let durationSec = typeof meta.duration_seconds === 'number' ? meta.duration_seconds : meta.audio_duration;
  if (typeof durationSec !== 'number') durationSec = null;
  const hashtagsPath = path.join(deliveryDir, 'HASHTAGS_TIKTOK.txt');
  if (!tiktokCaption && fs.existsSync(hashtagsPath)) {
    tiktokCaption = fs.readFileSync(hashtagsPath, 'utf8');
  }

  const sizeMb = (master.length / (1024 * 1024)).toFixed(1);
  const fileHash = Buffer.from(masterHash, 'hex').toString('base64');
  const coverFileHash = Buffer.from(coverHash, 'hex').toString('base64');
  const coverTitleTag = `📌 *Titular:* ${newsTitle}`;
  let chat = null;
  if (typeof client.getChatById === 'function') {
    try {
      chat = await client.getChatById(targetWid);
    } catch (e) {
      chat = null;
    }
  }
  if (!chat) {
    chat = new Chat(client, { id: { _serialized: targetWid } });
  }
  const recentDocument = async (since = 0) => findSentDocument(
    await chat.fetchMessages({ limit: 24, fromMe: true }), fileHash, since, `🎬 *${newsTitle}*`
  );
  const recentCover = async (since = 0) => findSentCover(
    await chat.fetchMessages({ limit: 24, fromMe: true }), coverFileHash, since, coverTitleTag
  );
  const coverReceipt = await deliverReviewedCover({
    deliveryDir, targetWid, masterHash, coverHash, reuseSent,
    sendCover: () => trackAndSend(targetWid, new MessageMedia('image/jpeg', cover.toString('base64'), 'PORTADA_TIKTOK_916.jpg'), {
      caption: `🖼️ *PORTADA OFICIAL 9:16 (MINIATURA TIKTOK)*\n📌 *Titular:* ${newsTitle}\n📐 *Formato:* 1080x1920 (Safe Zone 3:4 centrado)\n💡 _Usa esta portada al subir tu vídeo a TikTok para maximizar clics._`,
      waitUntilMsgSent: true,
    }),
    lookup: id => client.getMessageById(id),
    recentCover,
  });
  const ownerReceiptPath = reuseSent && targetWid === ownerWid
    ? path.join(deliveryDir, 'WHATSAPP_RECIBO.json') : null;
  const fallbackOwnerReceiptPath = !reuseSent && targetWid === ownerWid
    ? path.join(deliveryDir, 'WHATSAPP_RECIBO.json') : null;
  function receiptFor(messageId, ack, serializedId) {
    const record = {messageId, ack, sha256_master: masterHash, sha256_portada: coverHash,
      portada_messageId: coverReceipt.portada_messageId, portada_ack: coverReceipt.portada_ack,
      destinatario_sha256: coverReceipt.destinatario_sha256};
    if (serializedId) record.documento_id_serializado = serializedId;
    if (ownerReceiptPath) {
      writeReceipt(ownerReceiptPath, {...record, comprobado_utc: new Date().toISOString()});
    } else if (fallbackOwnerReceiptPath && confirmsMessage(messageId, ack) && !fs.existsSync(fallbackOwnerReceiptPath)) {
      writeReceipt(fallbackOwnerReceiptPath, {...record, comprobado_utc: new Date().toISOString()});
    }
    return record;
  }
  if (reuseSent) {
    // El recibo histórico del monitor acredita el MP4 del dueño aunque el chat ya no lo liste.
    const saved = ownerReceiptPath && readReceipt(ownerReceiptPath);
    if (saved?.sha256_master === masterHash && (!saved.destinatario_sha256 ||
        saved.destinatario_sha256 === coverReceipt.destinatario_sha256)) {
      if (confirmsMessage(saved.messageId, saved.ack)) return receiptFor(saved.messageId, saved.ack);
      if (saved.documento_id_serializado) {
        const pending = await client.getMessageById(saved.documento_id_serializado);
        if (findSentDocument([pending], fileHash)) return receiptFor(pending.id.id, pending.ack);
        if (pending?.ack !== -1) {
          const confirmed = await recentDocument();
          if (confirmed) return receiptFor(confirmed.id.id, confirmed.ack);
          throw new Error('El documento anterior sigue pendiente de confirmación.');
        }
      }
    }
    const existing = await recentDocument();
    if (existing) return receiptFor(existing.id.id, existing.ack);
  }

  // 4. Enviar vídeo final MP4 con descripción y hashtags listos para copiar
  const verdictEmoji = qc.verdict === 'PASS' ? '✅' : '⚠️';
  const lufs = qc.audio_qc?.integrated_lufs;
  const lufsVal = lufs == null ? 'LUFS N/D' : `${lufs} LUFS`;
  if (typeof qc.stream_info?.duration === 'number') {
    durationSec = qc.stream_info.duration;
  } else if (typeof qc.video_qc?.duration_s === 'number') {
    durationSec = qc.video_qc.duration_s;
  }
  const qcStatusLine = `🎯 *Auditoría Broadcast QC:* ${qc.verdict} ${verdictEmoji} (Score: ${qc.score}/100 | ${lufsVal})\n`;

  const durationLabel = durationSec ? `${durationSec.toFixed(1)}s` : '>=60s';
  const videoCaption =
    `🎬 *${newsTitle}*\n` +
    `📦 Tamaño: ${sizeMb} MB | ⏱️ ${durationLabel} (>60s Monetizable)\n` +
    `💎 *Calidad:* Documento MP4 100% Nativo (cero compresión WhatsApp)\n` +
    qcStatusLine + `\n` +
    `📝 *TEXTO Y HASHTAGS LISTOS PARA COPIAR:*\n` +
    `━━━━━━━━━━━━━━━━━━━━\n` +
    `${tiktokCaption || hashtags}\n` +
    `━━━━━━━━━━━━━━━━━━━━\n\n` +
    `_Generado de forma autónoma por TikTok Radar._`;

  const videoMedia = new MessageMedia('video/mp4', master.toString('base64'), 'NOTICIERO_FINAL_62S.mp4');
  // Enviar siempre el MP4 como documento para evitar la recompresión de WhatsApp y preservar calidad nativa 1080x1920
  const sendAsDoc = true;
  const since = Math.floor(Date.now() / 1000) - 2;
  let document;
  let sendError;
  try {
    document = await client.sendMessage(targetWid, videoMedia, {
      caption: videoCaption,
      sendMediaAsDocument: sendAsDoc,
      waitUntilMsgSent: true,
    });
  } catch (err) {
    sendError = err;
    if (isDetachedFrameError(err)) await recoverWhatsAppClient(err.message);
  }
  const documentKey = serializedMessageId(document?.id);
  if (ownerReceiptPath && document?.fromMe && document.type === 'document' && document.id?.id &&
      documentKey && document.ack !== -1 && !findSentDocument([document], fileHash, since)) {
    receiptFor(document.id.id, 0, documentKey);
  }
  // WhatsApp puede guardar el documento aunque sendMessage no devuelva su modelo.
  for (const delay of [0, 1000, 2500, 5000]) {
    if (findSentDocument([document], fileHash, since)) break;
    if (delay) await new Promise(resolve => setTimeout(resolve, delay));
    document = await recentDocument(since);
  }
  if (!findSentDocument([document], fileHash, since)) {
    throw sendError || new Error('WhatsApp aún no confirma el documento con la huella del MP4.');
  }
  sentMessageIds.add(serializedMessageId(document.id));
  const receipt = receiptFor(document.id.id, document.ack);
  console.log(`[WA-BOT] ${new Date().toISOString()} MP4 ${path.basename(deliveryDir)} (${sizeMb} MB) id=${receipt.messageId} ack=${receipt.ack}`);
  return receipt;
}

function formatProgressBar(pct) {
  const clamped = Math.max(0, Math.min(100, Math.round(Number(pct) || 0)));
  const filled = Math.round(clamped / 10);
  return `[${'█'.repeat(filled)}${'░'.repeat(10 - filled)}] ${clamped}%`;
}

function buildLiveStatusSummary(isRunning, liveStatus) {
  if (isRunning && liveStatus.state === 'running') {
    const pct = Number.isFinite(Number(liveStatus.progress_pct)) ? `${Math.round(Number(liveStatus.progress_pct))}%` : 'en progreso';
    const detail = liveStatus.step_detail ? ` (${liveStatus.step_detail})` : '';
    const eta = Number.isFinite(Number(liveStatus.eta_sec)) && Number(liveStatus.eta_sec) > 0
      ? ` | ETA ~${Math.ceil(Number(liveStatus.eta_sec) / 60)} min`
      : '';
    return `PRODUCIENDO AHORA MISMO: ${pct} - ${liveStatus.phase || 'Procesando'}${detail}${eta} | Tema: "${liveStatus.title || liveStatus.topic || liveStatus.target || 'En curso'}"`;
  }
  if (liveStatus.state === 'failed' || liveStatus.state === 'blocked_qc') {
    return `LIBRE (sin render activo). Última ejecución se detuvo (${liveStatus.state}): ${String(liveStatus.last_error || '').slice(0, 140)}`;
  }
  return `LIBRE (sin render en curso; 100% terminado). Último vídeo completado: "${liveStatus.title || 'listo en entregas'}"`;
}

async function getProjectCondition() {
  const entregasDir = path.join(WORKSPACE_DIR, 'entregas');
  const isRunning = await isProductionProcessRunning();
  const liveStatus = readProductionStatus();
  let newsTitle = 'Sin producciones recientes registradas';
  let dateFolder = 'Ninguna';
  let totalShotsReady = 0;
  let plannedTotal = 10;
  let flowPlanned = 0;
  let motionPlanned = 0;
  let hasFinalVideo = false;
  let finalVideoSize = '0 MB';

  if (fs.existsSync(entregasDir)) {
    const folders = fs.readdirSync(entregasDir)
      .filter(name => !name.startsWith('.') && name !== 'DEMO_LOWPOLY_POLIGONOS_3D' && name !== 'PRUEBA_ELITE_TOY_SCHOLAR')
      .map(name => ({ name, full: path.join(entregasDir, name) }))
      .filter(item => {
        try { return fs.statSync(item.full).isDirectory(); } catch (e) { return false; }
      })
      .sort((a, b) => fs.statSync(b.full).mtimeMs - fs.statSync(a.full).mtimeMs);

    if (folders.length > 0) {
      let chosen = null;
      if (isRunning && liveStatus.delivery_dir && fs.existsSync(liveStatus.delivery_dir)) {
        chosen = { name: path.basename(liveStatus.delivery_dir), full: liveStatus.delivery_dir };
      } else {
        chosen = folders.find(f => fs.existsSync(path.join(f.full, 'NOTICIERO_FINAL_62S.mp4'))) || folders[0];
      }
      dateFolder = chosen.name;
      const shotsDir = path.join(chosen.full, 'shots');
      const migaCacheDir = path.join(chosen.full, '.render_miga');
      if (fs.existsSync(migaCacheDir)) {
        totalShotsReady = fs.readdirSync(migaCacheDir).filter(f => /^SH\d+.*\.mp4$/.test(f)).length;
      } else if (fs.existsSync(shotsDir)) {
        totalShotsReady = fs.readdirSync(shotsDir).filter(f => f.endsWith('.mp4')).length;
      }
      const finalVid = path.join(chosen.full, 'NOTICIERO_FINAL_62S.mp4');
      if (fs.existsSync(finalVid)) {
        hasFinalVideo = true;
        finalVideoSize = (fs.statSync(finalVid).size / (1024 * 1024)).toFixed(1) + ' MB';
      }
      const metaFile = path.join(chosen.full, 'metadata.json');
      const promptFile = path.join(chosen.full, 'PROMPTS_PRODUCCION.json');
      let visualStyle = '';
      let renderEngine = '';
      let beatCount = 0;
      if (fs.existsSync(metaFile)) {
        try {
          const data = JSON.parse(fs.readFileSync(metaFile, 'utf8'));
          newsTitle = data.title || data.noticia?.titulo || newsTitle;
          visualStyle = String(data.visual_style || data.story_metrics?.visualStyle || '');
          renderEngine = String(data.render_engine || '');
          if (Array.isArray(data.beats) && data.beats.length > 0) {
            beatCount = data.beats.length;
          } else if (Array.isArray(data.beat_timeline) && data.beat_timeline.length > 0) {
            beatCount = data.beat_timeline.length;
          }
          const plannedShots = Array.isArray(data.shots) && data.shots.length > 0
            ? data.shots
            : (Array.isArray(data.storyboard) && data.storyboard.length > 0 ? data.storyboard : null);
          if (plannedShots) {
            plannedTotal = plannedShots.length;
            flowPlanned = plannedShots.filter(s => s.render_mode === 'flow' || s.source === 'flow_primario').length;
            motionPlanned = plannedTotal - flowPlanned;
          } else if (beatCount > 0) {
            plannedTotal = beatCount;
          }
        } catch (e) {}
      } else if (fs.existsSync(promptFile)) {
        try {
          const data = JSON.parse(fs.readFileSync(promptFile, 'utf8'));
          newsTitle = data.noticia?.titulo || data.tema || newsTitle;
          if (Array.isArray(data.planos) && data.planos.length > 0) {
            plannedTotal = data.planos.length;
            flowPlanned = data.planos.filter(s => s.render_mode === 'flow').length;
            motionPlanned = plannedTotal - flowPlanned;
          }
        } catch (e) {}
      }

      const isNative3DMaster =
        visualStyle === 'blocky_scholar_cinema' ||
        renderEngine.includes('serie_') ||
        (renderEngine === 'remotion_master_v1' && flowPlanned === 0);
      if (isNative3DMaster && hasFinalVideo) {
        plannedTotal = beatCount || plannedTotal;
        totalShotsReady = plannedTotal;
      } else if (isRunning && Number.isFinite(Number(liveStatus.shots_rendered))) {
        totalShotsReady = Number(liveStatus.shots_rendered);
        if (Number.isFinite(Number(liveStatus.shots_total)) && Number(liveStatus.shots_total) > 0) {
          plannedTotal = Number(liveStatus.shots_total);
        }
      }
    }
  }

  let liveBlock = '';
  if (isRunning) {
    const elapsedSec = liveStatus.started_epoch
      ? Math.max(0, Math.round(Date.now() / 1000 - Number(liveStatus.started_epoch)))
      : 0;
    const mins = Math.floor(elapsedSec / 60);
    const secs = elapsedSec % 60;
    let pct = Number(liveStatus.progress_pct);
    if (!Number.isFinite(pct) || pct <= 0) {
      pct = plannedTotal > 0 && totalShotsReady > 0
        ? Math.min(92, Math.round(25 + (totalShotsReady / plannedTotal) * 62))
        : Math.min(85, Math.max(8, Math.round((elapsedSec / 600) * 85)));
    }
    let etaText = 'calculando...';
    if (Number.isFinite(Number(liveStatus.eta_sec)) && Number(liveStatus.eta_sec) > 0) {
      const rem = Math.round(Number(liveStatus.eta_sec));
      etaText = `~${Math.floor(rem / 60)}m ${rem % 60}s restantes`;
    } else if (pct >= 12 && elapsedSec > 15) {
      const estRem = Math.max(20, Math.round((elapsedSec / pct) * (100 - pct)));
      etaText = `~${Math.floor(estRem / 60)}m ${estRem % 60}s restantes`;
    }
    const activeTopic = liveStatus.title || liveStatus.topic || liveStatus.target || newsTitle || 'En curso';
    const detailLine = liveStatus.step_detail ? `• *Detalle:* ${liveStatus.step_detail}\n` : '';
    liveBlock =
      `• *Avance Total:* \`${formatProgressBar(pct)}\`\n` +
      `• *Fase en Vivo:* ${liveStatus.phase || 'Procesando'}\n` +
      detailLine +
      `• *Tema en Producción:* _${activeTopic}_\n` +
      `• *Tiempo:* ${mins}m ${secs}s transcurridos (${etaText})\n`;
  } else if (liveStatus.state === 'failed' || liveStatus.state === 'blocked_qc') {
    liveBlock =
      `• *Avance:* \`${formatProgressBar(0)}\` (No hay render en curso ahora mismo)\n` +
      `• *Último intento detenido:* \`${String(liveStatus.last_error || 'Revisa !fallas').slice(0, 130)}\`\n`;
  } else {
    liveBlock =
      `• *Avance:* \`${formatProgressBar(hasFinalVideo ? 100 : 0)}\` (${hasFinalVideo ? 'Último vídeo 100% terminado, sin render pendiente' : 'Sin render en curso'})\n`;
  }
  const queueLine =
    productionQueue.length > 0
      ? `• *Cola Autónoma:* ${productionQueue.length} pedido(s) pendiente(s)\n`
      : '';

  const archLine =
    flowPlanned === 0 && totalShotsReady > 0
      ? `${totalShotsReady}/${plannedTotal} escenas 3D nativas`
      : flowPlanned > 0 || motionPlanned > 0
      ? `${totalShotsReady}/${plannedTotal} planos (${flowPlanned} Flow + ${motionPlanned} Remotion/HUD)`
      : `${totalShotsReady}/${plannedTotal} planos`;

  return (
    `📊 *AVANCE Y CONDICIÓN DEL PROYECTO (TIKTOK RADAR 3D)*\n\n` +
    liveBlock +
    `• *Motor Autónomo:* ${isRunning ? '🚀 RENDERIZANDO AHORA MISMO' : '💤 Libre (ningún render corriendo ahora)'}\n` +
    queueLine +
    `• *Último Máster Listo:* _${newsTitle}_ (\`${dateFolder}\`)\n` +
    `• *Planos:* ${archLine} · ${hasFinalVideo ? `MP4 listo (${finalVideoSize})` : '⏳ En preparación'}\n\n` +
    `_Para pedir vídeos ya terminados escribe *"mándame el último video"* o *"mándame los 2 últimos videos"*. Para producir uno nuevo di *"anda generando otro"*._`
  );
}

function getFailureReport() {
  const logFile = path.join(os.homedir(), 'produccion_radar.log');
  const liveStatus = readProductionStatus();
  let issues = [];

  if (fs.existsSync(logFile)) {
    const lines = fs.readFileSync(logFile, 'utf8').split('\n').slice(-120);
    for (const line of lines) {
      if (/ERROR|Exception|Traceback|ScriptReviewError|Falló|FAILED/i.test(line)) {
        issues.push(line.trim());
      }
    }
  }

  const failed = ['failed', 'blocked_qc'].includes(liveStatus.state);
  if (liveStatus.maintenance_warning) {
    issues.push(`Mantenimiento: ${liveStatus.maintenance_warning}`);
  }
  const lastStatusNote =
    failed && liveStatus.last_error
      ? `\n• *Última incidencia registrada:* \`${String(liveStatus.last_error).slice(0, 140)}\` (${liveStatus.failed_at || ''})\n`
      : liveStatus.state === 'completed'
      ? `\n• *Última ejecución:* ✅ Completada (${liveStatus.qc_verdict || 'QC sin registrar'} · ${liveStatus.qc_score ?? 'N/D'}/100)\n`
      : '';

  if (issues.length === 0 && !failed) {
    return (
      `🛡️ *REPORTE DE ESTABILIDAD Y FALLAS:*\n\n` +
      `✅ *ESTADO: 100% OPERATIVO Y SIN FALLAS RECIENTES*` +
      lastStatusNote + `\n` +
      `• Guion Académico + Feynman: Autorreparación multi-modelo activa.\n` +
      `• Render 3D WebGL Remotion + Audio -14 LUFS: Operativo.\n` +
      `• Bot WhatsApp AWS: Auto-recuperación de sesión y cola autónoma activas.`
    );
  } else {
    const recent = issues.slice(-5).map(i => `⚠️ \`${i.slice(0, 110)}\``).join('\n');
    return (
      `⚠️ *REGISTRO RECIENTE DE INCIDENCIAS:*\n` +
      lastStatusNote + `\n` +
      (recent || '⚠️ Ver detalle en estado reciente.') + `\n\n` +
      `_El motor cuenta con failover automático de modelos y candidatos._`
    );
  }
}

// -----------------------------------------------------------------------------
// Utilidad: Limpieza de locks huérfanos de Chrome
// -----------------------------------------------------------------------------
function cleanStaleChromeLocks(dir) {
  try {
    const lockFiles = ['SingletonLock', 'SingletonCookie', 'SingletonSocket'];
    function walk(d) {
      if (!fs.existsSync(d)) return;
      const files = fs.readdirSync(d);
      for (const f of files) {
        const full = path.join(d, f);
        try {
          const st = fs.lstatSync(full);
          if (st.isDirectory() && !st.isSymbolicLink()) {
            walk(full);
          } else if (lockFiles.includes(f) || st.isSymbolicLink()) {
            fs.unlinkSync(full);
            console.log(`[WA-BOT] 🧹 Eliminado lock residual de Chrome: ${full}`);
          }
        } catch (e) {}
      }
    }
    walk(dir);
  } catch (e) {}
}

cleanStaleChromeLocks(AUTH_DIR);

// Helper para envío seguro a prueba de marcos desprendidos y IDs @lid (registra IDs enviados)
async function safeReply(msg, text, targetChat) {
  try {
    const sent = await msg.reply(text);
    sentMessageIds.add(serializedMessageId(sent?.id));
    return sent;
  } catch (err1) {
    try {
      if (targetChat) {
        return await trackAndSend(targetChat, text);
      }
    } catch (err2) {
      console.error('[WA-BOT] ⚠️ Error en envío seguro:', err2.message);
    }
  }
}

// -----------------------------------------------------------------------------
// Cliente WhatsApp Web (Con Google Chrome/Chromium headless nativo)
// -----------------------------------------------------------------------------
const chromePath = resolveChromePath();

const client = new Client({
  authStrategy: new LocalAuth({
    dataPath: AUTH_DIR,
  }),
  puppeteer: {
    headless: true,
    executablePath: chromePath,
    args: [
      '--no-sandbox',
      '--disable-setuid-sandbox',
      '--disable-dev-shm-usage',
      '--disable-accelerated-2d-canvas',
      '--no-first-run',
      '--no-zygote',
      '--disable-gpu',
      '--js-flags="--max-old-space-size=1024"',
      '--renderer-process-limit=2',
      '--disable-extensions',
      '--disable-component-update',
      '--disable-default-apps',
      '--disk-cache-size=33554432',
    ],
  },
});

client.on('qr', (qr) => {
  currentQR = qr;
  isReady = false;
  console.log('\n======================================================================');
  console.log('📱 ESCANEA ESTE CÓDIGO QR EN TU WHATSAPP:');
  console.log('======================================================================\n');
  qrcode.generate(qr, { small: true });
  console.log('\n======================================================================\n');

  try {
    fs.writeFileSync(path.join(__dirname, 'qr_raw.txt'), qr);
    qrcode.generate(qr, { small: true }, (ascii) => {
      fs.writeFileSync(QR_FILE, ascii);
    });
  } catch (err) {}
});

client.on('authenticated', () => {
  console.log('[WA-BOT] ✅ Sesión autenticada correctamente.');
  currentQR = null;
});

client.on('message_ack', (message, ack) => {
  if (message.fromMe && message.type === 'document' && sentMessageIds.has(serializedMessageId(message.id))) {
    console.log(`[WA-BOT] ${new Date().toISOString()} Acuse MP4 id=${message.id.id} ack=${ack}`);
  }
});

client.on('auth_failure', (msg) => {
  console.error('[WA-BOT] ⚠️ Error en autenticación:', msg);
});

client.on('ready', async () => {
  isReady = true;
  currentQR = null;
  botWid = client.info.wid._serialized;
  botLid = (client.info && client.info.lid && client.info.lid._serialized) || null;
  const botNumber = client.info.wid.user;

  console.log(`[WA-BOT] 🚀 ¡AGENTE ANTIGRAVITY EN WHATSAPP CONECTADO Y ACTIVO!`);
  console.log(`[WA-BOT] Identidad del Bot: +${botNumber}`);
  if (ownerWid) {
    console.log(`[WA-BOT] Dueño registrado para alertas: ${ownerWid}`);
  } else {
    console.log(`[WA-BOT] Esperando primer mensaje autorizado para registrar dueño...`);
  }

  // Recuperar mensajes no leídos solo del dueño autorizado (sin loops)
  setTimeout(async () => {
    try {
      const chats = await client.getChats();
      for (const chat of chats) {
        if (chat.unreadCount > 0 && !chat.isGroup && chat.isUser) {
          const chatWid = chat.id._serialized;
          if (ownerWid && chatWid !== ownerWid) {
            continue;
          }
          console.log(`[WA-BOT] 📬 Recuperando ${chat.unreadCount} mensaje(s) pendiente(s) en ${chat.name || chat.id.user}...`);
          const unreadMsgs = await chat.fetchMessages({ limit: Math.min(5, chat.unreadCount) });
          for (const umsg of unreadMsgs) {
            const uid = serializedMessageId(umsg.id);
            const isVoice = Boolean(umsg.hasMedia && (umsg.type === 'ptt' || umsg.type === 'audio'));
            if (
              !umsg.fromMe &&
              (umsg.body || isVoice) &&
              !(umsg.body || '').startsWith('🤖') &&
              !processedMsgIds.has(uid) &&
              !sentMessageIds.has(uid)
            ) {
              console.log(`[WA-BOT] ⚡ Procesando mensaje recuperado post-reinicio: "${umsg.body || `[${umsg.type}]`}"`);
              client.emit('message_create', umsg);
            }
          }
          try {
            if (typeof chat.sendSeen === 'function') {
              await chat.sendSeen().catch(() => {});
            }
          } catch (seenErr) {}
        }
      }
    } catch (unreadErr) {
      const em = String((unreadErr && unreadErr.message) || '');
      if (em && em.length > 2) {
        console.warn('[WA-BOT] Aviso en lectura de pendientes:', em);
      }
    }
  }, 2500);
});

client.on('disconnected', (reason) => {
  console.warn(`[WA-BOT] ⚠️ Desconectado de WhatsApp (${reason}). Reconectando en 5s...`);
  isReady = false;
  cleanStaleChromeLocks(AUTH_DIR);
  setTimeout(() => {
    client.initialize().catch((err) => console.error('[WA-BOT] Error al reinicializar:', err));
  }, 5000);
});

// Watchdog proactivo de salud (revisión periódica cada 45s + auto-reparación inmediata ante detached frame)
let watchdogFailCount = 0;
setInterval(async () => {
  if (!isReady || activeRecoveryPromise) return;
  try {
    const statePromise = client.getState();
    const timeoutPromise = new Promise((_, rej) => setTimeout(() => rej(new Error('Timeout de estado')), 12000));
    const state = await Promise.race([statePromise, timeoutPromise]);
    if (state === 'CONNECTED') {
      watchdogFailCount = 0;
    } else {
      watchdogFailCount++;
      console.warn(`[WA-BOT WATCHDOG] Estado inusual: ${state} (${watchdogFailCount}/2)`);
    }
  } catch (e) {
    if (isDetachedFrameError(e)) {
      watchdogFailCount = 2;
    } else {
      watchdogFailCount++;
    }
    console.warn(`[WA-BOT WATCHDOG] Alerta de verificación (${e.message}). Intentos: ${watchdogFailCount}/2`);
  }

  if (watchdogFailCount >= 2) {
    watchdogFailCount = 0;
    await recoverWhatsAppClient('watchdog detectó frame desprendido o congelado');
  }
}, 45000);

function getChildEnv() {
  return {
    ...loadEnvVarsFromFiles(WORKSPACE_DIR),
    ...process.env,
  };
}

function launchProductionJob(job) {
  const { args, modeText, targetChat } = job;
  const logFd = fs.openSync(path.join(os.homedir(), 'produccion_radar.log'), 'a');
  let child;
  try {
    fs.writeSync(logFd, `\n[${new Date().toISOString()}] Producción autónoma WhatsApp: ${modeText} | args=${JSON.stringify(args)}\n`);
    child = spawn('python3', ['-u', ...args], {
      cwd: WORKSPACE_DIR,
      detached: true,
      env: getChildEnv(),
      stdio: ['ignore', logFd, logFd],
    });
  } finally {
    fs.closeSync(logFd);
  }

  activeProductionChild = child;
  child.on('exit', async (code) => {
    if (activeProductionChild === child) {
      activeProductionChild = null;
    }
    console.log(`[WA-BOT] Proceso de producción finalizó (code=${code}). Cola restante: ${productionQueue.length}`);
    if (productionQueue.length > 0) {
      const nextJob = productionQueue.shift();
      try {
        await trackAndSend(
          nextJob.targetChat,
          `🤖 🚀 *Iniciando siguiente pedido en cola...*\n🎯 *Objetivo:* ${nextJob.modeText}\n_Te enviaré la Portada 9:16 + MP4 nativo al terminar._`
        );
      } catch (e) {}
      launchProductionJob(nextJob);
    }
  });
  child.on('error', async (error) => {
    if (activeProductionChild === child) {
      activeProductionChild = null;
    }
    console.error('[WA-BOT] Error iniciando producción:', error.message);
    if (targetChat) {
      try {
        await trackAndSend(targetChat, `🤖 ⚠️ No pude iniciar el proceso de producción: ${error.message}`);
      } catch (e) {}
    }
  });
  child.unref();
}

async function enqueueOrStartProduction({ msg, targetChat, args, modeText }) {
  const alreadyRunning = await isProductionProcessRunning();
  if (alreadyRunning) {
    if (productionQueue.length >= 3) {
      await safeReply(
        msg,
        '🤖 ⏳ Ya hay una producción en marcha y 3 pedidos en cola. Espera a que avance o escribe *!parar* para limpiar.',
        targetChat
      );
      return;
    }
    productionQueue.push({ args, modeText, targetChat });
    const liveStatus = readProductionStatus();
    const currentPhase = liveStatus.phase ? `\n🔄 *En curso ahora:* ${liveStatus.phase}` : '';
    await safeReply(
      msg,
      `🤖 🗂️ *Pedido guardado en cola autónoma (#${productionQueue.length})*\n` +
      `🎯 *Siguiente vídeo:* ${modeText}` +
      currentPhase +
      `\n_Apenas termine el render actual, arrancaré este automáticamente y te lo enviaré por aquí._`,
      targetChat
    );
    return;
  }

  await safeReply(
    msg,
    `🤖 🚀 *Iniciando producción 100% autónoma en AWS...*\n🎯 *Objetivo:* ${modeText}.\n_El motor investigará fuentes, validará el guion, grabará voz Puck, renderizará en 3D y te enviará la Portada + Documento MP4 aquí._`,
    targetChat
  );
  launchProductionJob({ args, modeText, targetChat });
}

// Cola serializada para consultas abiertas a `agy`
function runNextAgyTask() {
  if (agyRunning || agyQueue.length === 0) return;
  const task = agyQueue.shift();
  agyRunning = true;

  const { msg, targetChat, cleanBody, historySnapshot } = task;
  const agyCmd = fs.existsSync(AGY_BIN) ? AGY_BIN : 'agy';
  const prompt = buildAgyWhatsAppPrompt(cleanBody, historySnapshot);

  const child = spawn(agyCmd, ['--dangerously-skip-permissions', '-p', prompt], {
    cwd: WORKSPACE_DIR,
    env: getChildEnv(),
    stdio: ['ignore', 'pipe', 'pipe']
  });
  activeAgyChild = child;

  let stdout = '';
  let stderr = '';
  let timedOut = false;
  child.stdout.on('data', (d) => { stdout += d.toString(); });
  child.stderr.on('data', (d) => { stderr += d.toString(); });

  const timeoutId = setTimeout(() => {
    timedOut = true;
    try { child.kill('SIGTERM'); } catch (e) {}
    setTimeout(() => {
      try { child.kill('SIGKILL'); } catch (e) {}
    }, 3000);
  }, 240000);

  child.on('error', async (spawnErr) => {
    clearTimeout(timeoutId);
    if (activeAgyChild === child) activeAgyChild = null;
    agyRunning = false;
    await safeReply(msg, `🤖 ⚠️ No se pudo iniciar asistente auxiliar en AWS: ${spawnErr.message}`, targetChat);
    runNextAgyTask();
  });

  child.on('close', async (code) => {
    clearTimeout(timeoutId);
    if (activeAgyChild === child) activeAgyChild = null;
    try {
      const strippedOut = stdout.replace(/\x1B\[[0-9;]*[A-Za-z]/g, '').trim();
      if (code !== 0 && !strippedOut) {
        const reason = timedOut
          ? 'La consulta superó el tiempo límite. Para producir vídeos pídeme directo "genera otro video" o usa *!generar*.'
          : (stderr || `Error código ${code}`).slice(-250);
        await safeReply(msg, `🤖 ⚠️ Aviso en consulta:\n${reason}`, targetChat);
      } else {
        const cleanOutput = strippedOut || 'Consulta completada.';
        recentChatBuffer.addTurn('assistant', cleanOutput);
        await safeReply(msg, `🤖 *Antigravity AWS:*\n\n${cleanOutput}`, targetChat);
      }
    } catch (sendErr) {
      console.error('[WA-BOT] Error enviando respuesta de agy por WhatsApp:', sendErr.message);
    } finally {
      agyRunning = false;
      runNextAgyTask();
    }
  });
}

// -----------------------------------------------------------------------------
// Interacción Bidireccional: Mensajes del Dueño hacia el Bot
// -----------------------------------------------------------------------------
client.on('message_create', async (msg) => {
  try {
    const msgId = serializedMessageId(msg.id);
    if (sentMessageIds.has(msgId) || processedMsgIds.has(msgId)) return;

    // Ignorar mensajes que el propio bot envía para evitar loops infinitos
    if (msg.body && msg.body.startsWith('🤖')) {
      processedMsgIds.add(msgId);
      return;
    }

    const senderWid = msg.from;
    const isAudioMsg = Boolean(msg.hasMedia && (msg.type === 'ptt' || msg.type === 'audio'));
    let body = (msg.body || '').trim();
    if (!body && !isAudioMsg) return;

    const auth = authorizeMessage({ msg, senderWid, ownerWid, botWid, botLid, body });
    if (!auth.allowed) {
      if (auth.reason !== 'outbound_to_other' && auth.reason !== 'non_direct_chat') {
        console.warn(`[WA-BOT SECURITY] 🚫 Mensaje ignorado de ${senderWid} (${auth.reason})`);
      }
      return;
    }

    processedMsgIds.add(msgId);

    const targetChat = auth.isSelfChat ? msg.to : senderWid;
    const senderNumber = (targetChat || '').replace(/@.*$/, '');

    if (isAudioMsg && !body) {
      console.log(`[WA-BOT] 🎙️ Nota de voz recibida de +${senderNumber} (${msg.type}). Transcribiendo...`);
      await safeReply(msg, '🤖 🎙️ *Escuchando tu audio...*', targetChat);
      try {
        const media = await msg.downloadMedia();
        if (!media || !media.data) {
          await safeReply(msg, '🤖 ⚠️ No pude descargar el audio. Intenta enviarlo de nuevo.', targetChat);
          return;
        }
        body = await transcribeAudioBase64(media.data, media.mimetype, WORKSPACE_DIR);
        console.log(`[WA-BOT] 🎙️ Audio transcrito de +${senderNumber}: "${body}"`);
        await safeReply(msg, `🤖 🎙️ _Entendí:_ "${body}"`, targetChat);
      } catch (audioErr) {
        console.error('[WA-BOT] ⚠️ Error transcribiendo audio:', audioErr.message);
        await safeReply(msg, `🤖 ⚠️ No pude transcribir el audio: ${audioErr.message}`, targetChat);
        return;
      }
    } else {
      console.log(`[WA-BOT] 💬 Mensaje autorizado de +${senderNumber}: "${body}"`);
    }

    if (auth.bindOwner) {
      ownerWid = senderWid;
      try {
        fs.writeFileSync(OWNER_FILE, JSON.stringify({
          ownerWid: senderWid,
          phone: senderNumber,
          botNumber: client.info?.wid?.user || '',
          registeredAt: new Date().toISOString()
        }, null, 2));
        console.log(`[WA-BOT] 👑 ¡Registrado +${senderNumber} como Dueño/Administrador de AWS!`);
      } catch (e) {}

      if (auth.reason === 'pin_bind' || auth.reason === 'initial_bind') {
        await safeReply(msg, `🤖 ✅ Vinculación confirmada. Dispositivo autorizado: +${senderNumber}`, targetChat);
        return;
      }
    }

    const historySnapshot = recentChatBuffer.formatContext();
    let classified = classifyWhatsAppIntent(body);

    // Si es un mensaje natural o con errores de tipeo que apunta a producción/consulta,
    // resolver primero con Gemini NLU directo (~0.8s, 100% autónomo sin depender de `agy`).
    if (classified.intent === 'nlu_candidate' || classified.intent === 'chat_or_nlu') {
      const runningNow = await isProductionProcessRunning();
      const liveSummary = buildLiveStatusSummary(runningNow, readProductionStatus());
      const nlu = await resolveNaturalIntentWithGemini(body, historySnapshot, WORKSPACE_DIR, {
        liveStatusSummary: liveSummary,
      });
      if (nlu) {
        console.log(`[WA-BOT NLU] Intención resuelta (${nlu.model}): ${nlu.intent}${nlu.topic ? ` | topic="${nlu.topic}"` : ''}${nlu.count > 1 ? ` | count=${nlu.count}` : ''}`);
        if (nlu.intent === 'generate_auto') {
          classified = { intent: 'generate', command: parseGenerateCommand(body) };
        } else if (nlu.intent === 'generate_topic' && nlu.topic) {
          classified = {
            intent: 'generate',
            command: parseGenerateCommand('', {
              topic: nlu.topic,
              editorialNotes: nlu.editorialNotes,
              pillar: nlu.pillar,
            }),
          };
        } else if (nlu.intent === 'send_video') {
          classified = { intent: 'send_video', count: nlu.count || 1 };
        } else if (['project_condition', 'failure_report', 'server_status', 'stop'].includes(nlu.intent)) {
          classified = { intent: nlu.intent };
        } else if (nlu.intent === 'chat' && nlu.directReply) {
          recentChatBuffer.addTurn('user', body);
          recentChatBuffer.addTurn('assistant', nlu.directReply);
          await safeReply(msg, `🤖 ${nlu.directReply}`, targetChat);
          return;
        }
      }
    }

    recentChatBuffer.addTurn('user', body);

    // ACCIÓN 1: ENVIAR 1 O VARIOS VÍDEOS APROBADOS (!video / mandame los 2 ultimos videos)
    if (classified.intent === 'send_video') {
      const reqCount = Math.min(5, Math.max(1, Number(classified.count) || 1));
      const vids = findLatestVideos(reqCount);
      if (vids.length === 0) {
        await safeReply(msg, '🤖 Aún no hay vídeos aprobados en `entregas/`. Escribe *!generar* o pídeme un tema para producir uno.', targetChat);
        return;
      }
      // Enviar en orden cronológico cuando pide varios (del anterior al más reciente)
      const orderedVids = vids.length > 1 ? [...vids].reverse() : vids;
      if (orderedVids.length > 1) {
        await safeReply(
          msg,
          `🤖 📤 *Enviando los ${orderedVids.length} últimos paquetes aprobados* (Portada 9:16 + Documento MP4 sin compresión + Hashtags)...`,
          targetChat
        );
      }
      for (let i = 0; i < orderedVids.length; i++) {
        const vid = orderedVids[i];
        const deliveryDir = path.dirname(vid.path);
        const sizeMb = (vid.size / (1024 * 1024)).toFixed(1);
        const prefix = orderedVids.length > 1 ? `(${i + 1}/${orderedVids.length}) ` : '';
        await safeReply(
          msg,
          `🤖 📤 *${prefix}Preparando paquete TikTok (\`${path.basename(deliveryDir)}\`):* Portada 9:16 + Documento MP4 (${sizeMb} MB) + Hashtags...`,
          targetChat
        );
        try {
          await sendDeliveryPackage(targetChat, deliveryDir);
        } catch (e) {
          console.error('[WA-BOT] Error enviando paquete:', e.message);
          await safeReply(msg, `🤖 ⚠️ Error enviando \`${path.basename(deliveryDir)}\`: ${e.message}`, targetChat);
        }
      }
      return;
    }

    // ACCIÓN 2: CONDICIÓN Y PROGRESO EN VIVO (!condicion / cuanto falta / como va)
    if (classified.intent === 'project_condition') {
      const report = await getProjectCondition();
      await safeReply(msg, report, targetChat);
      return;
    }

    // ACCIÓN 3: REPORTE DE FALLAS (!fallas / !errores)
    if (classified.intent === 'failure_report') {
      const failureReport = getFailureReport();
      await safeReply(msg, failureReport, targetChat);
      return;
    }

    // ACCIÓN 4: ESTADO DEL SERVIDOR AWS (!estado / servidor)
    if (classified.intent === 'server_status') {
      exec('uptime && free -h && df -h /', async (err, stdout) => {
        const text = stdout || 'No se pudo obtener información del sistema.';
        await safeReply(msg, `🤖 *ESTADO DEL SERVIDOR AWS:*\n\`\`\`\n${text}\n\`\`\``, targetChat);
      });
      return;
    }

    // ACCIÓN 5: PRODUCCIÓN AUTÓNOMA / COLA INTELIGENTE (!generar o lenguaje natural)
    if (classified.intent === 'generate' && classified.command) {
      const { args, modeText } = classified.command;
      await enqueueOrStartProduction({ msg, targetChat, args, modeText });
      return;
    }

    // ACCIÓN 6: DETENER PRODUCCIÓN Y VACIAR COLA (!parar / cancela lo que estés haciendo)
    if (classified.intent === 'stop') {
      const clearedQueue = productionQueue.length;
      productionQueue.length = 0;
      agyQueue.length = 0;
      if (activeAgyChild) {
        try { activeAgyChild.kill('SIGTERM'); } catch (e) {}
        activeAgyChild = null;
      }
      if (activeProductionChild) {
        try {
          process.kill(-activeProductionChild.pid, 'SIGTERM');
        } catch (e) {
          try { activeProductionChild.kill('SIGTERM'); } catch (e2) {}
        }
        activeProductionChild = null;
      }
      exec('pkill -f "ejecutar_todo\\.py|pipeline_autonomo\\.py|flow_generator\\.py|ensamblador_final\\.py|render_batch\\.mjs" || true', async () => {
        const extra = clearedQueue > 0 ? ` Se vaciaron ${clearedQueue} pedido(s) en cola.` : '';
        await safeReply(msg, `🤖 🛑 Se detuvo cualquier producción o tarea en curso.${extra}`, targetChat);
      });
      return;
    }

    // ACCIÓN 7: AYUDA / MENÚ
    if (classified.intent === 'help') {
      const helpText =
        `🤖 *MOTOR AUTÓNOMO TIKTOK RADAR 3D (AWS):*\n\n` +
        `• *Lenguaje natural*: _"anda generando otro"_, _"haz un video sobre por qué brilla un reactor nuclear"_, _"haz una versión de Pompeya explicando dónde queda"_.\n` +
        `• *!generar* (*e1..e4*, *slot 1*, *todos*): Arranca o encola producción en AWS.\n` +
        `• *!condicion* o _"cuánto falta"_: Fase exacta en vivo, tema activo y cola.\n` +
        `• *!video*: Reenvía el último máster MP4 aprobado como documento sin compresión.\n` +
        `• *!fallas*: Estado de salud e incidencias recientes.\n` +
        `• *!estado*: CPU, RAM y disco en AWS.\n` +
        `• *!parar* o _"cancela"_: Detiene el render activo y limpia la cola.`;
      await safeReply(msg, helpText, targetChat);
      return;
    }

    // CONSULTAS TÉCNICAS PROFUNDAS DEL SERVIDOR -> Respaldo opcional en `agy`
    if (agyQueue.length >= 3) {
      await safeReply(msg, '🤖 ⏳ Cola de consultas llena (máx. 3). Espera unos segundos.', targetChat);
      return;
    }
    await safeReply(msg, '🤖 *Revisando en el servidor AWS...* ⏳', targetChat);
    agyQueue.push({ msg, targetChat, cleanBody: body, historySnapshot });
    runNextAgyTask();
  } catch (globalErr) {
    console.error('[WA-BOT CRITICAL HANDLER ERROR]:', globalErr);
    try {
      const fallbackTarget = (!msg.fromMe ? msg.from : msg.to) || ownerWid;
      if (fallbackTarget) {
        await trackAndSend(fallbackTarget, `🤖 ⚠️ Hubo una incidencia interna al procesar el mensaje: ${globalErr.message}`);
      }
    } catch (e) {}
  }
});

// -----------------------------------------------------------------------------
// API Local Express (para que Python envíe alertas y vídeos por HTTP a localhost:5050)
// -----------------------------------------------------------------------------
const app = express();
app.use(express.json({ limit: '100mb' }));

app.get('/status', (req, res) => {
  res.json({
    ready: isReady,
    owner: ownerWid,
    bot: botWid,
    hasQR: !!currentQR,
  });
});

app.post('/send', async (req, res) => {
  if (!isReady) {
    return res.status(503).json({ error: 'WhatsApp bot aún no está listo o autenticado.' });
  }

  loadOwner();
  const { message, mediaPath, phone, caption, asDocument } = req.body || {};
  const cleanedPhone = phone ? String(phone).replace(/[^\d]/g, '') : '';
  const targetWid = cleanedPhone ? `${cleanedPhone}@c.us` : ownerWid;

  if (!targetWid) {
    return res.status(400).json({ error: 'No se especificó número y no hay dueño registrado.' });
  }

  try {
    if (mediaPath) {
      if (!fs.existsSync(mediaPath)) return res.status(400).json({ error: 'El adjunto solicitado no existe.' });
      const name = path.basename(mediaPath);
      let media;
      if (['PORTADA_TIKTOK_916.jpg', 'NOTICIERO_FINAL_62S.mp4'].includes(name)) {
        const approved = readApprovedDelivery(path.dirname(mediaPath));
        if (!approved) return res.status(400).json({error:'El MP4 o la portada carecen de revisión válida.'});
        const isCover = name === 'PORTADA_TIKTOK_916.jpg';
        const bytes = isCover ? approved.cover : approved.master;
        media = new MessageMedia(isCover ? 'image/jpeg' : 'video/mp4', bytes.toString('base64'), name);
      } else {
        media = MessageMedia.fromFilePath(mediaPath);
      }
      const cap = caption || message || '';
      const isVideoFile = /\.(mp4|mov|mkv|webm)$/i.test(mediaPath);
      const sendAsDoc = typeof asDocument === 'boolean' ? asDocument : isVideoFile;
      await trackAndSend(targetWid, media, { caption: cap, sendMediaAsDocument: sendAsDoc });
      console.log(`[WA-BOT] 📤 Archivo multimedia enviado (doc=${sendAsDoc}) a ${targetWid}: ${mediaPath}`);
    } else if (message) {
      await trackAndSend(targetWid, message);
      console.log(`[WA-BOT] 📤 Mensaje de texto enviado a ${targetWid}`);
    } else {
      return res.status(400).json({ error: 'Debes proporcionar message o mediaPath.' });
    }

    return res.json({ success: true, target: targetWid });
  } catch (err) {
    console.error('[WA-BOT] Error al enviar mensaje:', err);
    return res.status(500).json({ error: err.message });
  }
});

app.post('/send-delivery', async (req, res) => {
  if (!isReady) {
    return res.status(503).json({ error: 'WhatsApp bot aún no está listo o autenticado.' });
  }

  loadOwner();
  const { deliveryDir, phone } = req.body || {};
  const cleanedPhone = phone ? String(phone).replace(/[^\d]/g, '') : '';
  const targetWid = cleanedPhone ? `${cleanedPhone}@c.us` : ownerWid;

  if (!targetWid) {
    return res.status(400).json({ error: 'No se especificó número y no hay dueño registrado.' });
  }

  try {
    const dir = deliveryDir || (findLatestVideo() ? path.dirname(findLatestVideo().path) : null);
    if (!dir || !fs.existsSync(dir)) {
      return res.status(404).json({ error: 'Carpeta de entrega no encontrada.' });
    }
    const receipt = await sendDeliveryPackage(targetWid, dir, true);
    return res.json({ success: true, target: targetWid, deliveryDir: dir, ...receipt });
  } catch (err) {
    console.error('[WA-BOT] Error en /send-delivery:', err);
    return res.status(500).json({ error: err.message });
  }
});

// -----------------------------------------------------------------------------
// Arranque del sistema
// -----------------------------------------------------------------------------
process.on('uncaughtException', (err) => {
  console.error('[WA-BOT FATAL]', err);
});
process.on('unhandledRejection', (err) => {
  console.error('[WA-BOT REJECTION]', err);
});

const gracefulShutdown = async (signal) => {
  console.log(`[WA-BOT] 🛑 Recibida señal ${signal}. Cerrando cliente WhatsApp y Chromium limpiamente...`);
  try {
    if (client) await client.destroy();
  } catch (e) {}
  process.exit(0);
};
process.on('SIGTERM', () => gracefulShutdown('SIGTERM'));
process.on('SIGINT', () => gracefulShutdown('SIGINT'));

app.listen(PORT, '127.0.0.1', () => {
  console.log(`[WA-BOT] 🌐 Servidor HTTP API escuchando internamente en http://127.0.0.1:${PORT}`);
  console.log('[WA-BOT] ⏳ Inicializando cliente WhatsApp Web...');
  client.initialize().catch((err) => {
    console.error('[WA-BOT] Error al inicializar cliente:', err);
  });
});
