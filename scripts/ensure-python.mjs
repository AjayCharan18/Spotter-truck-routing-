import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const VENV_DIR = join(ROOT, ".venv");
const VENV_PYTHON = join(VENV_DIR, "bin", "python");
const REQUIREMENTS = join(ROOT, "backend", "requirements.txt");

function run(command, args, options = {}) {
  const result = spawnSync(command, args, {
    cwd: ROOT,
    stdio: "inherit",
    ...options,
  });
  return result.status === 0;
}

function commandExists(command) {
  const result = spawnSync(command, ["--version"], { stdio: "ignore" });
  return result.status === 0;
}

function ensureVenv() {
  if (existsSync(VENV_PYTHON)) return true;
  if (run("python3", ["-m", "venv", VENV_DIR])) return existsSync(VENV_PYTHON);
  if (commandExists("uv") && run("uv", ["venv", VENV_DIR])) {
    return existsSync(VENV_PYTHON);
  }
  return false;
}

function installRequirements() {
  if (ensureVenv()) {
    if (run(VENV_PYTHON, ["-m", "pip", "install", "-r", REQUIREMENTS])) return;
    if (commandExists("uv") && run("uv", ["pip", "install", "--python", VENV_PYTHON, "-r", REQUIREMENTS])) {
      return;
    }
    process.exit(1);
  }

  // Host Pythons managed by uv refuse a plain pip install (PEP 668).
  if (run("python3", ["-m", "pip", "install", "--break-system-packages", "-r", REQUIREMENTS])) {
    return;
  }
  if (commandExists("uv") && run("uv", ["pip", "install", "--system", "-r", REQUIREMENTS])) {
    return;
  }
  process.exit(1);
}

installRequirements();
