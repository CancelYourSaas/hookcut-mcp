#!/usr/bin/env node
// Runs the bundled Python MCP server through uv. stdout is the MCP stdio channel: only the child writes to it.
const { spawn, spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const root = path.join(__dirname, "..");
const { version } = require("../package.json");

// uvx builds the package in place (build/, *.egg-info), and an installed package dir may be read-only
// (global installs). So run it from a per-user copy of the Python source, keyed by version.
function sourceDir() {
  const base = process.env.LOCALAPPDATA || process.env.XDG_CACHE_HOME || path.join(os.homedir(), ".cache");
  const dest = path.join(base, "cancelyoursaas", `hookcut-mcp-${version}`);
  if (fs.existsSync(dest)) return dest;
  const tmp = `${dest}.tmp-${process.pid}`;
  fs.rmSync(tmp, { recursive: true, force: true });
  fs.mkdirSync(tmp, { recursive: true });
  for (const f of ["pyproject.toml", "README.md", "LICENSE"]) fs.copyFileSync(path.join(root, f), path.join(tmp, f));
  fs.cpSync(path.join(root, "hookcut"), path.join(tmp, "hookcut"), {
    recursive: true,
    filter: (src) => !/(^|[\\/])(__pycache__|\.omc)$|\.pyc$/.test(src),
  });
  try {
    fs.renameSync(tmp, dest); // atomic: a concurrent first start never sees a half-copied dir
  } catch (err) {
    fs.rmSync(tmp, { recursive: true, force: true });
    if (!fs.existsSync(dest)) throw err; // otherwise another process won the race
  }
  return dest;
}

const probe = spawnSync("uvx", ["--version"], { stdio: "ignore" });
if (probe.error || probe.status !== 0) {
  process.stderr.write(
    [
      "hookcut-mcp needs uv (https://docs.astral.sh/uv/), but `uvx` was not found.",
      "Install it, then start this command again:",
      "  macOS / Linux: curl -LsSf https://astral.sh/uv/install.sh | sh",
      '  Windows:       powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"',
      "",
    ].join("\n")
  );
  process.exit(1);
}

let src;
try {
  src = sourceDir();
} catch (err) {
  process.stderr.write(`hookcut-mcp: cannot prepare the cache dir: ${err.message}\n`);
  process.exit(1);
}

const child = spawn("uvx", ["--quiet", "--from", src, "hookcut-mcp", ...process.argv.slice(2)], {
  stdio: "inherit",
});

for (const sig of ["SIGINT", "SIGTERM"]) {
  process.on(sig, () => child.kill(sig));
}

child.on("error", (err) => {
  process.stderr.write(`hookcut-mcp: failed to start uvx: ${err.message}\n`);
  process.exit(1);
});

child.on("exit", (code, signal) => {
  if (signal) {
    process.exit(128 + (require("node:os").constants.signals[signal] || 0));
  }
  process.exit(code === null ? 1 : code);
});
