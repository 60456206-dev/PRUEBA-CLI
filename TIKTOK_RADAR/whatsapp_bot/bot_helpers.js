const fs = require('fs');
const { createHash, randomUUID } = require('node:crypto');
const path = require('path');
const os = require('os');
const { loadGeminiApiKey } = require('./audio_transcriber');

function deliveryReference(masterHash, coverHash) {
  return 'Ref. Radar ' + createHash('sha256').update(masterHash + '/' + coverHash).digest('hex');
}

function hasDeliveryReference(message, reference) {
  return /^Ref\. Radar [0-9a-f]{64}$/.test(reference || '') &&
    String(message.body || message.rawData?.caption || '').split(/\r?\n/).includes(reference);
}

function findSentDocument(messages, fileHash, since = 0, reference = '', savedKey = '') {
  return (messages || []).find(message => {
    if (!message?.fromMe || message.type !== 'document' ||
        !confirmsMessage(message.id?.id, message.ack) || !(message.timestamp >= since)) return false;
    const hash = message.rawData?.filehash;
    if (hash) return hash === fileHash;
    return (Boolean(savedKey) && serializedMessageId(message.id) === savedKey) ||
      hasDeliveryReference(message, reference);
  });
}

function findSentCover(messages, coverFileHash, since = 0, reference = '') {
  return (messages || []).find(message => {
    if (!message?.fromMe || message.type !== 'image' || !message.id?.id ||
        !Number.isInteger(message.ack) || message.ack < 0 || !(message.timestamp >= since)) return false;
    // WhatsApp puede recomprimir el JPEG. La referencia vincula ambos archivos al mensaje.
    return (Boolean(coverFileHash) && message.rawData?.filehash === coverFileHash) ||
      hasDeliveryReference(message, reference);
  });
}

function serializedMessageId(id) {
  if (typeof id?._serialized === 'string' && id._serialized) return id._serialized;
  const remote = typeof id?.remote === 'string' ? id.remote : id?.remote?._serialized;
  if (typeof remote !== 'string' || !remote || typeof id.fromMe !== 'boolean' ||
      typeof id.id !== 'string' || !id.id) return null;
  const key = [id.fromMe, remote, id.id];
  if (id.participant != null) {
    const participant = typeof id.participant === 'string' ? id.participant : id.participant._serialized;
    if (typeof participant !== 'string' || !participant) return null;
    key.push(participant);
  }
  return key.join('_');
}

function childReviewApproved(check, rows) {
  const checks = ['lenguaje_sencillo', 'objeto_reconocible', 'pista_continua', 'resultado_visible', 'causa_clara'];
  const evidence = ['plano_pista', 'plano_resultado', 'pista_observada', 'resultado_observado', 'relato_infantil'];
  if (!check || !checks.every(key => check[key] === true) ||
      !evidence.every(key => typeof check[key] === 'string' && check[key].trim()) ||
      !Array.isArray(check.ajustes) || check.ajustes.length) return false;
  const before = rows.findIndex(row => row.id === check.plano_pista);
  return before >= 0 && before < rows.findIndex(row => row.id === check.plano_resultado);
}

function seriesReviewApproved(meta, review, deliveryDir) {
  if (meta.setting && review.escenario_reconocible !== true) return false;
  if (meta.serie && meta.presenter === 'Karlo') {
    if (!meta.setting?.trim() || !review.firma_editorial || review.apertura_con_accion !== true ||
        !Array.isArray(meta.shots) || !meta.shots.length || meta.shots.length !== meta.beats?.length) return false;
    if (!meta.shots.every((shot, i) => shot.id === meta.beats[i].shot_id && shot.location?.trim() &&
        (shot.reactionAt == null || review.planos?.[i]?.reaccion_posterior === true))) return false;
  }
  if (meta.serie && review.firma_editorial) {
    const local = JSON.parse(fs.readFileSync(path.join(deliveryDir, 'REVISION_LOCAL.json'), 'utf8'));
    if (local.estado !== 'conservar' || local.sha256_master !== review.sha256_master) return false;
  }
  if (!Array.isArray(review.planos)) return false;
  if ('revision_infantil' in meta && typeof meta.revision_infantil !== 'boolean') return false;
  if (meta.revision_infantil && (!meta.serie || meta.presenter !== 'Karlo')) return false;
  if ((meta.revision_infantil || 'comprension_infantil' in review) &&
      !childReviewApproved(review.comprension_infantil, review.planos)) return false;
  const experiment = 'discovery' in meta || meta.beats?.some(beat => 'discovery_stage' in beat);
  if (experiment && (!meta.serie || meta.presenter !== 'Karlo' || !meta.discovery ||
      !meta.beats.every((beat, i) => Object.hasOwn(meta.discovery, beat.discovery_stage) &&
        meta.shots[i].experiment?.stage === beat.discovery_stage) ||
      !review.planos.every(row => row.demostracion_clara === true &&
        typeof row.evidencia_observada === 'string' && row.evidencia_observada.trim()))) return false;
  const requiresLocation = meta.revision_lugar_por_plano === true ||
    review.planos.some(row => 'lugar_visible' in row || 'detalle_lugar' in row);
  if (requiresLocation && !review.planos.every(row => row.lugar_visible === true &&
      typeof row.detalle_lugar === 'string' && row.detalle_lugar.trim())) return false;
  return review.recomendacion === 'conservar' && review.portada_legible === true &&
    (!('apertura_con_accion' in review) || review.apertura_con_accion === true) &&
    (!('escenario_reconocible' in review) || review.escenario_reconocible === true) &&
    Array.isArray(review.repeticiones) && review.repeticiones.length === 0 &&
    Array.isArray(meta.beats) && meta.beats.length > 0 &&
    review.planos.length === meta.beats.length &&
    review.planos.every((row, index) => row.visible === true && row.id === meta.beats[index].shot_id &&
      (!('demostracion_clara' in row) || row.demostracion_clara === true) &&
      (!('reaccion_posterior' in row) || row.reaccion_posterior === true));
}

function shortfilmReviewApproved(meta, qc, report) {
  return qc.voice_present === false &&
    qc.subtitles_burned === false &&
    qc.continuous_music === true &&
    report.modalidad === 'cortometraje_musical' &&
    report.recomendacion === 'conservar' &&
    report.portada_legible === true &&
    report.escenario_reconocible === true &&
    report.voz_ausente === true &&
    Array.isArray(report.repeticiones) && report.repeticiones.length === 0 &&
    Array.isArray(meta.beats) && meta.beats.length > 0 &&
    Array.isArray(report.planos) && report.planos.length === meta.beats.length &&
    report.planos.every((row, i) => row.visible === true && row.id === meta.beats[i].shot_id &&
      row.lugar_visible === true && typeof row.detalle_lugar === 'string' && row.detalle_lugar.trim());
}

function readApprovedDelivery(deliveryDir) {
  try {
    const qc = JSON.parse(fs.readFileSync(path.join(deliveryDir, 'QC_AUDIT_REPORT.json'), 'utf8'));
    if (!['PASS', 'WARN'].includes(qc.verdict) || qc.errors?.length || qc.critical_failures > 0) return null;
    const metadata = path.join(deliveryDir, 'metadata.json');
    const meta = fs.existsSync(metadata) ? JSON.parse(fs.readFileSync(metadata, 'utf8')) : {};
    const visualPath = path.join(deliveryDir, 'REVISION_VISUAL.json');
    const report = JSON.parse(fs.readFileSync(visualPath, 'utf8'));
    const isShortfilm = meta.project === 'CORTOMETRAJE_CINEMATICO';
    if (isShortfilm) {
      if (!shortfilmReviewApproved(meta, qc, report)) return null;
    } else {
      if (!meta.serie && (report.modalidad !== 'noticia' || !report.firma_editorial)) return null;
      if (meta.serie && (report.modalidad ?? 'serie') !== 'serie') return null;
      const timeline = (!meta.serie && meta.beat_timeline) || meta.beats;
      if (!seriesReviewApproved({...meta, beats: timeline}, report, deliveryDir)) return null;
    }
    // Conservar los mismos bytes hasta el envío, aunque otro proceso sustituya el archivo.
    const cover = fs.readFileSync(path.join(deliveryDir, 'PORTADA_TIKTOK_916.jpg'));
    const coverHash = createHash('sha256').update(cover).digest('hex');
    if (!cover.length || coverHash !== report.sha256_portada) return null;
    const masterFilename = isShortfilm ? 'CORTOMETRAJE_FINAL.mp4' : 'NOTICIERO_FINAL_62S.mp4';
    const master = fs.readFileSync(path.join(deliveryDir, masterFilename));
    const masterHash = createHash('sha256').update(master).digest('hex');
    if (!master.length || masterHash !== report.sha256_master) return null;
    if ((qc.sha256_master ?? qc.visual_originality?.sha256) !== masterHash ||
        (qc.sha256_portada != null && qc.sha256_portada !== coverHash)) return null;
    return {meta, qc, master, cover, masterHash, coverHash, masterFilename};
  } catch {
    return null;
  }
}

function hasApprovedVisualReview(deliveryDir) {
  return Boolean(readApprovedDelivery(deliveryDir));
}

function readReceipt(filename) {
  try {
    return JSON.parse(fs.readFileSync(filename, 'utf8'));
  } catch {
    return null;
  }
}

function confirmsMessage(id, ack) {
  return typeof id === 'string' && Boolean(id.trim()) && Number.isInteger(ack) && ack >= 1;
}

function writePrivateFile(filename, content) {
  const tmp = filename + '.' + randomUUID() + '.tmp';
  try {
    fs.writeFileSync(tmp, content, {flag:'wx', mode:0o600});
    fs.renameSync(tmp, filename);
  } finally {
    fs.rmSync(tmp, {force:true});
  }
}

function writeReceipt(filename, record) {
  writePrivateFile(filename, JSON.stringify(record) + '\n');
}

function watchPairing(client, {directory, renderQR, offline, reconnect, timers = globalThis}) {
  const file = path.join(directory, 'qr_ascii.txt');
  let retry, hasQR = false;
  function reset() {
    timers.clearTimeout(retry);
    retry = undefined;
    hasQR = false;
    fs.rmSync(file, {force:true});
  }
  reset();
  fs.rmSync(path.join(directory, 'qr_raw.txt'), {force:true});
  client.on('qr', code => {
    reset();
    offline();
    writePrivateFile(file, renderQR(code));
    hasQR = true;
  });
  client.on('authenticated', reset);
  client.on('ready', reset);
  client.on('auth_failure', () => { reset(); offline(); });
  client.on('disconnected', reason => {
    reset();
    offline();
    // Tras LOGOUT, whatsapp-web.js vuelve a inyectar la página y pide otro QR.
    // Solo recuperar el navegador si no llega ningún evento de vinculación.
    retry = timers.setTimeout(() => reconnect(reason), reason === 'LOGOUT' ? 45000 : 5000);
  });
  return {hasQR: () => hasQR, reset};
}

async function deliverReviewedCover({deliveryDir, targetWid, masterHash, coverHash, reuseSent, sendCover, lookup, recentCover}) {
  const filename = path.join(deliveryDir, 'WHATSAPP_PORTADA_RECIBO.json');
  const recipientHash = createHash('sha256').update(targetWid).digest('hex');
  const record = {sha256_master:masterHash, sha256_portada:coverHash, destinatario_sha256:recipientHash};
  function persist() {
    if (reuseSent) writeReceipt(filename, record);
  }
  let message;
  const saved = reuseSent && readReceipt(filename);
  if (saved?.sha256_master === masterHash && saved.sha256_portada === coverHash &&
      saved.destinatario_sha256 === recipientHash) {
    if (confirmsMessage(saved.portada_messageId, saved.portada_ack)) return saved;
    if (saved.portada_id_serializado && saved.portada_ack !== -1) {
      Object.assign(record, saved);
      try {
        message = await lookup(record.portada_id_serializado);
      } catch (err) {
        if (typeof recentCover !== 'function') throw err;
      }
      if (!message && typeof recentCover === 'function') {
        message = await recentCover(0);
      }
    }
  }
  if (!record.portada_id_serializado || message?.ack === -1) {
    const since = Math.floor(Date.now() / 1000) - 2;
    message = reuseSent && typeof recentCover === 'function' ? await recentCover(0) : null;
    if (!serializedMessageId(message?.id)) message = await sendCover();
    if ((!message?.fromMe || message.type !== 'image' || !message.id?.id || !serializedMessageId(message?.id)) &&
        typeof recentCover === 'function') {
      for (const delay of [0, 800, 2000, 4000]) {
        if (delay) await new Promise(resolve => setTimeout(resolve, delay));
        const recovered = await recentCover(since);
        if (recovered && serializedMessageId(recovered.id)) {
          message = recovered;
          break;
        }
      }
    }
    const key = serializedMessageId(message?.id);
    if (!message?.fromMe || message.type !== 'image' || !message.id?.id || !key) {
      throw new Error('WhatsApp no devolvió el identificador de la portada enviada.');
    }
    record.portada_messageId = message.id.id;
    record.portada_id_serializado = key;
    record.portada_ack = message.ack ?? 0;
    persist();
  }
  function isConfirmed() {
    return message?.fromMe && message.type === 'image' && message.id?.id === record.portada_messageId &&
      confirmsMessage(message.id.id, message.ack);
  }
  for (const delay of [0, 1000, 2500, 5000]) {
    if (isConfirmed()) break;
    if (delay) await new Promise(resolve => setTimeout(resolve, delay));
    let refreshed = null;
    try {
      refreshed = await lookup(record.portada_id_serializado);
    } catch (err) {
      if (typeof recentCover !== 'function') throw err;
    }
    if ((!refreshed || !confirmsMessage(refreshed.id?.id, refreshed.ack)) && typeof recentCover === 'function') {
      const fromChat = await recentCover(0);
      if (fromChat && (!record.portada_messageId || fromChat.id?.id === record.portada_messageId)) {
        refreshed = fromChat;
      }
    }
    if (refreshed) message = refreshed;
  }
  if (!isConfirmed()) throw new Error('WhatsApp aún no confirma la portada enviada.');
  if (record.portada_ack !== message.ack) {
    record.portada_ack = message.ack;
    persist();
  }
  return record;
}

/**
 * Conjunto acotado FIFO para evitar fugas de memoria al deduplicar IDs de mensajes.
 */
class BoundedIdSet {
  constructor(maxSize = 500) {
    this.maxSize = maxSize;
    this._set = new Set();
  }

  add(id) {
    if (!id) return;
    if (this._set.has(id)) {
      this._set.delete(id);
    }
    this._set.add(id);
    while (this._set.size > this.maxSize) {
      const oldest = this._set.values().next().value;
      this._set.delete(oldest);
    }
  }

  has(id) {
    return Boolean(id && this._set.has(id));
  }

  get size() {
    return this._set.size;
  }
}

/**
 * Resuelve la raíz del proyecto TIKTOK_RADAR (soporta ejecución en repo o ~/TIKTOK-NEWS).
 */
function resolveWorkspaceDir(botDir, env = process.env, homeDir = os.homedir(), existsSync = fs.existsSync) {
  if (env.TIKTOK_WORKSPACE_DIR && existsSync(env.TIKTOK_WORKSPACE_DIR)) {
    return env.TIKTOK_WORKSPACE_DIR;
  }

  const parentDir = path.resolve(botDir, '..');
  if (existsSync(path.join(parentDir, 'tools', 'ejecutar_todo.py'))) {
    return parentDir;
  }

  const awsDefault = path.join(homeDir, 'TIKTOK-NEWS');
  if (existsSync(path.join(awsDefault, 'tools', 'ejecutar_todo.py')) || existsSync(awsDefault)) {
    return awsDefault;
  }

  return parentDir;
}

/**
 * Detecta el ejecutable de Chrome/Chromium disponible en Linux.
 */
function resolveChromePath(env = process.env, existsSync = fs.existsSync) {
  const candidates = [
    env.CHROME_BIN,
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    '/snap/bin/chromium',
  ].filter(Boolean);

  for (const candidate of candidates) {
    if (existsSync(candidate)) {
      return candidate;
    }
  }
  return undefined;
}

function normalizePhone(widOrPhone) {
  if (!widOrPhone) return '';
  const local = String(widOrPhone).split('@')[0];
  return local.replace(/[^\d]/g, '');
}

function isDirectUserChat(wid) {
  if (!wid || typeof wid !== 'string') return false;
  if (
    wid === 'status@broadcast' ||
    wid.endsWith('@g.us') ||
    wid.endsWith('@broadcast') ||
    wid.endsWith('@newsletter')
  ) {
    return false;
  }
  return wid.endsWith('@c.us') || wid.endsWith('@lid');
}

function isSelfChatMessage(msg, botWid, botLid = null) {
  if (!msg || !msg.fromMe || !botWid || !msg.to) return false;
  return (
    msg.to === botWid ||
    msg.to === msg.from ||
    (Boolean(botLid) && msg.to === botLid)
  );
}

/**
 * Evalúa autorización estricta de mensajes entrantes y self-chat.
 */
function authorizeMessage({ msg, senderWid, ownerWid, botWid, botLid = null, body = '', env = process.env }) {
  if (!msg || msg.isStatus || !isDirectUserChat(senderWid)) {
    return { allowed: false, isSelfChat: false, bindOwner: false, reason: 'non_direct_chat' };
  }

  const isIncoming = !msg.fromMe;
  const isSelfChat = isSelfChatMessage(msg, botWid, botLid);

  if (!isIncoming && !isSelfChat) {
    return { allowed: false, isSelfChat: false, bindOwner: false, reason: 'outbound_to_other' };
  }

  if (isSelfChat) {
    return { allowed: true, isSelfChat: true, bindOwner: false, reason: 'self_chat' };
  }

  const bindCommand = /^!(?:vincular|admin)(?:\s+(\S+))?$/i.exec(String(body).trim());
  const configuredPin = (env.WA_ADMIN_PIN || '').trim();
  const configuredPhone = normalizePhone(env.WHATSAPP_OWNER_PHONE);
  const decision = (allowed, bindOwner, reason) => ({allowed, isSelfChat: false, bindOwner, reason});
  if (senderWid === ownerWid) return decision(true, false, 'owner_match');

  // Un LID identifica una cuenta y no acredita un número de teléfono.
  if (configuredPhone && (!senderWid.endsWith('@c.us') || normalizePhone(senderWid) !== configuredPhone)) {
    return decision(false, false, 'owner_phone_mismatch');
  }
  if (configuredPin) {
    if (!bindCommand || bindCommand[1] !== configuredPin) return decision(false, false, 'invalid_pin');
    return decision(true, true, 'pin_bind');
  }
  if (configuredPhone) return decision(true, true, 'configured_owner_bind');
  return decision(false, false, 'unauthorized_sender');
}

/**
 * Parsea !generar y frases equivalentes a argumentos seguros para tools/ejecutar_todo.py.
 */
function parseGenerateCommand(rawText, options = {}) {
  const raw = String(rawText || '').trim();
  const lower = raw.toLowerCase();
  const args = ['tools/ejecutar_todo.py'];
  let modeText = '1 vídeo autónomo Edutainment 3D (tema fresco sin repetir)';

  const explicitTopic = options.topic ? String(options.topic).trim() : '';
  const explicitNotes = options.editorialNotes ? String(options.editorialNotes).trim() : '';

  const topicMatch =
    raw.match(/^(?:!generar\s+)?(?:tema|pregunta|curiosidad)\s*[:=-]\s*(.+)$/i) ||
    raw.match(/^(?:!generar|genera(?:r|me)?|haz(?:me)?|produce|crea)\s+(?:un\s+)?(?:nuevo\s+)?(?:video|vídeo|corto|episodio)\s+(?:sobre|de|acerca\s+de|explicando)\s+(.+)$/i);

  const countMatch = lower.match(/(?:!generar\s+|\b)(\d+)\s*(?:v[ií]deos?|noticias?|temas?)\b/) ||
    lower.match(/^!generar\s+(\d+)\b/);
  const requested = Number(countMatch?.[1] ?? options.count ?? 1);
  const count = Number.isInteger(requested) && requested >= 1 && requested <= 10 ? requested : 1;
  const batchTopic = raw.match(/^(?:!generar|genera|haz|produce|crea)\s+\d+\s+v[ií]deos?\s+(?:sobre|acerca de|de)\s+(.+)$/i);
  const chosenTopic = explicitTopic || topicMatch?.[1]?.trim() || batchTopic?.[1]?.trim() || '';
  if (chosenTopic) {
    const cleanTopic = chosenTopic.slice(0, 240);
    if (options.pillar && /^E[1-4]$/i.test(String(options.pillar).trim())) {
      args.push('--genre', String(options.pillar).trim().toUpperCase());
    }
    args.push('--topic', cleanTopic);
    if (count > 1) args.push('--count', String(count));
    if (explicitNotes) {
      args.push('--editorial-notes', explicitNotes.slice(0, 420));
    }
    return {
      args,
      modeText: explicitNotes
        ? `Tema a medida Edutainment 3D ("${cleanTopic}" · enfoque: ${explicitNotes.slice(0, 90)})`
        : `Tema manual Edutainment 3D ("${cleanTopic}")`,
      count,
    };
  }

  if (/\b(todos|all|los\s+4|cuatro\s+pilares)\b/.test(lower)) {
    args.push('--all');
    modeText = 'todos los pilares diarios de Edutainment 3D (4 vídeos)';
  } else if (/\bslot[\s_-]*1\b/.test(lower)) {
    args.push('--genre', 'SLOT_1');
    modeText = 'Paradoja científica con Karlo';
  } else if (/\bslot[\s_-]*2\b/.test(lower)) {
    args.push('--genre', 'SLOT_2');
    modeText = 'Ingeniería paso a paso con Karlo';
  } else if (/\b(e1|cuerpo|biologia|biología|medicina)\b/.test(lower)) {
    args.push('--genre', 'E1');
    modeText = 'Pilar E1 (🧬 Ciencia Extrema & Cuerpo Humano 3D)';
  } else if (/\b(e2|historia|pompeya|antigua|medieval|misterio)\b/.test(lower)) {
    args.push('--genre', 'E2');
    modeText = 'Pilar E2 (🏛️ Historia Inmersiva & Misterios Reales 3D)';
  } else if (/\b(e3|ingenieria|ingeniería|maquina|máquina|mente|psicologia|psicología)\b/.test(lower)) {
    args.push('--genre', 'E3');
    modeText = 'Ingeniería paso a paso 3D';
  } else if (/\b(e4|paradoja|paradojas|abisal|planeta|universo)\b/.test(lower)) {
    args.push('--genre', 'E4');
    modeText = 'Paradojas científicas 3D';
  } else if (/\b(g1|aviacion|aviación|vuelo|mayday|aereo|aéreo|catastrofe|catástrofe)\b/.test(lower)) {
    args.push('--genre', 'G1');
    modeText = 'Género 1 (✈️ Aviación Internacional & Seguridad Aérea)';
  } else if (/\b(g2|ciber|ciberataque|hacker)\b/.test(lower)) {
    args.push('--genre', 'G2');
    modeText = 'Género 2 (💻 Ciberataques & Amenazas)';
  } else if (/\b(g3|ia|ai|tech|robot|chip|chips|hardware)\b/.test(lower)) {
    args.push('--genre', 'G3');
    modeText = "Género 3 (🤖 IA, Chips & Hardware)";
  } else if (/\b(g4|espacio|nasa|ciencia)\b/.test(lower)) {
    args.push('--genre', 'G4');
    modeText = 'Género 4 (🚀 Espacio & Ciencia Extrema)';
  } else {
    args.push('--genre', 'AUTO');
  }

  if (count > 1 && args.includes('--genre')) {
    args.push('--count', count.toString());
    modeText += ` [Lote de ${count} vídeos sin repetir temas]`;
  }

  if (explicitNotes && !args.includes('--editorial-notes')) {
    args.push('--editorial-notes', explicitNotes.slice(0, 420));
  }

  return { args, modeText, count };
}

function normalizeLooseSpanish(text) {
  return String(text || '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

const SPANISH_SMALL_COUNTS = {
  un: 1, uno: 1, una: 1,
  dos: 2, ambos: 2,
  tres: 3,
  cuatro: 4,
  cinco: 5,
};

function extractRequestedVideoCount(normText) {
  const norm = normalizeLooseSpanish(normText);
  const cmdNum = norm.match(/^!(?:video|mp4)s?\s+(\d+)\b/);
  if (cmdNum) {
    return Math.min(5, Math.max(1, parseInt(cmdNum[1], 10) || 1));
  }
  const digitMatch = norm.match(/\b(?:los\s+|las\s+)?(\d+)\s+(?:ultimos?\s+)?(?:videos?|mp4|masters?|entregas?)\b/) ||
    norm.match(/\b(?:ultimos?)\s+(\d+)\s*(?:videos?|mp4|masters?)?\b/);
  if (digitMatch) {
    return Math.min(5, Math.max(1, parseInt(digitMatch[1], 10) || 1));
  }
  const wordMatch = norm.match(/\b(?:los\s+)?(dos|ambos|tres|cuatro|cinco)\s+(?:ultimos?\s+)?(?:videos?|mp4|masters?|entregas?)?\b/) ||
    norm.match(/\b(?:ultimos?)\s+(dos|tres|cuatro|cinco)\b/);
  if (wordMatch && SPANISH_SMALL_COUNTS[wordMatch[1]]) {
    return SPANISH_SMALL_COUNTS[wordMatch[1]];
  }
  return 1;
}
function classifyWhatsAppIntent(rawText) {
  const raw = String(rawText || '').trim();
  const norm = normalizeLooseSpanish(raw);
  if (!norm) {
    return { intent: 'ignore' };
  }

  // 1. Comandos explícitos con prefijo !
  if (/^!(?:ayuda|help|menu)\b/.test(norm) || norm === 'ayuda' || norm === 'help' || norm === 'menu') {
    return { intent: 'help' };
  }
  if (/^!(?:parar|detener|cancelar|stop)\b/.test(norm) || norm === 'parar' || norm === 'detener' || norm === 'cancelar') {
    return { intent: 'stop' };
  }
  if (/^!(?:estado|servidor|ram|cpu)\b/.test(norm) || norm === 'estado' || norm === 'servidor') {
    return { intent: 'server_status' };
  }
  if (/^!(?:fallas|errores|reporte)\b/.test(norm) || norm === 'fallas' || norm === 'errores') {
    return { intent: 'failure_report' };
  }
  if (/^!(?:condicion|proyecto|avance|progreso)\b/.test(norm) || norm === 'condicion' || norm === 'proyecto') {
    return { intent: 'project_condition' };
  }
  if (/^!(?:video|mp4)s?\b/.test(norm) || norm === 'video') {
    return { intent: 'send_video', count: extractRequestedVideoCount(norm) };
  }
  if (norm.startsWith('!generar')) {
    return { intent: 'generate', command: parseGenerateCommand(raw) };
  }

  // Detectar si pide reenviar vídeos YA generados (ej. "mandem los dos ultimos video genrafos", "pero el video?")
  const asksToSendExistingVideo =
    /\b(?:enviar|enviame|mand\w*|pasam\w*|dam\w*|reenvi\w*)\b.*\b(?:ultimos?\s+)?(?:videos?|mp4|masters?)\b/.test(norm) &&
    !/\b(?:sobre|acerca\s+de|explicando|nuev[oa]\s+versi\w*|complementari\w*|mas\s+plano\w*|otro\s+video|hacer|haz)\b/.test(norm);

  // Detectar si el mensaje pide CREAR / MODIFICAR / AGREGAR PLANOS / NUEVA VERSIÓN (bloquea secuestro de !video)
  // Nota: ignorar participios pasados ("generados"/"genrafos"/"mandado a generar") cuando solo consulta avance o pide envío
  const normWithoutPastParticiple = norm
    .replace(/\b(?:mandad[oa]s?\s+a\s+)?(?:generad[oa]s?|genrad[oa]s?|genraf[oa]s?|gnerad[oa]s?)\b/g, 'ya_hechos')
    .replace(/\b(?:se\s+(?:sigue|sguligue|siguen)|sigue)\s+(?:generand\w*|renderizand\w*)\b/g, 'en_progreso');

  const hasCreationOrRevisionCue =
    !asksToSendExistingVideo && (
      /\b(?:gener\w*|genr\w*|gner\w*|produc\w*|saca(?:r|te|me)?|lanza(?:r|te)?|armar|arma(?:te)?)\b/.test(normWithoutPastParticiple) ||
      /\b(?:haz(?:me|te)?|hacer|haga(?:s|n)?|crea(?:r|me)?)\b.*\b(?:otro|video|version|plano|episodio|corto)\b/.test(normWithoutPastParticiple) ||
      /\b(?:nuev[oa]\s+versi\w*|complementari\w*|mas\s+plano\w*|segrega\w*\s+mas|agrega\w*\s+mas|falta\s+contexto|poco\s+contexto|dile\s+al\s+mot(?:or|ro))\b/.test(normWithoutPastParticiple)
    );

  // Evitar que "generame un chiste" dispare producción de vídeo
  const isJokeOrPureText = /\b(?:chiste|broma|poema|adivinanza)\b/.test(norm);

  // 2. Cancelación urgente en lenguaje natural con tipeo rápido ("manoo cancrl", "cancela lo que estes haciendo")
  if (
    raw.length <= 120 &&
    !hasCreationOrRevisionCue &&
    /\b(?:cancela|cancelar|cancrl|cancel|deten|detener|frena|para\s+(?:todo|el\s+render|la\s+produccion|lo\s+que))\b/.test(norm)
  ) {
    return { intent: 'stop' };
  }

  // 3. Progreso / porcentaje / cuánto tiempo falta / si sigue generando en lenguaje natural con typos
  const asksProgressOrEta =
    /\b(?:cuant[oa]s?|cubt[oa]s?|cuan\w*)\s*(?:tiempo\s+)?n?\s*falta\b/.test(norm) ||
    /\b(?:cuantonfalta|porcentaje|porcentaj\w*|avanze|avance|progreso)\b/.test(norm) ||
    /\b(?:como\s+va(?:\s+el\s+(?:video|render|proyecto|motor))?|estado\s+del\s+(?:proyecto|video|render))\b/.test(norm) ||
    /\b(?:en_progreso|sigue\s+renderiz\w*|falta\s+para\s+que\s+t[er]{1,2}m[ri]{1,2}n\w*|ya\s+(?:termino|acabo|salio|esta\s+listo)|reporta\s+la\s+condi\w*|rrppsrta\s+la\s+condi\w*)\b/.test(normWithoutPastParticiple);

  if (raw.length <= 180 && !hasCreationOrRevisionCue && asksProgressOrEta) {
    if (asksToSendExistingVideo) {
      return { intent: 'send_video', count: extractRequestedVideoCount(norm) };
    }
    return { intent: 'project_condition' };
  }

  // 4. Estado físico del servidor AWS (NUNCA si pregunta por avance/porcentaje/render o se queja de esa respuesta)
  if (
    raw.length <= 90 &&
    !hasCreationOrRevisionCue &&
    !asksProgressOrEta &&
    !/\b(?:unico\s+que\s+me\s+contestas|no\s+me\s+contestes)\b/.test(norm) &&
    /\b(?:estado\s+del\s+servidor|cuanta\s+ram|espacio\s+en\s+disco|uso\s+de\s+cpu)\b/.test(norm)
  ) {
    return { intent: 'server_status' };
  }

  // 5. Reporte de fallas ("hubo fallas", "reporte de fallas", "que errores dio", "por que esos errores")
  if (
    raw.length <= 130 &&
    !hasCreationOrRevisionCue &&
    /\b(?:reporte\s+de\s+fallas|hubo\s+fallas|que\s+errores\s+hubo|ver\s+errores|por\s+que\s+eso+s+\s+err\w*|que\s+fallo)\b/.test(norm)
  ) {
    return { intent: 'failure_report' };
  }

  // 6. Envío de 1 o varios vídeos YA generados (incluye "mandem los dos ultimos video genrafos", "pero el video?")
  if (
    !hasCreationOrRevisionCue &&
    raw.length <= 150 &&
    (
      norm === 'ultimo video' ||
      asksToSendExistingVideo ||
      /pero\s+(?:y\s+)?el\s+(?:video|mp4)\??$/.test(norm)
    )
  ) {
    return { intent: 'send_video', count: extractRequestedVideoCount(norm) };
  }

  // 7. Pedido directo de "otro vídeo" automático con tolerancia a typos ("anda genrabdo otro mano", "okey anda genrando otro mientras subo ese")
  if (!isJokeOrPureText) {
    const directTopicCmd =
      raw.match(/^(?:oye\s+|mano\s+|okey\s+|ok\s+)*(?:genera(?:r|me)?|genra(?:r|me)?|haz(?:me)?|produce|crea)\s+(?:un\s+)?(?:nuevo\s+)?(?:video|vídeo|episodio)\s+(?:sobre|de|acerca\s+de|explicando)\s+(.+)$/i);
    if (directTopicCmd && directTopicCmd[1] && directTopicCmd[1].trim().length >= 5 && directTopicCmd[1].trim().length <= 180) {
      return {
        intent: 'generate',
        command: parseGenerateCommand('', { topic: directTopicCmd[1].trim() }),
      };
    }

    const asksAnotherAuto =
      /\b(?:anda\s+)?(?:gener\w*|genr\w*|gner\w*|produc\w*|haz(?:me|te)?|saca(?:te|me)?|lanza(?:te)?|dale)\s+(?:otro|uno\s+nuevo|un\s+nuevo\s+video|otro\s+video|noticiero|iniciar\s+produccion)\b/.test(norm) &&
      !/\b(?:sobre|acerca\s+de|explicando|pompeya|version\s+complementaria|mas\s+plano|contexto)\b/.test(norm);

    if (asksAnotherAuto || norm.includes('generar noticiero') || norm.includes('iniciar produccion')) {
      return {
        intent: 'generate',
        command: parseGenerateCommand(raw),
      };
    }

    // 8. Peticiones complejas de producción/revisión con contexto específico -> Resolver con Gemini NLU directo
    if (hasCreationOrRevisionCue) {
      return { intent: 'nlu_candidate' };
    }
  }

  return { intent: 'chat_or_nlu' };
}

const DEFAULT_NLU_MODELS = [
  'gemini-3.5-flash-lite',
  'gemini-3.5-flash',
  'gemini-3.1-flash-lite',
];

/**
 * Intérprete NLU ligero directo con Gemini API (0 dependencia de `agy`):
 * Desambigua mensajes coloquiales o con errores de tipeo desde WhatsApp y extrae
 * intenciones estructuradas (`generate_auto`, `generate_topic`, `send_video`, `project_condition`,
 * `failure_report`, `server_status`, `stop`, `chat`) junto con tema y notas editoriales.
 */
async function resolveNaturalIntentWithGemini(rawText, historyContext = '', workspaceDir = process.cwd(), options = {}) {
  const fetchImpl = options.fetchImpl || global.fetch;
  const models = options.models || DEFAULT_NLU_MODELS;
  const timeoutMs = Number(options.timeoutMs || 10000);
  const apiKey =
    options.apiKey !== undefined
      ? String(options.apiKey || '').trim()
      : loadGeminiApiKey(workspaceDir);

  if (!apiKey || typeof fetchImpl !== 'function') {
    return null;
  }

  const liveStatusBlock = options.liveStatusSummary
    ? `\nTelemetría en vivo del motor en este instante:\n${options.liveStatusSummary}\n`
    : '';

  const prompt = [
    'Eres el enrutador autónomo de TikTok Radar 3D en WhatsApp (Perú).',
    'El usuario escribe rápido desde el celular (puede tener errores ortográficos como "genrabdo", "genrafos", "cubto", "sguligue", "avanze", "motro").',
    'Clasifica su mensaje en JSON estricto con estas claves:',
    '{',
    '  "intent": "generate_auto" | "generate_topic" | "send_video" | "project_condition" | "failure_report" | "server_status" | "stop" | "chat",',
    '  "count": 1,',
    '  "topic": "Si intent es generate_topic, redacta en español claro la pregunta educativa central a investigar. Vacío en otros casos.",',
    '  "editorial_notes": "Si el usuario pidió detalles específicos, resúmelos aquí en 1-2 oraciones claras. Vacío si no aplica.",',
    '  "pillar": "AUTO" | "E1" | "E2" | "E3" | "E4",',
    '  "direct_reply": "Si intent es chat (saludo, broma, duda conversacional o aclaración rápida), responde aquí SIEMPRE de forma breve, útil y natural en español peruano usando la telemetría en vivo si aplica. Solo deja vacío si pide auditar código fuente profundo del servidor."',
    '}',
    'REGLAS CLAVE:',
    '- CUALQUIER pregunta sobre si un vídeo se sigue generando, cuánto tiempo falta para terminar de renderizar, porcentaje de avance o cómo va la producción DEBE ser "project_condition" (PROHIBIDO usar "server_status" para eso; "server_status" es SOLO cuando pide RAM, CPU, disco o uptime de Linux).',
    '- Si pide que le mandes/envíes los últimos N vídeos ya generados (ej. "mándame los dos últimos videos"), usa "send_video" y pon "count": N (entre 1 y 5).',
    '- Si pregunta qué errores hubo o por qué falló algo, usa "failure_report".',
    '- Si el usuario menciona "el último video" para criticarlo o pedir que el motor haga una nueva versión complementaria o agregue más contexto/planos, el intent DEBE ser "generate_topic" (NUNCA "send_video").',
    '- Si pide "anda generando otro", "saca otro video", "haz otro mientras subo este" sin tema específico, usa "generate_auto".',
    '- Si usa "chat", llena SIEMPRE "direct_reply" para responder al instante sin dejar al usuario esperando.',
    liveStatusBlock,
    historyContext ? `\nHistorial reciente:\n${historyContext}` : '',
    `\nMensaje actual del usuario: ${JSON.stringify(String(rawText || '').slice(0, 1200))}`,
  ]
    .filter(Boolean)
    .join('\n');

  for (const model of models) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const url = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${encodeURIComponent(apiKey)}`;
      const resp = await fetchImpl(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: controller.signal,
        body: JSON.stringify({
          contents: [{ parts: [{ text: prompt }] }],
          generationConfig: {
            temperature: 0.1,
            responseMimeType: 'application/json',
          },
        }),
      });
      if (!resp.ok) continue;
      const payload = await resp.json().catch(() => ({}));
      const rawJson = (payload?.candidates?.[0]?.content?.parts || [])
        .filter((p) => !p.thought)
        .map((p) => p.text || '')
        .join('')
        .trim()
        .replace(/^```(?:json)?\s*|\s*```$/gi, '');
      if (!rawJson) continue;
      const parsed = JSON.parse(rawJson);
      if (parsed && typeof parsed.intent === 'string') {
        const rawCount = Number(parsed.count);
        const safeCount = Number.isFinite(rawCount) && rawCount >= 1 ? Math.min(5, Math.round(rawCount)) : 1;
        return {
          intent: parsed.intent,
          count: safeCount,
          topic: String(parsed.topic || '').trim(),
          editorialNotes: String(parsed.editorial_notes || '').trim(),
          pillar: String(parsed.pillar || 'AUTO').trim().toUpperCase(),
          directReply: String(parsed.direct_reply || '').trim(),
          model,
        };
      }
    } catch (e) {
      // Siguiente modelo
    } finally {
      clearTimeout(timer);
    }
  }
  return null;
}

/**
 * Memoria corta acotada en RAM de los últimos turnos de WhatsApp para evitar
 * que `agy` pierda el hilo en respuestas cortas ("Sisi porfa", "dale", "confirma").
 */
class RecentConversationBuffer {
  constructor(maxTurns = 8, maxCharsPerTurn = 280) {
    this.maxTurns = maxTurns;
    this.maxCharsPerTurn = maxCharsPerTurn;
    this._turns = [];
  }

  addTurn(role, text) {
    const clean = String(text || '')
      .replace(/^🤖\s*\*?Antigravity(?:\s+AWS)?:?\*?\s*/i, '')
      .replace(/\s+/g, ' ')
      .trim();
    if (!clean) return;
    const clipped =
      clean.length > this.maxCharsPerTurn
        ? `${clean.slice(0, this.maxCharsPerTurn - 1)}…`
        : clean;
    this._turns.push({
      role: role === 'assistant' ? 'Antigravity' : 'Usuario',
      text: clipped,
    });
    while (this._turns.length > this.maxTurns) {
      this._turns.shift();
    }
  }

  formatContext() {
    if (this._turns.length === 0) return '';
    return this._turns.map((t) => `- ${t.role}: ${t.text}`).join('\n');
  }

  get length() {
    return this._turns.length;
  }
}

function buildAgyWhatsAppPrompt(cleanBody, historyContext = '') {
  const userMsg = String(cleanBody || '').trim().slice(0, 1200);
  const historyBlock = historyContext
    ? `\nContexto reciente de esta conversación en WhatsApp:\n${historyContext}\n`
    : '';
  return (
    `Eres el Agente Antigravity operando en vivo en el servidor AWS de TikTok Radar (~/TIKTOK-NEWS).\n` +
    `MODO RESPUESTA ÁGIL WHATSAPP:\n` +
    `- Responde en español de forma directa, clara y concisa para lectura móvil.\n` +
    `- NO leas archivos gigantes completos como ESTADO_PROYECTO.md entero salvo que sea indispensable (si necesitas contexto del estado, usa solo \`head -n 45 ESTADO_PROYECTO.md\`).\n` +
    `- Prioriza terminar en menos de 30 segundos en consultas informativas.` +
    `${historyBlock}\n` +
    `Mensaje actual del usuario desde WhatsApp: "${userMsg}"\n` +
    `Respuesta directa para WhatsApp:`
  );
}

async function getOwnerChat(client, owner, Chat) {
  if (!isDirectUserChat(owner)) throw new Error('El titular necesita un chat directo.');
  let chat;
  try {
    chat = await client.getChatById(owner);
  } catch (error) {
    // La ficha completa incluye el contenido del último mensaje. Para recuperar
    // el lote basta la misma consulta sin serialización que utiliza Chat.fetchMessages.
    if (!client.pupPage) throw error;
    const row = await client.pupPage.evaluate(async id => {
      const raw = await window.WWebJS.getChat(id, {getAsModel:false});
      if (!raw || raw.id?._serialized !== id || raw.groupMetadata) return null;
      return {unreadCount:raw.unreadCount, frontier:raw.lastReceivedKey?._serialized};
    }, owner);
    if (row && Number.isInteger(row.unreadCount)) {
      chat = new Chat(client, {id:{_serialized:owner}, isGroup:false, unreadCount:row.unreadCount});
      if (row.frontier) chat.lastMessage = {id:{_serialized:row.frontier}};
    }
  }
  if (!chat || chat.id?._serialized !== owner || chat.isGroup || chat.isChannel) {
    throw new Error('No se encontró el chat del titular registrado.');
  }
  return chat;
}

async function recoverUnread(chat, processMessage) {
  const count = chat.unreadCount;
  if (!(count > 0) || chat.isGroup || chat.isChannel || !isDirectUserChat(chat.id?._serialized)) return;
  const frontier = serializedMessageId(chat.lastMessage?.id);
  let limit = count;
  let previousSize = -1;
  let messages;
  while (true) {
    const fetched = await chat.fetchMessages({limit});
    const end = frontier ? fetched.findIndex(msg => serializedMessageId(msg.id) === frontier) : fetched.length - 1;
    messages = fetched.slice(0, end + 1).filter(msg => !msg.fromMe);
    if (messages.length >= count) break;
    if (fetched.length < limit || fetched.length === previousSize) {
      throw new Error('No se recuperó la frontera de mensajes pendientes del chat.');
    }
    previousSize = fetched.length;
    limit *= 2;
  }
  for (const msg of messages.slice(-count)) await processMessage(msg);
  // sendSeen marca todo el chat. Un mensaje recibido durante el lote debe seguir pendiente.
  const [latest] = await chat.fetchMessages({limit: 1, fromMe: false});
  if (latest && serializedMessageId(latest.id) === serializedMessageId(messages.at(-1).id)) {
    await chat.sendSeen();
  }
}

function getFailureReport(statusFile, logFile) {
  const status = readReceipt(statusFile);
  let log = '';
  let logDate = '';
  try {
    log = fs.readFileSync(logFile, 'utf8').trim().split('\n').filter(Boolean).at(-1) || '';
    logDate = fs.statSync(logFile).mtime.toISOString();
  } catch {}
  const states = {idle: 'En espera', running: 'Turno en curso', completed: 'Turno completado', deferred: 'Diseño en espera de reintento', cancelled: 'Cancelado por el usuario',
    blocked_qc: 'Bloqueado por calidad', failed: 'Fallo de producción'};
  const lines = ['*Último estado de producción registrado*'];
  if (states[status?.state]) {
    let date = status.updated_at || (status.state === 'completed' ? status.completed_at : status.failed_at) || status.started_at;
    if (!date) {
      try { date = fs.statSync(statusFile).mtime.toISOString(); } catch {}
    }
    lines.push(states[status.state] + ' · ' + (date || 'fecha desconocida'));
    if (status.delivery_dir) lines.push('Entrega · ' + path.basename(status.delivery_dir));
    if (status.phase) lines.push(status.phase);
    if (status.last_error && ['blocked_qc', 'failed', 'cancelled'].includes(status.state)) lines.push(status.last_error);
    if (status.maintenance_warning) lines.push('Mantenimiento · ' + status.maintenance_warning);
    lines.push('Fuentes · estado del turno' + (log ? ' y registro de producción' : ''));
  } else {
    lines.push('Estado desconocido');
    if (log) lines.push('Última línea del registro (' + logDate + ') · ' + log.slice(-200));
    else lines.push('Sin datos legibles del turno ni del registro.');
  }
  return lines.join('\n');
}

module.exports = {
  watchPairing,
  getOwnerChat,
  recoverUnread,
  getFailureReport,
  deliveryReference,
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
  DEFAULT_NLU_MODELS,
  buildAgyWhatsAppPrompt,
  resolveWorkspaceDir,
  resolveChromePath,
  normalizePhone,
  normalizeLooseSpanish,
  extractRequestedVideoCount,
  isDirectUserChat,
  isSelfChatMessage,
  authorizeMessage,
  parseGenerateCommand,
  classifyWhatsAppIntent,
  resolveNaturalIntentWithGemini,
};
