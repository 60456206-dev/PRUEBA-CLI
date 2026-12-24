#!/usr/bin/env node
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { bundle } from "@remotion/bundler";
import {
  openBrowser,
  renderMedia,
  renderStill,
  selectComposition,
} from "@remotion/renderer";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const SRC_DIR = path.join(__dirname, "src");
const PUBLIC_DIR = path.join(__dirname, "public");
const BUNDLE_ROOT = path.join(__dirname, ".remotion_bundle");
const BUNDLE_OUT = path.join(BUNDLE_ROOT, "bundle");
const MANIFEST_PATH = path.join(BUNDLE_ROOT, "manifest.json");
const LOCAL_MEDIA_PREFIX = "__LOCAL_MEDIA__:";

const MIME_BY_EXT = {
  ".mp4": "video/mp4",
  ".webm": "video/webm",
  ".mov": "video/quicktime",
  ".m4a": "audio/mp4",
  ".mp3": "audio/mpeg",
  ".wav": "audio/wav",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".webp": "image/webp",
};

function collectFiles(dir) {
  if (!fs.existsSync(dir)) return [];
  const entries = fs
    .readdirSync(dir, { withFileTypes: true })
    .sort((a, b) => a.name.localeCompare(b.name));
  const files = [];
  for (const entry of entries) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      files.push(...collectFiles(full));
    } else if (entry.isFile()) {
      files.push(full);
    }
  }
  return files;
}

function computeSourceHash() {
  const hash = crypto.createHash("sha256");
  const extra = ["package.json", "package-lock.json", "MigaCamera.mjs"].map(name => path.join(__dirname, name));
  const allFiles = [
    ...collectFiles(SRC_DIR),
    ...collectFiles(PUBLIC_DIR),
    ...extra.filter((f) => fs.existsSync(f)),
  ];
  for (const filePath of allFiles) {
    hash.update(path.relative(__dirname, filePath));
    hash.update(fs.readFileSync(filePath));
  }
  return hash.digest("hex");
}

async function ensureCachedBundle() {
  const sourceHash = computeSourceHash();
  if (
    fs.existsSync(MANIFEST_PATH) &&
    fs.existsSync(path.join(BUNDLE_OUT, "index.html"))
  ) {
    try {
      const prev = JSON.parse(fs.readFileSync(MANIFEST_PATH, "utf8"));
      if (prev.hash === sourceHash) {
        return { serveUrl: BUNDLE_OUT, reused: true };
      }
    } catch {
      // Rebuild if manifest is corrupt
    }
  }

  // El reproductor de cada trabajo conserva la misma URL durante todos sus planos.
  const versions = path.join(BUNDLE_ROOT, "versions");
  const release = path.join(versions, sourceHash);
  if (fs.existsSync(path.join(release, "index.html"))) return {serveUrl:release, reused:true};
  fs.mkdirSync(versions, {recursive:true});
  const staging = fs.mkdtempSync(path.join(versions,".build-"));
  try {
    await bundle({
      entryPoint: path.join(SRC_DIR,"index.ts"), outDir:staging,
      publicDir: fs.existsSync(PUBLIC_DIR) ? PUBLIC_DIR : undefined,
    });
    try {
      fs.renameSync(staging,release);
    } catch (err) {
      if (!["EEXIST","ENOTEMPTY"].includes(err.code) || !fs.existsSync(path.join(release,"index.html"))) throw err;
    }
    return {serveUrl:release, reused:false};
  } finally {
    fs.rmSync(staging,{recursive:true,force:true});
  }
}

/**
 * Recorre `inputProps` reemplazando tokens `__LOCAL_MEDIA__:/ruta/absoluta`
 * por URLs HTTP locales servidas con soporte de Range (206 Partial Content)
 * para que `<OffthreadVideo>` e `<Img>` carguen clips locales sin copiarlos al bundle.
 */
function registerAndRewriteMediaProps(node, mediaRegistry, baseUrl) {
  if (typeof node === "string") {
    if (node.startsWith(LOCAL_MEDIA_PREFIX)) {
      const absPath = path.resolve(node.slice(LOCAL_MEDIA_PREFIX.length));
      if (!fs.existsSync(absPath)) {
        return "";
      }
      let mediaId = mediaRegistry.byPath.get(absPath);
      if (!mediaId) {
        const ext = path.extname(absPath).toLowerCase();
        mediaId = `m${mediaRegistry.byId.size + 1}${ext}`;
        mediaRegistry.byPath.set(absPath, mediaId);
        mediaRegistry.byId.set(mediaId, absPath);
      }
      return `${baseUrl}/media/${mediaId}`;
    }
    return node;
  }
  if (Array.isArray(node)) {
    return node.map((item) =>
      registerAndRewriteMediaProps(item, mediaRegistry, baseUrl)
    );
  }
  if (node && typeof node === "object") {
    const out = {};
    for (const [k, v] of Object.entries(node)) {
      out[k] = registerAndRewriteMediaProps(v, mediaRegistry, baseUrl);
    }
    return out;
  }
  return node;
}

function startLocalMediaServer(mediaRegistry) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      res.setHeader("Access-Control-Allow-Origin", "*");
      res.setHeader("Accept-Ranges", "bytes");

      const reqUrl = new URL(req.url || "/", "http://127.0.0.1");
      if (!reqUrl.pathname.startsWith("/media/")) {
        res.writeHead(404);
        res.end("Not Found");
        return;
      }

      const mediaId = decodeURIComponent(reqUrl.pathname.slice("/media/".length));
      const filePath = mediaRegistry.byId.get(mediaId);
      if (!filePath || !fs.existsSync(filePath)) {
        res.writeHead(404);
        res.end("Asset Missing");
        return;
      }

      const stat = fs.statSync(filePath);
      const total = stat.size;
      const ext = path.extname(filePath).toLowerCase();
      const contentType = MIME_BY_EXT[ext] || "application/octet-stream";
      const range = req.headers.range;

      if (range) {
        const match = /bytes=(\d*)-(\d*)/.exec(range);
        if (match) {
          const start = match[1] ? parseInt(match[1], 10) : 0;
          const end = match[2] ? Math.min(total - 1, parseInt(match[2], 10)) : total - 1;
          if (start >= total || start > end) {
            res.writeHead(416, { "Content-Range": `bytes */${total}` });
            res.end();
            return;
          }
          res.writeHead(206, {
            "Content-Range": `bytes ${start}-${end}/${total}`,
            "Content-Length": end - start + 1,
            "Content-Type": contentType,
          });
          if (req.method === "HEAD") {
            res.end();
            return;
          }
          fs.createReadStream(filePath, { start, end }).pipe(res);
          return;
        }
      }

      res.writeHead(200, {
        "Content-Length": total,
        "Content-Type": contentType,
      });
      if (req.method === "HEAD") {
        res.end();
        return;
      }
      fs.createReadStream(filePath).pipe(res);
    });

    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const addr = server.address();
      resolve({
        server,
        baseUrl: `http://127.0.0.1:${addr.port}`,
      });
    });
  });
}

async function main() {
  const batchJsonPath = process.argv[2];
  if (!batchJsonPath || !fs.existsSync(batchJsonPath)) {
    console.error("Uso: node render_batch.mjs <batch_jobs.json>");
    process.exit(2);
  }

  const payload = JSON.parse(fs.readFileSync(batchJsonPath, "utf8"));
  const jobs = Array.isArray(payload.jobs) ? payload.jobs : [];
  if (jobs.length === 0) {
    console.log("[REMOTION-BATCH] Sin trabajos que renderizar.");
    return;
  }

  const { serveUrl, reused } = await ensureCachedBundle();
  console.log(
    `[REMOTION-BATCH] Bundle ${reused ? "reutilizado desde caché" : "compilado"} -> ${serveUrl}`
  );

  const mediaRegistry = { byPath: new Map(), byId: new Map() };
  const { server: mediaServer, baseUrl: mediaBaseUrl } =
    await startLocalMediaServer(mediaRegistry);

  const gl =
    payload.gl && payload.gl !== "angle" ? payload.gl : "swangle";
  const chromiumOptions = { gl, enableMultiProcessOnLinux: true };
  const defaultConcurrency = Number(payload.concurrency || 2);
  const browser = await openBrowser("chrome", {
    chromiumOptions,
  });

  try {
    for (const job of jobs) {
      const compId = job.compositionId;
      const outPath = job.outputLocation;
      const rawProps = job.inputProps || {};
      const inputProps = registerAndRewriteMediaProps(
        rawProps,
        mediaRegistry,
        mediaBaseUrl
      );
      const isStill = job.kind === "still";
      const renderTimeout = compId === "SerieMiga" ? {timeoutInMilliseconds:180000} : {};
      let shaderError;
      const onBrowserLog = ({text}) => {
        if (compId === "SerieMiga" && /THREE.WebGLProgram: Shader Error|VALIDATE_STATUS false|WebGL: CONTEXT_LOST/i.test(text)) {
          shaderError = text;
        }
      };

      fs.mkdirSync(path.dirname(outPath), { recursive: true });
      const composition = await selectComposition({
        ...renderTimeout,
        serveUrl,
        id: compId,
        inputProps,
        puppeteerInstance: browser,
        chromiumOptions,
      });

      if (isStill) {
        const ext = path.extname(outPath).toLowerCase();
        const imageFormat =
          job.imageFormat || (ext === ".png" ? "png" : "jpeg");
        const jpegQuality = Number(job.jpegQuality ?? 95);
        const safeFrame = Math.max(
          0,
          Math.min((composition.durationInFrames || 1) - 1, Number(job.frame ?? 0))
        );
        await renderStill({
          ...renderTimeout,
          composition,
          serveUrl,
          output: outPath,
          frame: safeFrame,
          inputProps,
          puppeteerInstance: browser,
          chromiumOptions,
          imageFormat,
          ...(imageFormat === "jpeg" ? { jpegQuality } : {}),
          onBrowserLog,
          overwrite: true,
          logLevel: "error",
        });
      } else {
        const transparent = Boolean(job.transparent);
        const codec = transparent ? "vp8" : job.codec || "h264";
        const crf = transparent ? undefined : Number(job.crf ?? 16);
        const concurrency = Number(job.concurrency || defaultConcurrency);
        const imageFormat = transparent
          ? "png"
          : job.imageFormat || "jpeg";
        const jpegQuality = Number(job.jpegQuality ?? 92);

        await renderMedia({
          ...renderTimeout,
          composition,
          serveUrl,
          codec,
          outputLocation: outPath,
          ...(job.frameRange ? {frameRange: job.frameRange} : {}),
          inputProps,
          puppeteerInstance: browser,
          chromiumOptions,
          concurrency,
          imageFormat,
          ...(imageFormat === "jpeg" ? { jpegQuality } : {}),
          ...(transparent
            ? { pixelFormat: "yuva420p" }
            : { pixelFormat: "yuv420p" }),
          ...(crf !== undefined ? { crf } : {}),
          onBrowserLog,
          overwrite: true,
          logLevel: "error",
        });
      }

      if (shaderError) throw new Error(shaderError);
      const kb = (fs.statSync(outPath).size / 1024).toFixed(1);
      console.log(
        `[REMOTION-BATCH] ✅ ${path.basename(outPath)} (${compId}${isStill ? " STILL" : ""}, ${kb} KB)`
      );
    }
  } finally {
    await browser.close({ silent: true });
    await new Promise((resolve) => mediaServer.close(() => resolve()));
  }
}

main().catch((err) => {
  console.error("[REMOTION-BATCH] ❌ Error fatal:", err);
  process.exit(1);
});
