#!/usr/bin/env node
/**
 * Starts the FastAPI dev server using backend/.venv if it exists, otherwise `python` on PATH.
 * Refuses to start when the port is already taken so a different app can never answer
 * InvestOS requests by accident.
 *
 * Usage: node scripts/run-backend.js [--no-reload]   (PORT_API env overrides the port, default 8008)
 */
const { spawn } = require("node:child_process");
const { existsSync } = require("node:fs");
const net = require("node:net");
const path = require("node:path");

const backend = path.join(__dirname, "..", "backend");
const candidates = [path.join(backend, ".venv", "Scripts", "python.exe"), path.join(backend, ".venv", "bin", "python")];
const python = candidates.find((p) => existsSync(p)) ?? (process.platform === "win32" ? "python" : "python3");
const reload = !process.argv.includes("--no-reload");
const port = process.env.PORT_API || "8008";

function portFree(p) {
  return new Promise((resolve) => {
    const s = net.createServer();
    s.once("error", () => resolve(false));
    s.once("listening", () => s.close(() => resolve(true)));
    s.listen(Number(p), "127.0.0.1");
  });
}

(async () => {
  if (!(await portFree(port))) {
    console.error(`\n[api] Port ${port} is already in use by another process.`);
    console.error(`[api] Stop that process or run with a different port, e.g.  PORT_API=8010 npm run dev`);
    console.error(`[api] (and set NEXT_PUBLIC_API_URL=http://localhost:8010 in frontend/.env.local)\n`);
    process.exit(1);
  }
  const args = ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", port, ...(reload ? ["--reload"] : [])];
  console.log(`[api] ${python} ${args.join(" ")}`);
  const child = spawn(python, args, { cwd: backend, stdio: "inherit", shell: false });
  child.on("exit", (code) => process.exit(code ?? 0));
  process.on("SIGINT", () => child.kill("SIGINT"));
  process.on("SIGTERM", () => child.kill("SIGTERM"));
})();
