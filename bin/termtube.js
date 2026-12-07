#!/usr/bin/env node
"use strict";

const { spawnSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const binPath = path.join(__dirname, "termtube-native");

if (!fs.existsSync(binPath)) {
  console.error("termtube native binary not found at:", binPath);
  console.error("Try reinstalling with: npm install -g @adams-404/termtube");
  process.exit(1);
}

const res = spawnSync(binPath, process.argv.slice(2), { stdio: "inherit" });
if (res.error) {
  console.error("Failed to launch termtube:", res.error.message);
  process.exit(1);
}
process.exit(res.status ?? 0);
