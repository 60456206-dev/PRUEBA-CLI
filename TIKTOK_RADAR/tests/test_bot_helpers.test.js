const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const {createHash} = require('node:crypto');
const {EventEmitter} = require('node:events');

const {
  watchPairing,
  findSentDocument,
  findSentCover,
  serializedMessageId,
  hasApprovedVisualReview,
  readApprovedDelivery,
  deliverReviewedCover,
  BoundedIdSet,
  RecentConversationBuffer,
  buildAgyWhatsAppPrompt,
  resolveWorkspaceDir,
  resolveChromePath,
  normalizePhone,
  extractRequestedVideoCount,
  isDirectUserChat,
  isSelfChatMessage,
  authorizeMessage,
  parseGenerateCommand,
  classifyWhatsAppIntent,
  resolveNaturalIntentWithGemini,
} = require('../whatsapp_bot/bot_helpers');
const {
  DEFAULT_TRANSCRIPTION_MODELS,
  loadEnvVarsFromFiles,
  normalizeAudioMimeType,
  transcribeAudioBase64,
} = require('../whatsapp_bot/audio_transcriber');

function pairingFixture(t) {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'radar-qr-'));
  t.after(() => fs.rmSync(directory, {recursive:true, force:true}));
  const client = new EventEmitter();
  const file = path.join(directory, 'qr_ascii.txt');
  const legacy = path.join(directory, 'qr_raw.txt');
  fs.writeFileSync(file, 'anterior');
  fs.writeFileSync(legacy, 'anterior');
  const retries = [];
  const pending = new Set();
  const timers = {
    setTimeout(fn, ms) { const timer = {fn, ms}; pending.add(timer); return timer; },
    clearTimeout(timer) { pending.delete(timer); },
  };
  const link = watchPairing(client, {directory, timers, offline() {},
    renderQR: value => 'imagen ' + value, reconnect: reason => retries.push(reason)});
  return {client, link, file, legacy, retries, pending};
}

test('LOGOUT espera el QR del cliente sin abrir otro navegador y retira el código al vincular', t => {
  const {client, link, file, legacy, pending} = pairingFixture(t);
  assert.equal(fs.existsSync(file) || fs.existsSync(legacy), false);
  client.emit('disconnected', 'LOGOUT');
  assert.deepEqual([...pending].map(v => v.ms), [45000]);
  client.emit('qr', 'primero');
  assert.equal(pending.size, 0);
  client.emit('qr', 'segundo');
  assert.equal(link.hasQR(), true);
  assert.equal(fs.readFileSync(file, 'utf8'), 'imagen segundo');
  assert.equal(fs.statSync(file).mode & 0o777, 0o600);
  assert.equal(fs.existsSync(legacy), false);
  client.emit('authenticated');
  assert.equal(link.hasQR(), false);
  assert.equal(fs.existsSync(file), false);
});

test('una desconexión repetida deja un solo reintento y ready lo cancela', t => {
  const {client, pending, retries, file, link} = pairingFixture(t);
  client.emit('qr', 'anterior');
  client.emit('disconnected', 'LOGOUT');
  assert.equal(fs.existsSync(file) || link.hasQR(), false);
  client.emit('disconnected', 'CONFLICT');
  assert.deepEqual([...pending].map(v => v.ms), [5000]);
  client.emit('ready');
  assert.equal(pending.size, 0);
  client.emit('disconnected', 'LOGOUT');
  for (const timer of pending) timer.fn();
  assert.deepEqual(retries, ['LOGOUT']);
  client.emit('qr', 'nuevo');
  client.emit('auth_failure');
  assert.equal(fs.existsSync(file) || link.hasQR(), false);
});

test('la entrega de Miga requiere la revisión favorable de sus propios planos', t => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'radar-revision-'));
  t.after(() => fs.rmSync(folder, {recursive: true, force: true}));
  const write = (name, data) => fs.writeFileSync(path.join(folder, name), JSON.stringify(data));
  const bytes = Buffer.from('fotogramas revisados');
  const cover = Buffer.from('portada revisada');
  const coverPath = path.join(folder, 'PORTADA_TIKTOK_916.jpg');
  const masterPath = path.join(folder, 'NOTICIERO_FINAL_62S.mp4');
  fs.writeFileSync(coverPath, cover);
  fs.writeFileSync(masterPath, bytes);
  const hashes = {sha256_master:createHash('sha256').update(bytes).digest('hex'),
    sha256_portada:createHash('sha256').update(cover).digest('hex')};
  const qc = {verdict:'PASS', errors:[]};
  write('QC_AUDIT_REPORT.json', qc);
  assert.equal(hasApprovedVisualReview(folder), false);
  write('QC_AUDIT_REPORT.json', {...qc,...hashes});
  assert.equal(hasApprovedVisualReview(folder), false);
  write('metadata.json', {presenter:'Karlo', serie:'', beat_timeline:[{shot_id:'SH01'}]});
  write('REVISION_VISUAL.json', {...hashes, modalidad:'noticia', firma_editorial:'revision',
    recomendacion:'conservar', repeticiones:[], portada_legible:true, planos:[{id:'SH01', visible:true}]});
  assert.equal(hasApprovedVisualReview(folder), true);
  fs.unlinkSync(path.join(folder, 'REVISION_VISUAL.json'));
  write('metadata.json', {serie: 'ingenieria', beats: [{shot_id: 'SH01'}]});
  assert.equal(hasApprovedVisualReview(folder), false);
  const review = {recomendacion: 'conservar', portada_legible: true, repeticiones: [], planos: [{id: 'SH01', visible: true}]};
  write('REVISION_VISUAL.json', review);
  assert.equal(hasApprovedVisualReview(folder), false);
  write('REVISION_VISUAL.json', {...review, ...hashes});
  assert.equal(hasApprovedVisualReview(folder), true);
  write('QC_AUDIT_REPORT.json', {...qc, visual_originality:{sha256:'otro-montaje'}});
  assert.equal(hasApprovedVisualReview(folder), false);
  write('QC_AUDIT_REPORT.json', {...qc, visual_originality:{sha256:hashes.sha256_master}});
  assert.equal(hasApprovedVisualReview(folder), true);
  const signed = {...review, ...hashes, firma_editorial:'auditoria'};
  write('REVISION_VISUAL.json', signed);
  assert.equal(hasApprovedVisualReview(folder), false);
  write('REVISION_LOCAL.json', {estado:'ajustar', sha256_master:signed.sha256_master});
  assert.equal(hasApprovedVisualReview(folder), false);
  write('REVISION_LOCAL.json', {estado:'conservar', sha256_master:signed.sha256_master});
  assert.equal(hasApprovedVisualReview(folder), true);
  write('metadata.json', {serie:'ingenieria', setting:'Estación de bombeo', beats:[{shot_id:'SH01'}]});
  assert.equal(hasApprovedVisualReview(folder), false);
  write('REVISION_VISUAL.json', {...signed, escenario_reconocible:true});
  assert.equal(hasApprovedVisualReview(folder), true);
  const actual = {serie:'ingenieria', presenter:'Karlo', setting:'Lonja', beats:[{shot_id:'SH01'}],
    shots:[{id:'SH01',location:'Muelle',reactionAt:.65}]};
  write('metadata.json', actual);
  assert.equal(hasApprovedVisualReview(folder), false);
  const checked = {...review, escenario_reconocible:true, apertura_con_accion:true,
    planos:[{id:'SH01',visible:true,reaccion_posterior:true}]};
  write('REVISION_VISUAL.json', checked);
  assert.equal(hasApprovedVisualReview(folder), false);
  write('REVISION_VISUAL.json', {...signed,...checked,planos:[{id:'SH01',visible:true,reaccion_posterior:false}]});
  assert.equal(hasApprovedVisualReview(folder), false);
  write('REVISION_VISUAL.json', {...signed,...checked});
  assert.equal(hasApprovedVisualReview(folder), true);
  write('metadata.json', {...actual,revision_lugar_por_plano:true});
  assert.equal(hasApprovedVisualReview(folder), false);
  const location = {...checked.planos[0], lugar_visible:true, detalle_lugar:'Bolardo del muelle'};
  for (const [row, allowed] of [
    [{...location, lugar_visible:false}, false], [{...location, detalle_lugar:' '}, false], [location, true],
  ]) {
    write('REVISION_VISUAL.json', {...signed, ...checked, planos:[row]});
    assert.equal(hasApprovedVisualReview(folder), allowed);
  }
  const approved = readApprovedDelivery(folder);
  fs.writeFileSync(coverPath, 'portada de otro episodio');
  assert.equal(hasApprovedVisualReview(folder), false);
  fs.unlinkSync(coverPath);
  assert.equal(hasApprovedVisualReview(folder), false);
  assert.deepEqual(approved.cover, cover);
  fs.writeFileSync(coverPath, cover);
  fs.unlinkSync(path.join(folder,'metadata.json'));
  assert.equal(hasApprovedVisualReview(folder), false);
  write('metadata.json', {...actual,setting:''});
  assert.equal(hasApprovedVisualReview(folder), false);
  write('metadata.json', actual);
  fs.writeFileSync(path.join(folder,'NOTICIERO_FINAL_62S.mp4'), 'otro montaje');
  assert.equal(hasApprovedVisualReview(folder), false);
  write('REVISION_VISUAL.json', {...review, recomendacion: 'ajustar'});
  assert.equal(hasApprovedVisualReview(folder), false);
  write('REVISION_VISUAL.json', {...review, planos: [{id: 'SH02', visible: true}]});
  assert.equal(hasApprovedVisualReview(folder), false);
});

test('el bot comprueba la etapa y la evidencia visual de cada experimento antes de enviar', t => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'radar-experimento-'));
  t.after(() => fs.rmSync(folder, {recursive:true, force:true}));
  const write = (name, data) => fs.writeFileSync(path.join(folder, name), JSON.stringify(data));
  const hash = createHash('sha256').update('prueba').digest('hex');
  for (const name of ['NOTICIERO_FINAL_62S.mp4','PORTADA_TIKTOK_916.jpg']) {
    fs.writeFileSync(path.join(folder,name),'prueba');
  }
  write('QC_AUDIT_REPORT.json',{verdict:'PASS',sha256_master:hash});
  write('REVISION_LOCAL.json',{estado:'conservar',sha256_master:hash});
  const meta = {serie:'ingenieria',presenter:'Karlo',setting:'Taller',discovery:{resultado:'Baja.'},
    beats:[{shot_id:'SH01',discovery_stage:'resultado'}],
    shots:[{id:'SH01',location:'Banco',experiment:{stage:'resultado'}}]};
  write('metadata.json',meta);
  const review = {sha256_master:hash,sha256_portada:hash,firma_editorial:'revision',
    escenario_reconocible:true,apertura_con_accion:true,portada_legible:true,
    recomendacion:'conservar',repeticiones:[]};
  const row = {id:'SH01',visible:true,lugar_visible:true,detalle_lugar:'Banco del taller'};
  const proof = {...row,demostracion_clara:true,evidencia_observada:'Baja la barra.'};
  for (const [sample,allowed] of [[row,false],[{...proof,demostracion_clara:false},false],
    [{...proof,evidencia_observada:' '},false],[proof,true]]) {
    write('REVISION_VISUAL.json',{...review,planos:[sample]});
    assert.equal(hasApprovedVisualReview(folder),allowed);
  }
  meta.shots[0].experiment.stage = 'prediccion';
  write('metadata.json',meta);
  assert.equal(hasApprovedVisualReview(folder),false);
});

test('una entrega infantil necesita una explicación y la misma pista en dos planos en orden', t => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'radar-infantil-'));
  t.after(() => fs.rmSync(folder, {recursive:true, force:true}));
  const write = (name, data) => fs.writeFileSync(path.join(folder, name), JSON.stringify(data));
  const hash = createHash('sha256').update('prueba').digest('hex');
  for (const name of ['NOTICIERO_FINAL_62S.mp4', 'PORTADA_TIKTOK_916.jpg']) {
    fs.writeFileSync(path.join(folder, name), 'prueba');
  }
  write('QC_AUDIT_REPORT.json', {verdict:'PASS', sha256_master:hash});
  write('REVISION_LOCAL.json', {estado:'conservar', sha256_master:hash});
  const ids = ['SH01', 'SH02'];
  write('metadata.json', {serie:'ingenieria', presenter:'Karlo', setting:'Mercado', revision_infantil:true,
    beats:ids.map(shot_id => ({shot_id})), shots:ids.map(id => ({id, location:'Balanza'}))});
  const report = {sha256_master:hash, sha256_portada:hash, firma_editorial:'revision',
    escenario_reconocible:true, apertura_con_accion:true, portada_legible:true,
    recomendacion:'conservar', repeticiones:[], planos:ids.map(id => ({id, visible:true}))};
  const check = {lenguaje_sencillo:true, objeto_reconocible:true, pista_continua:true, resultado_visible:true,
    causa_clara:true, plano_pista:'SH01', plano_resultado:'SH02', pista_observada:'La punta toca la raya.',
    resultado_observado:'La punta queda debajo.', relato_infantil:'La manzana hace bajar el plato.', ajustes:[]};
  write('REVISION_VISUAL.json', report);
  assert.equal(hasApprovedVisualReview(folder), false);
  for (const change of [{causa_clara:false}, {lenguaje_sencillo:false}, {pista_continua:false},
      {objeto_reconocible:false}, {resultado_visible:false}, {pista_observada:''}, {relato_infantil:'  '},
      {plano_resultado:'SH01'}, {plano_pista:'SH03'}, {ajustes:[{plano:'SH02', cambio:'Acerca el plato.'}]}]) {
    write('REVISION_VISUAL.json', {...report, comprension_infantil:{...check, ...change}});
    assert.equal(hasApprovedVisualReview(folder), false, JSON.stringify(change));
  }
  write('REVISION_VISUAL.json', {...report, comprension_infantil:check});
  assert.equal(hasApprovedVisualReview(folder), true);
});

test('un reintento recupera el acuse de la portada exacta antes de enviar o recuperar el documento', async t => {
  const deliveryDir = fs.mkdtempSync(path.join(os.tmpdir(),'radar-envio-'));
  t.after(() => fs.rmSync(deliveryDir, {recursive:true,force:true}));
  const message = {fromMe:true, type:'image', id:{id:'imagen-1',_serialized:'identificador'}, ack:1};
  let sends = 0;
  const args = {deliveryDir, targetWid:'persona', masterHash:'video', coverHash:'portada', reuseSent:true,
    sendCover:async () => { sends++; return {...message,ack:0}; },
    lookup:async id => { assert.equal(id,'identificador'); return message; }};
  const confirmed = await deliverReviewedCover(args);
  assert.equal(confirmed.portada_messageId,'imagen-1');
  assert.equal(confirmed.portada_ack,1);
  assert.deepEqual(await deliverReviewedCover(args),confirmed);
  assert.equal(sends,1);
  await deliverReviewedCover({...args, coverHash:'otra-portada'});
  await deliverReviewedCover({...args, targetWid:'otro-destino'});
  assert.equal(sends,3);
  await assert.rejects(deliverReviewedCover({...args, lookup:async () => { throw new Error('sesión interrumpida'); }}));
  assert.equal(sends,4);
  assert.equal((await deliverReviewedCover(args)).portada_ack,1);
  assert.equal(sends,4);
  await assert.rejects(deliverReviewedCover({...args, reuseSent:false, sendCover:async () => undefined}));
});

test('reconstruye la clave de WhatsApp cuando el mensaje solo trae sus componentes', () => {
  assert.equal(serializedMessageId({_serialized:'clave-original'}), 'clave-original');
  const direct = Object.freeze({fromMe:true, remote:'persona@lid', id:'ABC', $1:0});
  assert.equal(serializedMessageId(direct), 'true_persona@lid_ABC');
  assert.equal(serializedMessageId({fromMe:false, remote:{_serialized:'grupo@g.us'}, id:'DEF',
    participant:{_serialized:'persona@lid'}}), 'false_grupo@g.us_DEF_persona@lid');
  assert.equal(serializedMessageId({id:'sin-chat'}), null);
  assert.equal(serializedMessageId(undefined), null);
});

test('BoundedIdSet evicts oldest IDs beyond maxSize and promotes duplicates', () => {
  const s = new BoundedIdSet(3);
  s.add('a');
  s.add('b');
  s.add('c');
  assert.equal(s.size, 3);
  s.add('a'); // refresh 'a'
  s.add('d'); // should evict 'b', keeping 'c', 'a', 'd'
  assert.equal(s.has('b'), false);
  assert.equal(s.has('a'), true);
  assert.equal(s.has('c'), true);
  assert.equal(s.has('d'), true);
});

test('normalizePhone strips WID suffixes and formatting characters', () => {
  assert.equal(normalizePhone('34612345678@c.us'), '34612345678');
  assert.equal(normalizePhone('+34 612-345-678'), '34612345678');
  assert.equal(normalizePhone('12345678901234@lid'), '12345678901234');
});

test('isDirectUserChat filters out groups, broadcasts, channels, and status', () => {
  assert.equal(isDirectUserChat('34612345678@c.us'), true);
  assert.equal(isDirectUserChat('9876543210@lid'), true);
  assert.equal(isDirectUserChat('120363000000@g.us'), false);
  assert.equal(isDirectUserChat('status@broadcast'), false);
  assert.equal(isDirectUserChat('12345@newsletter'), false);
  assert.equal(isDirectUserChat(''), false);
});

test('isSelfChatMessage only allows messages sent to own WID/LID or self', () => {
  const botWid = '34600111222@c.us';
  const botLid = '999888777@lid';
  assert.equal(isSelfChatMessage({ fromMe: true, from: botWid, to: botWid }, botWid, botLid), true);
  assert.equal(isSelfChatMessage({ fromMe: true, from: botWid, to: botLid }, botWid, botLid), true);
  assert.equal(isSelfChatMessage({ fromMe: true, from: botWid, to: '34699000111@c.us' }, botWid, botLid), false);
  assert.equal(isSelfChatMessage({ fromMe: false, from: '34699000111@c.us', to: botWid }, botWid, botLid), false);
});

test('authorizeMessage blocks groups, outbound messages, strangers, and bad PINs', () => {
  const botWid = '34600111222@c.us';
  const ownerWid = '34655444333@c.us';
  const strangerWid = '34699888777@c.us';

  // Reject group message
  assert.deepEqual(
    authorizeMessage({
      msg: { fromMe: false, isStatus: false },
      senderWid: '12036300000@g.us',
      ownerWid,
      botWid,
      body: '!estado',
    }),
    { allowed: false, isSelfChat: false, bindOwner: false, reason: 'non_direct_chat' }
  );

  // Reject outbound to stranger
  assert.deepEqual(
    authorizeMessage({
      msg: { fromMe: true, from: botWid, to: strangerWid, isStatus: false },
      senderWid: strangerWid,
      ownerWid,
      botWid,
      body: 'hola',
    }),
    { allowed: false, isSelfChat: false, bindOwner: false, reason: 'outbound_to_other' }
  );

  // Allow self-chat
  const selfRes = authorizeMessage({
    msg: { fromMe: true, from: botWid, to: botWid, isStatus: false },
    senderWid: botWid,
    ownerWid: null,
    botWid,
    body: '!estado',
  });
  assert.equal(selfRes.allowed, true);
  assert.equal(selfRes.isSelfChat, true);
  assert.equal(selfRes.reason, 'self_chat');

  // Block stranger once owner is bound
  const strangerRes = authorizeMessage({
    msg: { fromMe: false, from: strangerWid, to: botWid, isStatus: false },
    senderWid: strangerWid,
    ownerWid,
    botWid,
    body: '!estado',
    env: {},
  });
  assert.equal(strangerRes.allowed, false);
  assert.equal(strangerRes.reason, 'unauthorized_sender');

  // Reject invalid WA_ADMIN_PIN and accept matching WA_ADMIN_PIN
  const badPin = authorizeMessage({
    msg: { fromMe: false, from: strangerWid, to: botWid, isStatus: false },
    senderWid: strangerWid,
    ownerWid,
    botWid,
    body: '!vincular 0000',
    env: { WA_ADMIN_PIN: '9911' },
  });
  assert.equal(badPin.allowed, false);
  assert.equal(badPin.reason, 'invalid_pin');

  const goodPin = authorizeMessage({
    msg: { fromMe: false, from: strangerWid, to: botWid, isStatus: false },
    senderWid: strangerWid,
    ownerWid,
    botWid,
    body: '!vincular 9911',
    env: { WA_ADMIN_PIN: '9911' },
  });
  assert.equal(goodPin.allowed, true);
  assert.equal(goodPin.bindOwner, true);
  assert.equal(goodPin.reason, 'pin_bind');

  // When WHATSAPP_OWNER_PHONE is set, reject non-matching incoming callers even on first bind
  const restrictedBind = authorizeMessage({
    msg: { fromMe: false, from: strangerWid, to: botWid, isStatus: false },
    senderWid: strangerWid,
    ownerWid: null,
    botWid,
    body: '!estado',
    env: { WHATSAPP_OWNER_PHONE: '+34655444333' },
  });
  assert.equal(restrictedBind.allowed, false);

  const ownerBind = authorizeMessage({
    msg: { fromMe: false, from: ownerWid, to: botWid, isStatus: false },
    senderWid: ownerWid,
    ownerWid: null,
    botWid,
    body: '!estado',
    env: { WHATSAPP_OWNER_PHONE: '+34655444333' },
  });
  assert.equal(ownerBind.allowed, true);
  assert.equal(ownerBind.bindOwner, true);
});

test('parseGenerateCommand parses slots, genres, todos, and counts safely', () => {
  assert.deepEqual(parseGenerateCommand('!generar slot 1').args, ['tools/ejecutar_todo.py', '--genre', 'SLOT_1']);
  assert.deepEqual(parseGenerateCommand('!generar slot 2').args, ['tools/ejecutar_todo.py', '--genre', 'SLOT_2']);
  assert.deepEqual(parseGenerateCommand('!generar g3 3 videos').args, ['tools/ejecutar_todo.py', '--genre', 'G3', '--count', '3']);
  assert.deepEqual(parseGenerateCommand('!generar todos').args, ['tools/ejecutar_todo.py', '--all']);
  // Out of bounds count (>10) is ignored
  assert.deepEqual(parseGenerateCommand('!generar g1 99 videos').args, ['tools/ejecutar_todo.py', '--genre', 'G1']);
  // Edutainment 3D pillars & manual topic override
  assert.deepEqual(parseGenerateCommand('!generar e1 2 videos').args, ['tools/ejecutar_todo.py', '--genre', 'E1', '--count', '2']);
  assert.deepEqual(parseGenerateCommand('!generar historia').args, ['tools/ejecutar_todo.py', '--genre', 'E2']);
  assert.deepEqual(
    parseGenerateCommand('!generar tema: ¿Qué pasa si caes en Júpiter?').args,
    ['tools/ejecutar_todo.py', '--topic', '¿Qué pasa si caes en Júpiter?']
  );
});

test('resolveWorkspaceDir and resolveChromePath pick existing paths cleanly', () => {
  const ws = resolveWorkspaceDir(
    '/repo/TIKTOK_RADAR/whatsapp_bot',
    {},
    '/home/ubuntu',
    (p) => p === path.resolve('/repo/TIKTOK_RADAR/tools/ejecutar_todo.py')
  );
  assert.equal(ws, path.resolve('/repo/TIKTOK_RADAR'));

  const awsFallback = resolveWorkspaceDir(
    '/other/whatsapp_bot',
    {},
    '/home/ubuntu',
    (p) => p === '/home/ubuntu/TIKTOK-NEWS/tools/ejecutar_todo.py'
  );
  assert.equal(awsFallback, '/home/ubuntu/TIKTOK-NEWS');

  const chrome = resolveChromePath({}, (p) => p === '/usr/bin/chromium');
  assert.equal(chrome, '/usr/bin/chromium');
});

test('RecentConversationBuffer preserves rolling context and formats clean prompt', () => {
  const buf = new RecentConversationBuffer(3, 60);
  buf.addTurn('user', 'Mano puedes leer audios?');
  buf.addTurn('assistant', '🤖 *Antigravity AWS:* Sí, puedo transcribir notas de voz.');
  buf.addTurn('user', 'Sisi porfa');
  buf.addTurn('assistant', 'Listo jefe');
  assert.equal(buf.length, 3);
  const ctx = buf.formatContext();
  assert.equal(ctx.includes('Mano puedes leer audios?'), false);
  assert.equal(ctx.includes('Sisi porfa'), true);
  const prompt = buildAgyWhatsAppPrompt('Confirma apis', ctx);
  assert.equal(prompt.includes('MODO RESPUESTA ÁGIL WHATSAPP'), true);
  assert.equal(prompt.includes('Confirma apis'), true);
});

test('audio_transcriber normalizes WhatsApp opus mime types and fails over across active models', async () => {
  assert.equal(normalizeAudioMimeType('audio/ogg; codecs=opus'), 'audio/ogg');
  assert.equal(normalizeAudioMimeType(''), 'audio/ogg');
  assert.equal(DEFAULT_TRANSCRIPTION_MODELS.includes('gemini-3.5-flash-lite'), true);
  assert.equal(DEFAULT_TRANSCRIPTION_MODELS.includes('gemini-2.5-flash'), false);

  let calls = 0;
  const fakeFetch = async (url) => {
    calls += 1;
    if (calls === 1) {
      return { ok: false, status: 404, json: async () => ({ error: { message: 'Not found' } }) };
    }
    assert.equal(url.includes(DEFAULT_TRANSCRIPTION_MODELS[1]), true);
    return {
      ok: true,
      status: 200,
      json: async () => ({
        candidates: [{ content: { parts: [{ text: 'Hola mano dame estado del bot' }] } }],
      }),
    };
  };

  const out = await transcribeAudioBase64('ZmFrZQ==', 'audio/ogg; codecs=opus', '/tmp', {
    apiKey: 'test-key',
    fetchImpl: fakeFetch,
    enableLocalWhisper: false,
  });
  assert.equal(out, 'Hola mano dame estado del bot');
  assert.equal(calls, 2);
});

test('classifyWhatsAppIntent handles natural typos and never hijacks complementary requests mentioning ultimo video', () => {
  // Caso real 1: "ultimo video" dentro de crítica/solicitud de nueva versión complementaria NO debe disparar send_video
  const pompeiiMsg =
    'Manonouedes hacer el que segrega mas olanode eso video mano ya que fata la oritencion donde qued apompeya y debe explicarse como paso qu es en continete qued y que sabe de llo manoo pr que s ultimo video queñanzaste hy muy c poc contexto dile al motro que haga una nuev version compleementaria mano';
  const cPompeii = classifyWhatsAppIntent(pompeiiMsg);
  assert.notEqual(cPompeii.intent, 'send_video');
  assert.equal(cPompeii.intent, 'nlu_candidate');

  // Caso real 2: "Anda genrabdo otro mano" y "Okey anda genrando otro mienrras subo ese..." arrancan 1 vídeo autónomo directo
  const cAnother1 = classifyWhatsAppIntent('Anda genrabdo otro mano');
  assert.equal(cAnother1.intent, 'generate');
  assert.deepEqual(cAnother1.command.args, ['tools/ejecutar_todo.py', '--genre', 'AUTO']);

  const cAnother2 = classifyWhatsAppIntent('Okey anda genrando otro mienrras subo ese que acabas de enviar');
  assert.equal(cAnother2.intent, 'generate');
  assert.deepEqual(cAnother2.command.args, ['tools/ejecutar_todo.py', '--genre', 'AUTO']);

  // !generar simple lanza 1 vídeo AUTO (no 4 en serie), mientras !generar todos lanza --all
  assert.deepEqual(parseGenerateCommand('!generar').args, ['tools/ejecutar_todo.py', '--genre', 'AUTO']);
  assert.deepEqual(parseGenerateCommand('!generar todos').args, ['tools/ejecutar_todo.py', '--all']);

  // Caso real 3: Cancelación natural urgente con typos
  assert.equal(classifyWhatsAppIntent('Manoo cancrl manooo').intent, 'stop');
  assert.equal(classifyWhatsAppIntent('Mano cancela lo quenñpnque estes ahciendo manoo').intent, 'stop');

  // Caso real 4: Progreso en vivo con typos
  assert.equal(classifyWhatsAppIntent('Mano cuantonfalta para que termine manoo?').intent, 'project_condition');

  // Caso real 5: Envío legítimo del último vídeo
  assert.equal(classifyWhatsAppIntent('pasame el ultimo video mano').intent, 'send_video');
  assert.equal(classifyWhatsAppIntent('!video').intent, 'send_video');

  // Chiste no dispara producción de vídeo
  assert.notEqual(classifyWhatsAppIntent('Chucha xd gnerame un chiste XDD').intent, 'generate');
});

test('resolveNaturalIntentWithGemini extracts complementary topic and editorial notes cleanly', async () => {
  const fakeFetch = async () => ({
    ok: true,
    status: 200,
    json: async () => ({
      candidates: [
        {
          content: {
            parts: [
              {
                text: JSON.stringify({
                  intent: 'generate_topic',
                  topic: '¿Dónde quedaba Pompeya en Europa y cómo ocurrió paso a paso su destrucción por el Vesubio?',
                  editorial_notes: 'Explicar en qué continente y país (Italia, Europa) quedaba Pompeya, dar contexto previo y explicar paso a paso cómo ocurrió.',
                  pillar: 'E2',
                  direct_reply: '',
                }),
              },
            ],
          },
        },
      ],
    }),
  });

  const nlu = await resolveNaturalIntentWithGemini(
    'dile al motro que haga una nuev version compleementaria mano donde qued apompeya',
    '',
    '/tmp',
    { apiKey: 'fake-key', fetchImpl: fakeFetch }
  );
  assert.equal(nlu.intent, 'generate_topic');
  assert.equal(nlu.pillar, 'E2');
  const cmd = parseGenerateCommand('', {
    topic: nlu.topic,
    editorialNotes: nlu.editorialNotes,
    pillar: nlu.pillar,
  });
  assert.deepEqual(cmd.args, [
    'tools/ejecutar_todo.py',
    '--genre',
    'E2',
    '--topic',
    '¿Dónde quedaba Pompeya en Europa y cómo ocurrió paso a paso su destrucción por el Vesubio?',
    '--editorial-notes',
    'Explicar en qué continente y país (Italia, Europa) quedaba Pompeya, dar contexto previo y explicar paso a paso cómo ocurrió.',
  ]);
});

test('recupera el documento saliente por su huella y acuse en el chat consultado', () => {
  const sent = {fromMe: true, type: 'document', id: {id: 'abc'}, rawData: {filehash: 'hash'}, timestamp: 20, ack: 3};
  const rejected = [undefined, {...sent, type: 'image'}, {...sent, ack: 0}, {...sent, ack: -1},
    {...sent, fromMe: false}, {...sent, timestamp: 10}, {...sent, rawData: {filehash: 'otra'}}];
  assert.equal(findSentDocument(rejected, 'hash', 20), undefined);
  assert.equal(findSentDocument([...rejected, sent], 'hash', 20), sent);
});

test('POST /send-delivery envía los bytes revisados y reanuda los dos adjuntos tras perder la respuesta HTTP', async t => {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'radar-bot-http-'));
  t.after(() => fs.rmSync(home, {recursive:true, force:true}));
  const masterPath = path.join(home,'NOTICIERO_FINAL_62S.mp4');
  const coverPath = path.join(home,'PORTADA_TIKTOK_916.jpg');
  const master = Buffer.from('vídeo aprobado');
  const cover = Buffer.from('miniatura aprobada');
  const sha = bytes => createHash('sha256').update(bytes).digest('hex');
  fs.writeFileSync(masterPath,master);
  fs.writeFileSync(coverPath,cover);
  fs.writeFileSync(path.join(home,'QC_AUDIT_REPORT.json'),JSON.stringify({
    verdict:'PASS',score:100,sha256_master:sha(master),sha256_portada:sha(cover),
  }));
  fs.writeFileSync(path.join(home, 'metadata.json'), JSON.stringify({beats:[{shot_id:'SH01'}]}));
  fs.writeFileSync(path.join(home, 'REVISION_VISUAL.json'), JSON.stringify({
    modalidad:'noticia', firma_editorial:'revision', planos:[{id:'SH01',visible:true}],
    portada_legible:true, recomendacion:'conservar', repeticiones:[],
    sha256_master:sha(master), sha256_portada:sha(cover),
  }));
  fs.writeFileSync(path.join(home,'.whatsapp_owner.json'),JSON.stringify({ownerWid:'propietario'}));

  const routes = new Map();
  const sent = [];
  let pendingDocument = false;
  let ready;
  class Client {
    info = {wid:{user:'bot',_serialized:'bot'}};
    on(event, callback) { if (event === 'ready') ready = callback; }
    async sendMessage(target, media) {
      const bytes = Buffer.from(media.data,'base64');
      const image = media.mimetype === 'image/jpeg';
      assert.deepEqual(bytes, image ? cover : master);
      if (image) {
        // El envío del MP4 comienza después de este cambio del archivo en disco.
        fs.writeFileSync(masterPath,'sustituido');
      }
      const id = String(sent.length + 1);
      const message = {fromMe:true, type:image ? 'image' : 'document', ack:image || pendingDocument ? 0 : 1, timestamp:Date.now()/1000,
        id:Object.freeze({fromMe:true,remote:target,id,$1:0}), rawData:{filehash:createHash('sha256').update(bytes).digest('base64')}};
      sent.push(message);
      return message;
    }
    async getMessageById(id) {
      const message = sent.find(m => id === `true_${m.id.remote}_${m.id.id}`);
      if (message?.type === 'image') message.ack = 1;
      return message;
    }
  }
  class MessageMedia {
    constructor(mimetype, data) { this.mimetype = mimetype; this.data = data; }
  }
  const app = {get(){},post(route,handler){routes.set(route,handler);},use(){},listen(){}};
  const express = Object.assign(() => app, {json(){}});
  const source = require.resolve('../whatsapp_bot/bot.js');
  const localRequire = require('node:module').createRequire(source);
  const overrides = {express, 'whatsapp-web.js':{Client, MessageMedia, LocalAuth:class {},
    Chat:class {async fetchMessages(){return sent;}}}, os:{...os,homedir:() => home}, 'qrcode-terminal':{}};
  require('node:vm').runInNewContext(fs.readFileSync(source,'utf8'),{
    require: id => overrides[id] || localRequire(id), __dirname:path.dirname(source), Buffer,
    process:{env:{},on(){}}, console:{log(){},warn(){},error(){}}, setInterval(){}, setTimeout(callback){callback();},
  });
  ready();
  async function request() {
    let result;
    await routes.get('/send-delivery')({body:{deliveryDir:home}},
      {status(){return this;}, json(value){result=value;}});
    return result;
  }
  const first = await request();
  assert.equal(first.success,true);
  assert.equal(first.sha256_portada,sha(cover));
  assert.equal(first.sha256_master,sha(master));
  assert.deepEqual(sent.map(m => m.type), ['image','document']);
  assert.ok((await request()).error);
  fs.writeFileSync(masterPath,master);
  // Simular que se perdió la respuesta del bot y los mensajes ya salieron del historial reciente.
  sent.length = 0;
  assert.equal((await request()).messageId,first.messageId);
  assert.equal(sent.length,0);
  fs.unlinkSync(coverPath);
  assert.ok((await request()).error);
  let missing;
  await routes.get('/send')({body:{mediaPath:coverPath, message:'portada'}},
    {status(){return this;},json(value){missing=value;}});
  assert.ok(missing.error);
  fs.writeFileSync(coverPath,'otra portada');
  assert.ok((await request()).error);
  assert.equal(sent.length,0);
  // Un recibo antiguo acredita el MP4 aunque el chat ya no lo devuelva.
  fs.writeFileSync(coverPath,cover);
  sent.length = 0;
  fs.unlinkSync(path.join(home,'WHATSAPP_PORTADA_RECIBO.json'));
  fs.writeFileSync(path.join(home,'WHATSAPP_RECIBO.json'),JSON.stringify({
    sha256_master:sha(master), messageId:'documento-historico', ack:2,
  }));
  const recovered = await request();
  assert.equal(recovered.messageId,'documento-historico');
  assert.equal(recovered.sha256_portada,sha(cover));
  assert.deepEqual(sent.map(m => m.type), ['image']);
  // Si WhatsApp devuelve un ID sin acuse, una segunda petición consulta ese mismo documento.
  fs.writeFileSync(masterPath,master);
  fs.unlinkSync(path.join(home,'WHATSAPP_RECIBO.json'));
  pendingDocument = true;
  assert.ok((await request()).error);
  assert.deepEqual(sent.map(m => m.type), ['image','document']);
  assert.ok((await request()).error);
  assert.equal(sent.length,2);
  sent[1].ack = 1;
  assert.equal((await request()).messageId,sent[1].id.id);
  assert.equal(sent.length,2);
});

test('deliverReviewedCover recupera la portada desde recentCover cuando WhatsApp (@lid) devuelve undefined en sendMessage', async t => {
  const deliveryDir = fs.mkdtempSync(path.join(os.tmpdir(), 'radar-lid-cover-'));
  t.after(() => fs.rmSync(deliveryDir, { recursive: true, force: true }));
  const chatHistory = [];
  let coverSends = 0;
  const coverHash = createHash('sha256').update('portada-bytes').digest('hex');
  const coverTitleTag = require('../whatsapp_bot/bot_helpers').deliveryReference('master-sha', coverHash);

  const receipt = await deliverReviewedCover({
    deliveryDir,
    targetWid: '26014734409817@lid',
    masterHash: 'master-sha',
    coverHash,
    reuseSent: true,
    sendCover: async () => {
      coverSends++;
      chatHistory.push({
        fromMe: true,
        type: 'image',
        ack: 1,
        timestamp: Math.floor(Date.now() / 1000),
        body: `🖼️ *PORTADA OFICIAL 9:16*\n${coverTitleTag}`,
        id: { fromMe: true, remote: '26014734409817@lid', id: 'LID_IMG_99' },
        // WhatsApp recomprime imágenes JPEG, por lo que filehash difiere del original
        rawData: { filehash: 'hash-recomprimido-por-whatsapp' },
      });
      return undefined; // Comportamiento real observado en @lid
    },
    lookup: async () => null,
    recentCover: async (since = 0) => findSentCover(chatHistory, 'base64-original', since, coverTitleTag),
  });

  assert.equal(coverSends, 1);
  assert.equal(receipt.portada_messageId, 'LID_IMG_99');
  assert.equal(receipt.portada_ack, 1);
});

test('clasificador y extractor manejan pedidos multi-video, porcentaje/avance con typos y bloquean secuestro a server_status', () => {
  // Mensajes reales del log de producción
  const multiReq = classifyWhatsAppIntent('Mako mandem los dos ultimos video genrafos');
  assert.equal(multiReq.intent, 'send_video');
  assert.equal(multiReq.count, 2);

  const followUpVid = classifyWhatsAppIntent('Oket manonpero el video?');
  assert.equal(followUpVid.intent, 'send_video');
  assert.equal(followUpVid.count, 1);

  assert.deepEqual(classifyWhatsAppIntent('!video 3'), { intent: 'send_video', count: 3 });
  assert.equal(extractRequestedVideoCount('pasame los 2 ultimos videos'), 2);

  // Preguntas de progreso/ETA con typos reales NUNCA deben caer en server_status
  assert.equal(
    classifyWhatsAppIntent('Mano una dud el umtimo video mandado a gerar se sguligue generandom').intent,
    'project_condition'
  );
  assert.equal(
    classifyWhatsAppIntent('Mano quiero saber cubto tiempo falta para que temrine de renderizar').intent,
    'project_condition'
  );
  assert.equal(
    classifyWhatsAppIntent('Te esotoy preguntado en porcentaje del avanze y lo unico que me constestas es estado del servidor aws').intent,
    'project_condition'
  );
  assert.equal(
    classifyWhatsAppIntent('Mano por que esooss erroed manoo').intent,
    'failure_report'
  );
});

test('loadEnvVarsFromFiles extrae variables con prefijo export de .api_keys.env', t => {
  const fakeHome = fs.mkdtempSync(path.join(os.tmpdir(), 'radar-env-home-'));
  t.after(() => fs.rmSync(fakeHome, { recursive: true, force: true }));
  fs.writeFileSync(
    path.join(fakeHome, '.api_keys.env'),
    'export GEMINI_API_KEY="clave-secreta-123"\nexport EPIDEMIC_SOUND=ep-token-456\n'
  );
  const vars = loadEnvVarsFromFiles('/no-existe', fakeHome);
  assert.equal(vars.GEMINI_API_KEY, 'clave-secreta-123');
  assert.equal(vars.EPIDEMIC_SOUND, 'ep-token-456');
});

test('dos ediciones del mismo titular solo recuperan sus propios adjuntos', () => {
  const {deliveryReference} = require('../whatsapp_bot/bot_helpers');
  const old = deliveryReference('master-v1', 'cover-v1');
  const current = deliveryReference('master-v2', 'cover-v2');
  const common = {fromMe:true, ack:2, timestamp:50, id:{fromMe:true, remote:'destino', id:'anterior'}};
  const cover = {...common, type:'image', body:'Titular idéntico\n' + old, rawData:{filehash:'jpeg-recomprimido'}};
  const doc = {...common, type:'document', body:'Titular idéntico\n' + old};
  assert.equal(findSentCover([cover], 'v2', 0, current), undefined);
  assert.equal(findSentDocument([doc], 'v2', 0, current), undefined);
  assert.equal(findSentDocument([{...doc,body:current,rawData:{filehash:'v1'}}], 'v2', 0, current), undefined);
  assert.equal(findSentCover([{...cover,body:current}], 'v2', 0, current)?.id.id, 'anterior');
  assert.equal(findSentDocument([doc], 'v2', 0, '', 'true_destino_anterior'), doc);
});

test('los pedidos persisten al reiniciar el bot y se eliminan solo los pendientes', t => {
  const {ProductionQueue} = require('../whatsapp_bot/production_queue');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(),'radar-cola-'));
  t.after(() => fs.rmSync(dir, {recursive:true,force:true}));
  const queue = new ProductionQueue(dir);
  const first = queue.add({args:['tools/ejecutar_todo.py','--genre','SLOT_1']});
  const second = queue.add({args:['tools/ejecutar_todo.py','--genre','SLOT_2']});
  const restarted = new ProductionQueue(dir);
  assert.deepEqual(restarted.pending(), [first + '.json', second + '.json']);
  fs.renameSync(path.join(queue.dir,first+'.json'),path.join(queue.dir,first+'.en-curso'));
  assert.equal(restarted.clear(), 1);
  assert.equal(fs.existsSync(path.join(queue.dir,first+'.en-curso')),true);
  const batch = parseGenerateCommand('!generar 2 vídeos sobre el agua',{editorialNotes:'una maqueta'});
  assert.deepEqual(batch.args.slice(1), ['--topic','el agua','--count','2','--editorial-notes','una maqueta']);
});

test('el bot consulta el turno incluso desde una ruta de trabajo larga', async t => {
  const {controlTurn} = require('../whatsapp_bot/production_queue');
  const net = require('node:net');
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'radar-turno-'));
  const directory = path.join(temp, 'registro'.repeat(16));
  fs.mkdirSync(directory);
  const fd = fs.openSync(directory, 'r');
  const server = net.createServer(socket => socket.once('data', command => {
    socket.end(command.toString() === 'estado\n' ? 'activo\n' : 'error\n');
  }));
  t.after(async () => {
    await new Promise(resolve => server.close(resolve));
    fs.closeSync(fd);
    fs.rmSync(temp, {recursive: true, force: true});
  });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen('/proc/self/fd/' + fd + '/turno.sock', resolve);
  });
  assert.equal(await controlTurn(directory, 'estado'), 'activo');
  assert.equal(await controlTurn(path.join(directory, 'vacio'), 'estado'), '');
});

test('el alta exige las credenciales configuradas y conserva al titular persistido', () => {
  const sender = '111111@c.us';
  const botWid = '999999@c.us';
  function authorize(senderWid, ownerWid, env, body = '!generar') {
    return authorizeMessage({msg:{fromMe:false}, senderWid, ownerWid, env, body, botWid});
  }
  const both = {WA_ADMIN_PIN: '4821', WHATSAPP_OWNER_PHONE: '+111111'};
  for (const result of [
    authorize(sender, null, {}), authorize(sender, null, {WA_ADMIN_PIN:'4821'}),
    authorize(sender, null, both), authorize(sender, null, both, '!admin 0000'),
    authorize('111111@lid', null, both, '!admin 4821'), authorize('222222@c.us', null, both, '!admin 4821'),
  ]) assert.deepEqual([result.allowed, result.bindOwner], [false, false]);
  assert.equal(authorize(sender, null, both, '!admin 4821').bindOwner, true);
  const known = authorize(sender, sender, both);
  assert.deepEqual([known.allowed, known.bindOwner], [true, false]);
});

test('la réplica solo permite entregas pendientes del titular al vincular la cuenta prevista', async t => {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'radar-replica-'));
  t.after(() => fs.rmSync(home, {recursive:true, force:true}));
  fs.writeFileSync(path.join(home,'.whatsapp_owner.json'),
    JSON.stringify({ownerWid:'111111@lid', botNumber:'222222'}));
  const routes = new Map(), events = new Map(), workers = [];
  let client;
  class Client {
    constructor() {client = this;}
    on(name, callback) {events.set(name,callback);}
  }
  function spawn(command, args) {
    const worker = new EventEmitter();
    workers.push({command, args:[...args], worker});
    return worker;
  }
  const route = (name, handler) => routes.set(name, handler);
  const express = Object.assign(() => ({get:route,post:route,use(){},listen(){}}), {json(){}});
  const overrides = {express, 'whatsapp-web.js':{Client, LocalAuth:class {}}, os:{...os, homedir:()=>home},
    'qrcode-terminal':{}, child_process:{spawn},
    './bot_helpers':{...require('../whatsapp_bot/bot_helpers'), resolveWorkspaceDir:()=>home}};
  const source = require.resolve('../whatsapp_bot/bot.js');
  const localRequire = require('node:module').createRequire(source);
  require('node:vm').runInNewContext(fs.readFileSync(source,'utf8'),{
    require: id => overrides[id] || localRequire(id), __dirname:path.dirname(source), Buffer,
    process:{env:{WA_DELIVERY_ONLY:'1'},on(){}},
    console:{log(){},warn(){},error(){}}, setInterval(){},
  });
  async function call(name, body = {}) {
    let code = 200, data;
    await routes.get(name)({body}, {status(n){code = n; return this;}, json(value){data = value;}});
    return {code, data};
  }
  client.info = {wid:{_serialized:'333333@c.us',user:'333333'}};
  await events.get('ready')();
  assert.equal((await call('/status')).data.ready, false);
  assert.equal((await call('/send-delivery')).code, 503);
  assert.equal(workers.length,0);
  client.info = {wid:{_serialized:'222222@c.us',user:'222222'}};
  await events.get('ready')();
  await events.get('ready')();
  await events.get('message_create')({from:'111111@lid',body:'!generar',id:{_serialized:'pedido'}});
  const status = (await call('/status')).data;
  assert.equal(status.ready,true);
  assert.equal(status.unreadRecovery,'disabled');
  assert.equal(status.owner,undefined);
  assert.equal(workers.length,1);
  assert.deepEqual(workers[0].args,['tools/whatsapp_monitor.py','--solo-pendientes']);
  assert.equal((await call('/send', {message:'hola'})).code,403);
  const deliveryDir = path.join(home,'entregas','local');
  fs.mkdirSync(deliveryDir, {recursive:true});
  assert.equal((await call('/send-delivery',{deliveryDir})).code,403);
  fs.writeFileSync(path.join(deliveryDir,'WHATSAPP_PENDIENTE'),'{}');
  assert.equal((await call('/send-delivery',{deliveryDir,phone:'444444'})).code,403);
  assert.equal((await call('/send-delivery',{deliveryDir,expectedOwner:'444444@lid'})).code,409);
  assert.equal((await call('/send-delivery',{deliveryDir})).code,500); // Sin revisión
  assert.equal((await call('/send-delivery',{deliveryDir:home})).code,403);
});

test('ready espera los pedidos en orden y los recupera tras una caída sin duplicar la llegada en directo', async t => {
  const {ProductionQueue} = require('../whatsapp_bot/production_queue');
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'radar-mensajes-'));
  t.after(() => fs.rmSync(home, {recursive:true, force:true}));
  const queue = new ProductionQueue(home);
  const owner = '111111@c.us';
  const source = require.resolve('../whatsapp_bot/bot.js');
  const localRequire = require('node:module').createRequire(source);
  const rows = Array.from({length:7}, (_, i) => ({
    from:owner, id:{_serialized:'mensaje' + (i+1)}, body:'!generar tema: episodio ' + (i+1),
    async reply(_text, _id, options) { assert.equal(options.sendSeen,false); },
  }));
  let seen = 0;
  const chat = {isGroup:false, unreadCount:7, id:{_serialized:owner}, lastMessage:rows.at(-1),
    async fetchMessages({limit}) {return rows.slice(-limit);}, async sendSeen(){seen++;}};
  fs.writeFileSync(path.join(home,'.whatsapp_owner.json'),JSON.stringify({ownerWid:owner}));
  const errors = [];
  function connect(fail) {
    const events = new Map();
    class Client {
      info = {wid:{_serialized:'222222@c.us',user:'222222'}};
      on(name, fn){events.set(name, fn);}
      async getChatById(id){assert.equal(id, owner); return chat;}
      async getChats(){throw new Error('No consultar grupos ajenos al pedido');}
    }
    class Queue extends ProductionQueue {
      add(job, id) {
        if (fail && id === 'mensaje4') throw new Error('disco');
        return super.add(job, id);
      }
    }
    const express = Object.assign(() => ({get(){},post(){},use(){},listen(){}}), {json(){}});
    const overrides = {express, 'whatsapp-web.js':{Client, LocalAuth:class {}}, os:{...os, homedir:()=>home},
      'qrcode-terminal':{}, './production_queue':{ProductionQueue:Queue, stateDirectory:()=>home, controlTurn:async()=>''}};
    require('node:vm').runInNewContext(fs.readFileSync(source,'utf8'),{
      require: id => overrides[id] || localRequire(id), __dirname:path.dirname(source), Buffer,
      process:{env:{},on(){}}, console:{log(){},warn(...args){errors.push(args.join(' '));},error(){}}, setInterval(){},
    });
    return events;
  }
  await connect(true).get('ready')();
  assert.equal(queue.length,3);
  assert.equal(seen,0);
  assert.ok(errors.some(error => error.includes('mensaje4')));
  const events = connect(false);
  const ready = events.get('ready')();
  await Promise.all([ready, events.get('message_create')(rows[4])]);
  const saved = queue.pending().map(f => JSON.parse(fs.readFileSync(path.join(queue.dir,f))));
  assert.deepEqual(saved.map(x => x.messageId), rows.map(m=>m.id._serialized));
  assert.equal(seen,1);
});

test('!fallas identifica estado desconocido, resultado fechado, mantenimiento y bloqueo', t => {
  const {getFailureReport} = require('../whatsapp_bot/bot_helpers');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(),'radar-fallas-'));
  t.after(() => fs.rmSync(dir, {recursive:true, force:true}));
  const stateFile = path.join(dir,'estado');
  const log = path.join(dir,'log');
  for (const value of [null, '', '{']) {
    if (value !== null) fs.writeFileSync(stateFile,value);
    assert.match(getFailureReport(stateFile,log), /Estado desconocido/);
  }
  fs.writeFileSync(log,'ERROR en el turno anterior');
  fs.writeFileSync(stateFile, JSON.stringify({state:'idle', phase:'Esperando el primer vídeo'}));
  const idle = getFailureReport(stateFile, log);
  assert.match(idle, /En espera/);
  assert.match(idle, /Esperando el primer vídeo/);
  assert.doesNotMatch(idle, /Estado desconocido|fecha desconocida|ERROR en el turno anterior/);
  for (const [state, label] of Object.entries({completed:'Turno completado', cancelled:'Cancelado',
      running:'Turno en curso', blocked_qc:'Bloqueado por calidad', failed:'Fallo de producción'})) {
    fs.writeFileSync(stateFile,JSON.stringify({state, updated_at:'2026-12-11T10:00Z', last_error:'sin portada',
      delivery_dir:'/tmp/pelton', maintenance_warning:'rotación pendiente'}));
    const report = getFailureReport(stateFile,log);
    for (const part of [label, '2026-12-11', 'pelton', 'rotación pendiente']) assert.ok(report.includes(part));
    assert.doesNotMatch(report, /100% OPERATIVO|ERROR en el turno anterior/);
  }
});

test('Whisper espera en segundo plano, limita concurrencia y limpia el audio temporal', async () => {
  const paths = [];
  let started, release;
  const active = new Promise(resolve => {started = resolve;});
  const gate = new Promise(resolve => {release = resolve;});
  const options = {apiKey:'', runLocal:async (_cmd,args,opts) => {
    assert.equal(opts.timeout,25000);
    paths.push(args.at(-1));
    assert.equal(fs.existsSync(args.at(-1)),true);
    started();
    await gate;
    return {stdout:'!generar'};
  }};
  const first = transcribeAudioBase64('YQ==','audio/ogg','/',options);
  const second = transcribeAudioBase64('YQ==','audio/ogg','/',options);
  await active;
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(paths.length,1);
  release();
  assert.deepEqual(await Promise.all([first,second]),['!generar','!generar']);
  for (const output of [new Error('ETIMEDOUT'), new Error('código 1'), '']) {
    await assert.rejects(transcribeAudioBase64('YQ==','audio/wav','/',{apiKey:'',runLocal:async (_c,args) => {
      paths.push(args.at(-1)); if (output instanceof Error) throw output; return {stdout:output};
    }}));
  }
  const remote = await transcribeAudioBase64('YQ==','audio/wav','/',{...options,apiKey:'prueba',
    fetchImpl:async()=>({ok:true,json:async()=>({candidates:[{content:{parts:[{text:'remoto'}]}}]})})});
  assert.equal(remote,'remoto');
  assert.equal(paths.length,5);
  for (const file of paths) assert.equal(fs.existsSync(path.dirname(file)),false);
});

test('recupera sólo el chat directo del titular cuando falla la ficha de WhatsApp', async () => {
  const {getOwnerChat, recoverUnread} = require('../whatsapp_bot/bot_helpers');
  const owner = '12345@lid';
  const rows = ['primero', 'segundo', 'nuevo'].map(id => ({id:{_serialized:id}, fromMe:false}));
  const raw = {id:{_serialized:owner}, unreadCount:2, lastReceivedKey:rows[1].id};
  const client = {
    async getChatById() {throw new Error('r');},
    pupPage:{async evaluate(fn, id) {
      assert.equal(id, owner);
      const getChat = async (wid, options) => {
        assert.equal(wid, owner);
        assert.equal(options.getAsModel, false);
        return raw;
      };
      return require('node:vm').runInNewContext('(' + fn + ')(id)', {window:{WWebJS:{getChat}}, id});
    }},
  };
  class Chat {
    constructor(client, data) {Object.assign(this, data);}
    async fetchMessages({limit}) {return rows.slice(-limit);}
    async sendSeen() {assert.fail('El mensaje nuevo debe seguir pendiente');}
  }
  const saved = [];
  const chat = await getOwnerChat(client, owner, Chat);
  await recoverUnread(chat, async msg => saved.push(msg.id._serialized));
  assert.deepEqual(saved, ['primero', 'segundo']);
  raw.id = {_serialized:'22222@lid'};
  await assert.rejects(getOwnerChat(client, owner, Chat), /titular registrado/);
  await assert.rejects(getOwnerChat(client, '12345@g.us', Chat), /chat directo/);
});

test('readApprovedDelivery certifica cortometrajes mudos CORTOMETRAJE_FINAL.mp4 y bloquea voz o repeticiones', t => {
  const {readApprovedDelivery} = require('../whatsapp_bot/bot_helpers');
  const {createHash} = require('node:crypto');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'corto-delivery-'));
  t.after(() => fs.rmSync(dir, {recursive: true, force: true}));

  const mp4Bytes = Buffer.from('mp4-cortometraje-mudo-verificado');
  const jpgBytes = Buffer.from('jpg-portada-cortometraje-916');
  const shaMaster = createHash('sha256').update(mp4Bytes).digest('hex');
  const shaCover = createHash('sha256').update(jpgBytes).digest('hex');

  fs.writeFileSync(path.join(dir, 'CORTOMETRAJE_FINAL.mp4'), mp4Bytes);
  fs.writeFileSync(path.join(dir, 'PORTADA_TIKTOK_916.jpg'), jpgBytes);

  const meta = {
    project: 'CORTOMETRAJE_CINEMATICO',
    title: 'La Sombra de las Horas',
    beats: [{shot_id: 'SH01', start_sec: 0, duration_sec: 5}, {shot_id: 'SH02', start_sec: 5, duration_sec: 5}],
  };
  const qc = {
    verdict: 'PASS',
    score: 100,
    critical_failures: 0,
    errors: [],
    voice_present: false,
    subtitles_burned: false,
    continuous_music: true,
    sha256_master: shaMaster,
    sha256_portada: shaCover,
  };
  const review = {
    modalidad: 'cortometraje_musical',
    recomendacion: 'conservar',
    portada_legible: true,
    escenario_reconocible: true,
    voz_ausente: true,
    sha256_master: shaMaster,
    sha256_portada: shaCover,
    repeticiones: [],
    planos: [
      {id: 'SH01', visible: true, lugar_visible: true, detalle_lugar: 'Pasarela exterior de basalto'},
      {id: 'SH02', visible: true, lugar_visible: true, detalle_lugar: 'Cámara del teseracto luminoso'},
    ],
  };

  fs.writeFileSync(path.join(dir, 'metadata.json'), JSON.stringify(meta));
  fs.writeFileSync(path.join(dir, 'QC_AUDIT_REPORT.json'), JSON.stringify(qc));
  fs.writeFileSync(path.join(dir, 'REVISION_VISUAL.json'), JSON.stringify(review));

  const approved = readApprovedDelivery(dir);
  assert.ok(approved);
  assert.equal(approved.masterFilename, 'CORTOMETRAJE_FINAL.mp4');
  assert.equal(approved.masterHash, shaMaster);

  fs.writeFileSync(path.join(dir, 'QC_AUDIT_REPORT.json'), JSON.stringify({...qc, voice_present: true}));
  assert.equal(readApprovedDelivery(dir), null);

  fs.writeFileSync(path.join(dir, 'QC_AUDIT_REPORT.json'), JSON.stringify(qc));
  fs.writeFileSync(path.join(dir, 'REVISION_VISUAL.json'), JSON.stringify({...review, repeticiones: ['SH01 y SH02']}));
  assert.equal(readApprovedDelivery(dir), null);
});
