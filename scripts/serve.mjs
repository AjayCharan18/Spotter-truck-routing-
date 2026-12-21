import { randomBytes } from "node:crypto";
import { spawn } from "node:child_process";
import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer, request as httpRequest } from "node:http";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const DIST = join(ROOT, "frontend", "dist");
const PORT = Number(process.env.PORT || 8000);
const DJANGO_PORT = Number(process.env.DJANGO_PORT || 8001);

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".ico": "image/x-icon",
  ".woff2": "font/woff2",
};

const RATE_WINDOW_MS = 60_000;
const RATE_LIMITS = { suggest: 40, geocode: 20, plan: 12 };
const rateHits = new Map();

function clientAddress(req) {
  return req.socket.remoteAddress || "unknown";
}

function allowRequest(req, bucket) {
  const key = `${bucket}:${clientAddress(req)}`;
  const now = Date.now();
  const hits = (rateHits.get(key) || []).filter((stamp) => now - stamp < RATE_WINDOW_MS);
  if (hits.length >= RATE_LIMITS[bucket]) {
    rateHits.set(key, hits);
    return false;
  }
  hits.push(now);
  rateHits.set(key, hits);
  return true;
}

function apiBucket(url) {
  if (url.startsWith("/api/suggest")) return "suggest";
  if (url.startsWith("/api/geocode")) return "geocode";
  if (url.startsWith("/api/plan")) return "plan";
  return null;
}

function pythonBin() {
  const venvPython = join(ROOT, ".venv", "bin", "python");
  return existsSync(venvPython) ? venvPython : "python3";
}

function startDjango() {
  const env = {
    ...process.env,
    DJANGO_DEBUG: "0",
    DJANGO_SECRET_KEY: process.env.DJANGO_SECRET_KEY || randomBytes(48).toString("hex"),
    DJANGO_ALLOWED_HOSTS: process.env.DJANGO_ALLOWED_HOSTS || "localhost,127.0.0.1,[::1]",
  };
  const child = spawn(
    pythonBin(),
    [
      "-m",
      "gunicorn",
      "--chdir",
      "backend",
      "config.wsgi:application",
      "--bind",
      `127.0.0.1:${DJANGO_PORT}`,
      "--workers",
      "2",
      "--timeout",
      "120",
    ],
    { cwd: ROOT, stdio: "inherit", env }
  );
  child.on("exit", (code) => {
    console.error(`Django exited with code ${code}`);
    process.exit(code || 1);
  });
  return child;
}

function proxyApi(req, res) {
  const headers = { ...req.headers, host: `127.0.0.1:${DJANGO_PORT}` };
  delete headers["x-forwarded-for"];
  delete headers["x-forwarded-host"];
  delete headers["x-real-ip"];
  const upstream = httpRequest(
    {
      hostname: "127.0.0.1",
      port: DJANGO_PORT,
      path: req.url,
      method: req.method,
      headers,
    },
    (up) => {
      res.writeHead(up.statusCode || 502, up.headers);
      up.pipe(res);
    }
  );
  upstream.on("error", () => {
    res.writeHead(502, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ error: "API upstream unavailable" }));
  });
  req.pipe(upstream);
}

function sendFile(res, filePath) {
  const type = MIME[extname(filePath)] || "application/octet-stream";
  res.writeHead(200, { "Content-Type": type });
  createReadStream(filePath).pipe(res);
}

function serveStatic(req, res) {
  const urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
  const safe = normalize(urlPath).replace(/^(\.\.[/\\])+/, "");
  let filePath = join(DIST, safe === "/" ? "index.html" : safe);
  if (!filePath.startsWith(DIST)) {
    res.writeHead(403);
    res.end("Forbidden");
    return;
  }
  if (existsSync(filePath) && statSync(filePath).isFile()) {
    sendFile(res, filePath);
    return;
  }
  const index = join(DIST, "index.html");
  if (existsSync(index)) {
    sendFile(res, index);
    return;
  }
  res.writeHead(503, { "Content-Type": "text/plain" });
  res.end("Frontend build missing. Run npm run build.");
}

startDjango();

const server = createServer((req, res) => {
  if ((req.url || "").startsWith("/api/")) {
    const bucket = apiBucket(req.url || "");
    if (bucket && !allowRequest(req, bucket)) {
      res.writeHead(429, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ error: "Too many requests. Wait a minute and try again." }));
      return;
    }
    proxyApi(req, res);
    return;
  }
  serveStatic(req, res);
});

server.listen(PORT, "0.0.0.0", () => {
  console.log(`Spotter routing app listening on ${PORT}`);
});
