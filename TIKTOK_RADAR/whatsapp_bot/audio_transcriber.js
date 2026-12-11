const fs = require('fs');
const path = require('path');
const os = require('os');
const { execFile } = require('child_process');
const { promisify } = require('node:util');
const runPython = promisify(execFile);
let localTail = Promise.resolve();

const DEFAULT_TRANSCRIPTION_MODELS = [
  'gemini-3.5-flash-lite',
  'gemini-3.1-flash-lite',
  'gemini-3-flash-preview',
];

function loadEnvVarsFromFiles(workspaceDir, homeDir = os.homedir()) {
  const loaded = {};
  const candidates = [
    path.join(homeDir, '.api_keys.env'),
    path.join(homeDir, 'TIKTOK-NEWS', '.env'),
    path.join(workspaceDir || process.cwd(), '.env'),
  ];
  for (const filePath of candidates) {
    try {
      if (!fs.existsSync(filePath)) continue;
      const lines = fs.readFileSync(filePath, 'utf8').split(/\r?\n/);
      for (const rawLine of lines) {
        let line = rawLine.trim();
        if (!line || line.startsWith('#')) continue;
        if (line.startsWith('export ')) line = line.slice(7).trim();
        const eqIdx = line.indexOf('=');
        if (eqIdx <= 0) continue;
        const key = line.slice(0, eqIdx).trim();
        const val = line.slice(eqIdx + 1).trim().replace(/^["']|["']$/g, '');
        if (key && val) loaded[key] = val;
      }
    } catch (e) {}
  }
  return loaded;
}

function loadGeminiApiKey(workspaceDir, env = process.env, homeDir = os.homedir()) {
  if (env.GEMINI_API_KEY && env.GEMINI_API_KEY.trim()) {
    return env.GEMINI_API_KEY.trim();
  }
  const loaded = loadEnvVarsFromFiles(workspaceDir, homeDir);
  return (loaded.GEMINI_API_KEY || '').trim();
}

function normalizeAudioMimeType(rawMime) {
  const base = String(rawMime || 'audio/ogg').split(';')[0].trim().toLowerCase();
  if (!base || !base.startsWith('audio/')) return 'audio/ogg';
  return base;
}

async function tryWhisperLocalFallback(base64Data, mimeType, run = runPython) {
  const ext = mimeType.includes('mp4')
    ? '.m4a'
    : mimeType.includes('mpeg')
    ? '.mp3'
    : mimeType.includes('wav')
    ? '.wav'
    : '.ogg';
  const directory = await fs.promises.mkdtemp(path.join(os.tmpdir(), 'radar-voz-'));
  const tmpFile = path.join(directory, 'nota' + ext);
  try {
    await fs.promises.writeFile(tmpFile, Buffer.from(base64Data, 'base64'), {mode: 0o600});
    const pyScript = [
      'import subprocess, sys, numpy as np',
      'from faster_whisper import WhisperModel',
      'pcm = subprocess.check_output(["ffmpeg", "-v", "error", "-i", sys.argv[1], "-ac", "1", "-ar", "16000", "-f", "s16le", "-"])',
      'arr = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0',
      'm = WhisperModel("base", device="cpu", compute_type="int8")',
      'segs, _ = m.transcribe(arr, language="es")',
      'print(" ".join(s.text.strip() for s in segs if s.text.strip()).strip())',
    ].join('; ');
    const {stdout} = await run('python3', ['-c', pyScript, tmpFile], {
      encoding: 'utf8', timeout: 25000, killSignal: 'SIGKILL',
    });
    return stdout.trim();
  } finally {
    await fs.promises.rm(directory, {recursive: true, force: true});
  }
}

async function transcribeAudioBase64(
  base64Data,
  rawMimeType,
  workspaceDir,
  options = {}
) {
  if (!base64Data) {
    throw new Error('Audio vacío o no descargable.');
  }

  const mimeType = normalizeAudioMimeType(rawMimeType);
  const fetchImpl = options.fetchImpl || global.fetch;
  const models = options.models || DEFAULT_TRANSCRIPTION_MODELS;
  const timeoutMs = Number(options.timeoutMs || 18000);
  const apiKey =
    options.apiKey !== undefined
      ? String(options.apiKey || '').trim()
      : loadGeminiApiKey(workspaceDir);

  let lastError = null;

  if (apiKey && typeof fetchImpl === 'function') {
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
            contents: [
              {
                parts: [
                  {
                    text: 'Transcribe con precisión en español esta nota de voz de WhatsApp. Devuelve únicamente el texto hablado limpio, sin comillas, sin prefijos ni explicaciones.',
                  },
                  {
                    inlineData: {
                      mimeType,
                      data: base64Data,
                    },
                  },
                ],
              },
            ],
            generationConfig: {
              temperature: 0.1,
            },
          }),
        });

        const payload = await resp.json().catch(() => ({}));
        if (!resp.ok) {
          const msg = payload?.error?.message || `HTTP ${resp.status}`;
          throw new Error(`${model}: ${msg}`);
        }
        const text = (payload?.candidates?.[0]?.content?.parts || [])
          .map((p) => p.text || '')
          .join(' ')
          .trim();
        if (text) {
          return text;
        }
        throw new Error(`${model}: respuesta vacía`);
      } catch (err) {
        lastError = err;
      } finally {
        clearTimeout(timer);
      }
    }
  } else if (!apiKey) {
    lastError = new Error('GEMINI_API_KEY no configurada en el servidor.');
  }

  if (options.enableLocalWhisper !== false) {
    const task = localTail.then(() => tryWhisperLocalFallback(base64Data, mimeType, options.runLocal));
    localTail = task.catch(() => {});
    const localText = await task;
    if (localText) {
      return localText;
    }
  }

  throw lastError || new Error('No se pudo transcribir el audio.');
}

module.exports = {
  DEFAULT_TRANSCRIPTION_MODELS,
  loadEnvVarsFromFiles,
  loadGeminiApiKey,
  normalizeAudioMimeType,
  transcribeAudioBase64,
};
