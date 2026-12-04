#!/usr/bin/env node
/**
 * Starts the FastAPI dev server using backend/.venv if it exists, otherwise `python` on PATH.
 * Usage: node scripts/run-backend.js [--no-reload]
 */
const { spawn } = require("node:child_process");
const { existsSync } = require("node:fs");
const path = require("node:path");

const backend = path.join(__dirname, "..", "backend");
const candidates = [path.join(backend, ".venv", "Scripts", "python.exe"), path.join(backend, ".venv", "bin", "python")];
const python = candidates.find((p) => existsSync(p)) ?? (process.platform === "win32" ? "python" : "python3");
const reload = !process.argv.includes("--no-reload");
const args = ["-m", "uvicorn", "app.main:app", "--port", process.env.PORT_API || "8000", ...(reload ? ["--reload"] : [])];

console.log(`[api] ${python} ${args.join(" ")}`);
const child = spawn(python, args, { cwd: backend, stdio: "inherit", shell: false });
child.on("exit", (code) => process.exit(code ?? 0));
process.on("SIGINT", () => child.kill("SIGINT"));
process.on("SIGTERM", () => child.kill("SIGTERM"));
