import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const VENV_PYTHON = join(ROOT, ".venv", "bin", "python");
const python = existsSync(VENV_PYTHON) ? VENV_PYTHON : "python3";
const result = spawnSync(python, process.argv.slice(2), {
  cwd: ROOT,
  stdio: "inherit",
});
process.exit(result.status ?? 1);
