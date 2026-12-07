#!/usr/bin/env node
"use strict";

const { execFileSync, spawnSync } = require("child_process");
const fs = require("fs");
const https = require("https");
const path = require("path");

const root = path.resolve(__dirname, "..");
const binDir = path.join(root, "bin");
const outPath = path.join(binDir, "termtube-native");
const pkg = require(path.join(root, "package.json"));

function copyLocalReleaseIfPresent() {
  const localTarget = path.join(root, "target", "release", "termtube");
  if (fs.existsSync(localTarget)) {
    fs.copyFileSync(localTarget, outPath);
    fs.chmodSync(outPath, 0o755);
    return true;
  }
  return false;
}

function downloadFile(url, dest) {
  return new Promise((resolve, reject) => {
    https
      .get(url, { headers: { "User-Agent": "termtube-npm-installer" } }, (res) => {
        if (res.statusCode >= 300 && res.statusCode < 400 && res.headers.location) {
          return downloadFile(res.headers.location, dest).then(resolve, reject);
        }
        if (res.statusCode !== 200) {
          return reject(new Error(`HTTP ${res.statusCode}`));
        }
        const file = fs.createWriteStream(dest);
        res.pipe(file);
        file.on("finish", () => file.close(() => resolve()));
        file.on("error", reject);
      })
      .on("error", reject);
  });
}

async function main() {
  if (process.platform !== "linux") {
    console.warn("Warning: termtube is built for Linux.");
  }

  fs.mkdirSync(binDir, { recursive: true });

  // 1. If installing from a local checkout with target/release/termtube already built
  if (copyLocalReleaseIfPresent()) {
    return;
  }

  // 2. Try downloading prebuilt binary from GitHub Releases
  if (process.platform === "linux" && process.arch === "x64") {
    const url = `https://github.com/Adams-404/termtube/releases/download/v${pkg.version}/termtube-linux-x64`;
    try {
      await downloadFile(url, outPath);
      fs.chmodSync(outPath, 0o755);
      return;
    } catch (_) {
      // Fall through to cargo build
    }
  }

  // 3. Fallback: build from source with cargo
  const cargoCheck = spawnSync("cargo", ["--version"], { stdio: "ignore" });
  if (cargoCheck.status !== 0) {
    console.error("Failed to download prebuilt termtube binary and `cargo` is not installed.");
    console.error("Install Rust (https://rustup.rs) or download the binary from GitHub Releases.");
    process.exit(1);
  }

  console.log("Building termtube from source via cargo...");
  execFileSync("cargo", ["build", "--release"], { cwd: root, stdio: "inherit" });
  if (!copyLocalReleaseIfPresent()) {
    console.error("cargo build succeeded, but target/release/termtube was not found.");
    process.exit(1);
  }
}

main().catch((err) => {
  console.error("termtube postinstall error:", err.message);
  process.exit(1);
});
