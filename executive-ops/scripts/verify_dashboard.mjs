#!/usr/bin/env node
/**
 * Automated verification gate for calebli.com/executive-ops/
 * - Confirms legacy plaintext dashboard_data.* files are absent
 * - Validates public_overview.* parity & zero dev/task-ID leakage on public surfaces
 * - Validates protected_vault.* envelope & ChaCha20/PBKDF2/HMAC round-trip when EXEC_OPS_DASHBOARD_PASSWORD is set
 * - Validates inline JS syntax, DOM ID bindings, nav links, and strict privacy/NDA rules
 */

import assert from "node:assert/strict";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const EXEC_OPS_DIR = path.resolve(__dirname, "..");
const SITE_ROOT = path.resolve(EXEC_OPS_DIR, "..");

const EXPECTED_PUBLIC_AREAS = [
  "openphr",
  "public-investing",
  "venture-capital",
  "personal-website",
  "civic-tools",
  "vivid-vision-advisory",
];
const PRIORITIES = ["P0", "P1", "P2", "P3", "P4", "P5"];

function rotl(v, n) {
  return ((v << n) | (v >>> (32 - n))) >>> 0;
}

function qr(s, a, b, c, d) {
  s[a] = (s[a] + s[b]) >>> 0;
  s[d] = rotl(s[d] ^ s[a], 16);
  s[c] = (s[c] + s[d]) >>> 0;
  s[b] = rotl(s[b] ^ s[c], 12);
  s[a] = (s[a] + s[b]) >>> 0;
  s[d] = rotl(s[d] ^ s[a], 8);
  s[c] = (s[c] + s[d]) >>> 0;
  s[b] = rotl(s[b] ^ s[c], 7);
}

function chacha20Block(key, counter, nonce) {
  const kdv = new DataView(key.buffer, key.byteOffset, 32);
  const ndv = new DataView(nonce.buffer, nonce.byteOffset, 12);
  const init = new Uint32Array([
    0x61707865,
    0x3320646e,
    0x79622d32,
    0x6b206574,
    kdv.getUint32(0, true),
    kdv.getUint32(4, true),
    kdv.getUint32(8, true),
    kdv.getUint32(12, true),
    kdv.getUint32(16, true),
    kdv.getUint32(20, true),
    kdv.getUint32(24, true),
    kdv.getUint32(28, true),
    counter >>> 0,
    ndv.getUint32(0, true),
    ndv.getUint32(4, true),
    ndv.getUint32(8, true),
  ]);
  const st = new Uint32Array(init);
  for (let i = 0; i < 10; i++) {
    qr(st, 0, 4, 8, 12);
    qr(st, 1, 5, 9, 13);
    qr(st, 2, 6, 10, 14);
    qr(st, 3, 7, 11, 15);
    qr(st, 0, 5, 10, 15);
    qr(st, 1, 6, 11, 12);
    qr(st, 2, 7, 8, 13);
    qr(st, 3, 4, 9, 14);
  }
  const out = new Uint8Array(64);
  const odv = new DataView(out.buffer);
  for (let i = 0; i < 16; i++) odv.setUint32(i * 4, (st[i] + init[i]) >>> 0, true);
  return out;
}

function chacha20Xor(key, nonce, data) {
  const out = new Uint8Array(data.length);
  for (let i = 0, ctr = 1; i < data.length; i += 64, ctr++) {
    const ks = chacha20Block(key, ctr, nonce);
    const n = Math.min(64, data.length - i);
    for (let j = 0; j < n; j++) out[i + j] = data[i + j] ^ ks[j];
  }
  return out;
}

const X25519_P = (1n << 255n) - 19n;
const X25519_A24 = 121665n;

function modP(a) {
  const r = a % X25519_P;
  return r < 0n ? r + X25519_P : r;
}

function modPowP(base, exp) {
  let res = 1n;
  let b = modP(base);
  let e = exp;
  while (e > 0n) {
    if (e & 1n) res = (res * b) % X25519_P;
    b = (b * b) % X25519_P;
    e >>= 1n;
  }
  return res;
}

function bytesToLeBigInt(b) {
  let x = 0n;
  for (let i = b.length - 1; i >= 0; i--) x = (x << 8n) | BigInt(b[i]);
  return x;
}

function leBigIntToBytes32(x) {
  const out = new Uint8Array(32);
  let v = x;
  for (let i = 0; i < 32; i++) {
    out[i] = Number(v & 0xffn);
    v >>= 8n;
  }
  return out;
}

function x25519Node(kBytes, uBytes) {
  const kb = new Uint8Array(kBytes);
  kb[0] &= 248;
  kb[31] &= 127;
  kb[31] |= 64;
  const k = bytesToLeBigInt(kb);
  const u = bytesToLeBigInt(uBytes) & ((1n << 255n) - 1n);
  let x1 = u, x2 = 1n, z2 = 0n, x3 = u, z3 = 1n, swap = 0n;
  for (let t = 254n; t >= 0n; t--) {
    const kt = (k >> t) & 1n;
    swap ^= kt;
    if (swap) {
      [x2, x3] = [x3, x2];
      [z2, z3] = [z3, z2];
    }
    swap = kt;
    const A = modP(x2 + z2);
    const AA = modP(A * A);
    const B = modP(x2 - z2);
    const BB = modP(B * B);
    const E = modP(AA - BB);
    const C = modP(x3 + z3);
    const D = modP(x3 - z3);
    const DA = modP(D * A);
    const CB = modP(C * B);
    x3 = modP((DA + CB) * (DA + CB));
    z3 = modP(x1 * modP((DA - CB) * (DA - CB)));
    x2 = modP(AA * BB);
    z2 = modP(E * modP(AA + X25519_A24 * E));
  }
  if (swap) {
    [x2, x3] = [x3, x2];
    [z2, z3] = [z3, z2];
  }
  return Buffer.from(leBigIntToBytes32(modP(x2 * modPowP(z2, X25519_P - 2n))));
}

function decryptVaultNode(envelope, password) {
  const salt = Buffer.from(envelope.salt, "base64");
  const nonce = Buffer.from(envelope.nonce, "base64");
  const mac = Buffer.from(envelope.mac, "base64");
  const ct = Buffer.from(envelope.ct, "base64");
  const dk = crypto.pbkdf2Sync(Buffer.from(password, "utf8"), salt, Number(envelope.iter), 64, "sha256");
  const encKey = new Uint8Array(dk.subarray(0, 32));
  const macKey = dk.subarray(32, 64);
  const macInput = Buffer.concat([salt, nonce, ct]);
  const expectedMac = crypto.createHmac("sha256", macKey).update(macInput).digest();
  if (mac.length !== expectedMac.length || !crypto.timingSafeEqual(mac, expectedMac)) {
    return null;
  }
  const pt = chacha20Xor(encKey, new Uint8Array(nonce), new Uint8Array(ct));
  return JSON.parse(Buffer.from(pt).toString("utf8"));
}

function decryptProtectedDigestNode(envelope, password) {
  if (!envelope || !envelope.keyWrap || !envelope.ct) return null;
  const unwrapped = decryptVaultNode(envelope.keyWrap, password);
  if (!unwrapped || !unwrapped.sk) return null;
  const sk = Buffer.from(unwrapped.sk, "base64");
  const pk = Buffer.from(envelope.publicKey, "base64");
  const epk = Buffer.from(envelope.ephemeralPublicKey, "base64");
  const nonce = Buffer.from(envelope.nonce, "base64");
  const mac = Buffer.from(envelope.mac, "base64");
  const ct = Buffer.from(envelope.ct, "base64");
  const shared = x25519Node(new Uint8Array(sk), new Uint8Array(epk));
  if (shared.every((b) => b === 0)) return null;

  const prk = crypto.createHmac("sha256", Buffer.concat([epk, pk])).update(shared).digest();
  const encKey = crypto.createHmac("sha256", prk).update(Buffer.from("cos-digest-enc-v1\x01", "utf8")).digest();
  const macKey = crypto.createHmac("sha256", prk).update(Buffer.from("cos-digest-mac-v1\x02", "utf8")).digest();
  const expectedMac = crypto.createHmac("sha256", macKey).update(Buffer.concat([epk, nonce, ct])).digest();
  if (mac.length !== expectedMac.length || !crypto.timingSafeEqual(mac, expectedMac)) {
    return null;
  }
  const pt = chacha20Xor(new Uint8Array(encKey), new Uint8Array(nonce), new Uint8Array(ct));
  return JSON.parse(Buffer.from(pt).toString("utf8"));
}

// 1. Legacy plaintext files must be gone
for (const legacyName of ["dashboard_data.json", "dashboard_data.js", "daily_digest.json", "daily_digest.js"]) {
  const legacyPath = path.join(EXEC_OPS_DIR, "data", legacyName);
  assert.ok(!fs.existsSync(legacyPath), `Legacy plaintext file must not exist: ${legacyPath}`);
}

const pubJsonPath = path.join(EXEC_OPS_DIR, "data", "public_overview.json");
const pubJsPath = path.join(EXEC_OPS_DIR, "data", "public_overview.js");
const vaultJsonPath = path.join(EXEC_OPS_DIR, "data", "protected_vault.json");
const vaultJsPath = path.join(EXEC_OPS_DIR, "data", "protected_vault.js");
const museJsonPath = path.join(EXEC_OPS_DIR, "data", "muse_layer.json");
const museJsPath = path.join(EXEC_OPS_DIR, "data", "muse_layer.js");
const digestKeyWrapPath = path.join(EXEC_OPS_DIR, "data", "digest_key_wrap.json");
const digestJsonPath = path.join(EXEC_OPS_DIR, "data", "protected_digest.json");
const digestJsPath = path.join(EXEC_OPS_DIR, "data", "protected_digest.js");
const digestHtmlPath = path.join(EXEC_OPS_DIR, "digest", "index.html");
const buildDigestPyPath = path.join(EXEC_OPS_DIR, "scripts", "build_daily_digest.py");
const digestCronPath = path.join(SITE_ROOT, ".github", "workflows", "daily_cos_digest.yml");
const dashHtmlPath = path.join(EXEC_OPS_DIR, "index.html");
const deckHtmlPath = path.join(EXEC_OPS_DIR, "deck", "index.html");
const pdfExportPath = path.join(EXEC_OPS_DIR, "exports", "muse-agent-layer-sep-nov-2026.pdf");
const pptxExportPath = path.join(EXEC_OPS_DIR, "exports", "muse-agent-layer-sep-nov-2026.pptx");
const commandHtmlPath = path.join(SITE_ROOT, "command", "index.html");
const commandJsonPath = path.join(SITE_ROOT, "command", "data", "tactical_ops.json");
const commandJsPath = path.join(SITE_ROOT, "command", "data", "tactical_ops.js");
const rootHtmlPath = path.join(SITE_ROOT, "index.html");

for (const p of [
  pubJsonPath,
  pubJsPath,
  vaultJsonPath,
  vaultJsPath,
  museJsonPath,
  museJsPath,
  digestKeyWrapPath,
  digestJsonPath,
  digestJsPath,
  digestHtmlPath,
  buildDigestPyPath,
  digestCronPath,
  dashHtmlPath,
  deckHtmlPath,
  pdfExportPath,
  pptxExportPath,
  commandHtmlPath,
  commandJsonPath,
  commandJsPath,
  rootHtmlPath,
]) {
  assert.ok(fs.existsSync(p), `Missing required file: ${p}`);
}

// 2. Validate public_overview parity & business-friendly contents
const pubJsonRaw = fs.readFileSync(pubJsonPath, "utf8");
const pubJsRaw = fs.readFileSync(pubJsPath, "utf8");
const pubData = JSON.parse(pubJsonRaw);
const pubPrefix = "window.EXEC_OPS_PUBLIC = ";
assert.ok(pubJsRaw.startsWith(pubPrefix), "public_overview.js missing window.EXEC_OPS_PUBLIC prefix");
assert.deepEqual(JSON.parse(pubJsRaw.slice(pubPrefix.length).replace(/;\s*$/, "")), pubData);
assert.equal(pubData.kpis.activeWorkstreams, 6);
assert.equal(pubData.workstreams.length, 6);
assert.ok(pubData.workstreams.some((w) => w.id === "vivid-vision-advisory"), "Missing vivid-vision-advisory in public_overview");

assert.ok(pubData.tokenTelemetry && typeof pubData.tokenTelemetry === "object", "Missing tokenTelemetry in public_overview");
assert.ok(Number(pubData.tokenTelemetry.totalTokens) > 500000000, "tokenTelemetry.totalTokens must be > 500000000");
assert.ok(Number(pubData.tokenTelemetry.cacheHitPct) > 80, "tokenTelemetry.cacheHitPct must be > 80");
assert.ok(Number(pubData.tokenTelemetry.publicSessions) >= 40, "tokenTelemetry.publicSessions must be >= 40");

assert.ok(pubData.engineeringTotals && typeof pubData.engineeringTotals === "object", "Missing engineeringTotals in public_overview");
assert.ok(Number(pubData.engineeringTotals.totalCommits) > 1000, "engineeringTotals.totalCommits must be > 1000");
assert.ok(Number(pubData.engineeringTotals.totalMergedPrs) >= 30, "engineeringTotals.totalMergedPrs must be >= 30");
assert.ok(Number(pubData.engineeringTotals.totalQaGates) >= 10, "engineeringTotals.totalQaGates must be >= 10");

for (const w of pubData.workstreams) {
  assert.ok(w.analytics && typeof w.analytics === "object", `Workstream '${w.id}' missing analytics object`);
  for (const field of ["commitsTotal", "mergedPrs", "qaGates", "tokensTotal"]) {
    assert.ok(
      typeof w.analytics[field] === "number" && Number.isFinite(w.analytics[field]),
      `Workstream '${w.id}' analytics.${field} must be a finite number`
    );
  }
}

// 3. Validate protected_vault parity & zero plaintext leaks
const vaultJsonRaw = fs.readFileSync(vaultJsonPath, "utf8");
const vaultJsRaw = fs.readFileSync(vaultJsPath, "utf8");
const vaultEnv = JSON.parse(vaultJsonRaw);
const vaultPrefix = "window.EXEC_OPS_VAULT = ";
assert.ok(vaultJsRaw.startsWith(vaultPrefix), "protected_vault.js missing window.EXEC_OPS_VAULT prefix");
assert.deepEqual(JSON.parse(vaultJsRaw.slice(vaultPrefix.length).replace(/;\s*$/, "")), vaultEnv);
assert.equal(vaultEnv.v, 1);
assert.ok(Number(vaultEnv.iter) >= 100000, "Vault PBKDF2 iterations must be >= 100000");
for (const k of ["salt", "nonce", "mac", "ct"]) {
  assert.ok(typeof vaultEnv[k] === "string" && vaultEnv[k].length > 8, `Missing vault field ${k}`);
}
assert.ok(!/\bOPS-\d{3}\b/.test(vaultJsonRaw), "Plaintext task ID leaked inside protected_vault.json");

// 3b. Validate muse_layer parity, schema, and PDF/PPTX/deck/agent artifacts
const museJsonRaw = fs.readFileSync(museJsonPath, "utf8");
const museJsRaw = fs.readFileSync(museJsPath, "utf8");
const museData = JSON.parse(museJsonRaw);
const musePrefix = "window.MUSE_AGENT_DATA = ";
assert.ok(museJsRaw.startsWith(musePrefix), "muse_layer.js missing window.MUSE_AGENT_DATA prefix");
assert.deepEqual(JSON.parse(museJsRaw.slice(musePrefix.length).replace(/;\s*$/, "")), museData);
assert.ok(Array.isArray(museData.tierMapping) && museData.tierMapping.length === 4, "muse_layer.json tierMapping.length must === 4");
assert.ok(Array.isArray(museData.kpiCategories) && museData.kpiCategories.length === 5, "muse_layer.json kpiCategories.length must === 5");
assert.ok(Array.isArray(museData.agents) && museData.agents.length === 6, "muse_layer.json agents.length must === 6");
assert.ok(Array.isArray(museData.slides) && museData.slides.length === 8, "muse_layer.json slides.length must === 8");

const agentPages = [];
for (const ag of museData.agents) {
  assert.ok(typeof ag.slug === "string" && ag.slug.length > 0, "Agent missing slug");
  assert.equal(ag.live, true, `Agent '${ag.slug}' must have live === true`);
  assert.ok(typeof ag.liveSurface === "string" && ag.liveSurface.length > 0, `Agent '${ag.slug}' missing liveSurface`);
  assert.ok(typeof ag.narrative === "string" && ag.narrative.trim().length > 0, `Agent '${ag.slug}' missing non-empty narrative`);
  assert.ok(Array.isArray(ag.sop) && ag.sop.length >= 4, `Agent '${ag.slug}' sop.length must be >= 4`);
  assert.ok(
    ag.timeSeries &&
      Array.isArray(ag.timeSeries.trajectories) &&
      ag.timeSeries.trajectories.length >= 2 &&
      Array.isArray(ag.timeSeries.bars) &&
      ag.timeSeries.bars.length >= 2,
    `Agent '${ag.slug}' missing timeSeries trajectories/bars`
  );
  assert.ok(Array.isArray(ag.datedMetrics) && ag.datedMetrics.length >= 2, `Agent '${ag.slug}' datedMetrics.length must be >= 2`);
  const agentHtmlPath = path.join(EXEC_OPS_DIR, "agents", ag.slug, "index.html");
  assert.ok(fs.existsSync(agentHtmlPath), `Missing agent case-study page: ${agentHtmlPath}`);
  const agentHtml = fs.readFileSync(agentHtmlPath, "utf8");
  for (const secId of ['id="narrative"', 'id="sop"', 'id="dated-metrics"', 'id="timeseries-chart"']) {
    assert.ok(agentHtml.includes(secId), `Agent '${ag.slug}' page missing section ${secId}`);
  }
  agentPages.push({ slug: ag.slug, path: agentHtmlPath, text: agentHtml });
}

const pdfBuf = fs.readFileSync(pdfExportPath);
assert.ok(pdfBuf.subarray(0, 5).toString("ascii") === "%PDF-", "PDF export must start with %PDF-");
assert.ok(pdfBuf.length > 5000, `PDF export size must be > 5000 bytes, got ${pdfBuf.length}`);

const pptxBuf = fs.readFileSync(pptxExportPath);
assert.ok(pptxBuf.subarray(0, 2).toString("ascii") === "PK", "PPTX export must start with PK");
assert.ok(pptxBuf.length > 15000, `PPTX export size must be > 15000 bytes, got ${pptxBuf.length}`);

// 3c. Validate Chief of Staff Encrypted Daily Digest envelope, keyWrap, & workflow
const digestKeyWrapRaw = fs.readFileSync(digestKeyWrapPath, "utf8");
const digestKeyWrap = JSON.parse(digestKeyWrapRaw);
assert.equal(digestKeyWrap.v, 1, "digest_key_wrap.json v must === 1");
assert.equal(Buffer.from(digestKeyWrap.publicKey, "base64").length, 32, "digest_key_wrap.json publicKey must be 32 bytes");
assert.ok(Number(digestKeyWrap.wrappedSecretKey?.iter) >= 200000, "digest_key_wrap iter must be >= 200000");

const digestJsonRaw = fs.readFileSync(digestJsonPath, "utf8");
const digestJsRaw = fs.readFileSync(digestJsPath, "utf8");
const digestEnv = JSON.parse(digestJsonRaw);
const digestPrefix = "window.COS_PROTECTED_DIGEST = ";
assert.ok(digestJsRaw.startsWith(digestPrefix), "protected_digest.js missing window.COS_PROTECTED_DIGEST prefix");
assert.deepEqual(JSON.parse(digestJsRaw.slice(digestPrefix.length).replace(/;\s*$/, "")), digestEnv);
assert.equal(digestEnv.v, 1, "protected_digest.json v must === 1");
assert.equal(digestEnv.alg, "X25519-CHACHA20-HMAC-SHA256");
assert.ok(typeof digestEnv.publicMeta?.digestDatePt === "string" && digestEnv.publicMeta.digestDatePt.length > 0, "protected_digest.json missing publicMeta.digestDatePt");
assert.equal(Buffer.from(digestEnv.publicKey, "base64").length, 32, "protected_digest.json publicKey must be 32 bytes");
assert.equal(Buffer.from(digestEnv.ephemeralPublicKey, "base64").length, 32, "protected_digest.json ephemeralPublicKey must be 32 bytes");
assert.equal(Buffer.from(digestEnv.nonce, "base64").length, 12, "protected_digest.json nonce must be 12 bytes");
assert.equal(Buffer.from(digestEnv.mac, "base64").length, 32, "protected_digest.json mac must be 32 bytes");
assert.ok(Buffer.from(digestEnv.ct, "base64").length > 200, "protected_digest.json ct must be > 200 bytes");
assert.ok(Number(digestEnv.keyWrap?.iter) >= 200000, "protected_digest.json keyWrap.iter must be >= 200000");
assert.ok(!/Grab Holdings|PayPal Holdings|Appen Limited|HOLD \/ UNDER REVIEW/i.test(digestJsonRaw), "Plaintext equity findings leaked in protected_digest.json");

const buildDigestPyRaw = fs.readFileSync(buildDigestPyPath, "utf8");
const digestCronRaw = fs.readFileSync(digestCronPath, "utf8");

// 3d. Validate StarCraft Command Center HUD (command/) parity & schema
const commandJsonRaw = fs.readFileSync(commandJsonPath, "utf8");
const commandJsRaw = fs.readFileSync(commandJsPath, "utf8");
const commandHtml = fs.readFileSync(commandHtmlPath, "utf8");
const commandData = JSON.parse(commandJsonRaw);
const commandPrefix = "window.COMMAND_TACTICAL_OPS = ";
assert.ok(commandJsRaw.startsWith(commandPrefix), "tactical_ops.js missing window.COMMAND_TACTICAL_OPS prefix");
assert.deepEqual(JSON.parse(commandJsRaw.slice(commandPrefix.length).replace(/;\s*$/, "")), commandData);
assert.ok(Array.isArray(commandData.pods) && commandData.pods.length === 6, "tactical_ops.json pods.length must === 6");
assert.ok(Array.isArray(commandData.activeLoops) && commandData.activeLoops.length >= 4, "tactical_ops.json activeLoops.length must be >= 4");
assert.ok(Array.isArray(commandData.recommendations) && commandData.recommendations.length >= 4, "tactical_ops.json recommendations.length must be >= 4");
for (const reqCmdId of [
  'id="hud-resource-bar"',
  'id="tactical-minimap"',
  'id="adjutant-panel"',
  'id="pods-grid"',
  'id="active-loops-panel"',
  'id="cos-recommendations"',
  'id="command-card"',
  'id="selected-pod-panel"',
]) {
  assert.ok(commandHtml.includes(reqCmdId), `command/index.html missing required element ${reqCmdId}`);
}
assert.ok(
  !/Grab Holdings|PayPal Holdings|Appen Limited|daily_digest\.json|daily_digest\.js|HOLD \/ UNDER REVIEW/i.test(commandHtml + commandJsonRaw),
  "command/ must not leak plaintext equity digest findings or legacy daily_digest.* references"
);

// 4. Validate root index.html Builder-Advisor integration cleanly preserves existing sections
const rootHtml = fs.readFileSync(rootHtmlPath, "utf8");
const navMatches = rootHtml.match(/href="executive-ops\/"/g) || [];
assert.ok(navMatches.length >= 2, `Expected >= 2 AI Ops links in root index.html, found ${navMatches.length}`);
for (const anchor of ['href="#experimental-work"', 'href="#expertise"', 'href="#portfolio"']) {
  assert.ok(rootHtml.includes(anchor), `Root index.html missing expected section link: ${anchor}`);
}
for (const removedId of ['id="products"', 'id="ai-agents"', 'id="cos-daily-digest"', 'id="home-workstreams-tbody"']) {
  assert.ok(!rootHtml.includes(removedId), `Root index.html must not contain moved/removed section ${removedId}`);
}
assert.ok(rootHtml.includes('id="experimental-work"'), "Root index.html missing #experimental-work section");
assert.ok(rootHtml.includes('id="inspect-live-agent-work"'), "Root index.html missing #inspect-live-agent-work strip");
assert.ok(rootHtml.includes('id="reference-architectures"'), "Root index.html missing #reference-architectures grid");
assert.ok(rootHtml.includes('id="live-agents"'), "Root index.html missing #live-agents section");
assert.ok(rootHtml.includes("executive-ops/digest/"), "Root index.html missing link to executive-ops/digest/");
assert.ok(!rootHtml.includes("Vivid Vision Advisory"), "Root index.html must list LIVE agents only (must not include Vivid Vision Advisory)");
for (const requiredCopy of [
  "I Build",
  "Production AI Agents",
  "90.7% Prompt Cache Hit",
  "Led Mendel AI Exit",
  "Sold Patent to Meta (MIT)",
  "Autonomous Executive",
  "Vertical Healthcare",
  "Deterministic Financial",
  "LLM Unit-Economics",
  "Live Agent Output",
  "https://openphr.org",
  "https://investing.calebli.com",
  "executive-ops/deck/",
  "executive-ops/#agents",
  'href="command/"',
]) {
  assert.ok(rootHtml.includes(requiredCopy), `Root index.html missing expected Builder-Advisor token: ${requiredCopy}`);
}
for (const ag of museData.agents) {
  assert.ok(
    rootHtml.includes(`executive-ops/agents/${ag.slug}/`),
    `Root index.html missing click-through link for live agent: ${ag.slug}`
  );
}

// 5. Validate HTML DOM IDs, inline JS syntax, and zero dev/task leaks on public HTML
const dashHtml = fs.readFileSync(dashHtmlPath, "utf8");
const deckHtml = fs.readFileSync(deckHtmlPath, "utf8");
const digestHtml = fs.readFileSync(digestHtmlPath, "utf8");
for (const reqId of [
  'id="model"',
  'id="exec-cos-digest-banner"',
  'id="strategy"',
  'id="workstreams"',
  'id="muse-layer"',
  'id="agents"',
  'id="deck"',
  'id="vault-section"',
  'id="vault-locked-card"',
  'id="vault-unlocked-panel"',
  'id="pub-tokens-total"',
  'id="pub-cache-hit"',
  'id="public-workstreams-tbody"',
  "exports/muse-agent-layer-sep-nov-2026.pdf",
  "exports/muse-agent-layer-sep-nov-2026.pptx",
  'href="../command/"',
]) {
  assert.ok(dashHtml.includes(reqId), `executive-ops/index.html missing required element ${reqId}`);
}
for (const reqDigestToken of [
  'name="robots" content="noindex, nofollow"',
  'id="digest-locked-card"',
  'id="digest-unlocked-panel"',
  'id="digest-alerts"',
  'id="digest-domains"',
  'id="digest-equities"',
  'id="digest-pulse"',
]) {
  assert.ok(digestHtml.includes(reqDigestToken), `executive-ops/digest/index.html missing required element ${reqDigestToken}`);
}
assert.ok(
  !/Grab Holdings|PayPal Holdings|Appen Limited|daily_digest\.json|daily_digest\.js|HOLD \/ UNDER REVIEW/i.test(digestHtml),
  "executive-ops/digest/index.html must not contain plaintext digest findings or legacy daily_digest.* references"
);
assert.ok(
  !/daily_digest\.json|daily_digest\.js/i.test(rootHtml) && !/daily_digest\.json|daily_digest\.js/i.test(dashHtml),
  "root index.html and executive-ops/index.html must reference protected_digest.*, not daily_digest.*"
);
assert.ok(
  !/Grab Holdings|PayPal Holdings|Appen Limited|HOLD \/ UNDER REVIEW/i.test(rootHtml),
  "root index.html must not expose plaintext equity digest findings"
);

function validateHtmlDomAndScripts(htmlText, label, minScripts) {
  const htmlIds = new Set([...htmlText.matchAll(/id=["']([^"']+)["']/g)].map((m) => m[1]));
  const referencedIds = [...htmlText.matchAll(/getElementById\(\s*["']([^"']+)["']\s*\)/g)].map((m) => m[1]);
  for (const rid of referencedIds) {
    assert.ok(htmlIds.has(rid), `${label}: getElementById("${rid}") missing matching element ID in HTML`);
  }

  const scriptBlocks = [...htmlText.matchAll(/<script(?:\s+[^>]*)?>([\s\S]*?)<\/script>/gi)];
  let scriptsChecked = 0;
  for (const match of scriptBlocks) {
    const openTag = match[0].slice(0, match[0].indexOf(">") + 1);
    if (/\bsrc=/i.test(openTag)) continue;
    const body = match[1].trim();
    if (!body) continue;
    new Function(body);
    scriptsChecked++;
  }
  assert.ok(scriptsChecked >= minScripts, `${label}: Expected >= ${minScripts} inline scripts validated, got ${scriptsChecked}`);
  return { referencedIds, scriptsChecked };
}

const dashChecks = validateHtmlDomAndScripts(dashHtml, "executive-ops/index.html", 2);
const rootChecks = validateHtmlDomAndScripts(rootHtml, "Personal-Website/index.html", 2);
const deckChecks = validateHtmlDomAndScripts(deckHtml, "executive-ops/deck/index.html", 2);
const digestChecks = validateHtmlDomAndScripts(digestHtml, "executive-ops/digest/index.html", 2);
const commandChecks = validateHtmlDomAndScripts(commandHtml, "command/index.html", 2);
const agentChecks = agentPages.map((ap) =>
  validateHtmlDomAndScripts(ap.text, `executive-ops/agents/${ap.slug}/index.html`, 2)
);
const inlineScriptsChecked =
  dashChecks.scriptsChecked +
  rootChecks.scriptsChecked +
  deckChecks.scriptsChecked +
  digestChecks.scriptsChecked +
  commandChecks.scriptsChecked +
  agentChecks.reduce((acc, c) => acc + c.scriptsChecked, 0);
const referencedIds = [
  ...dashChecks.referencedIds,
  ...rootChecks.referencedIds,
  ...deckChecks.referencedIds,
  ...digestChecks.referencedIds,
  ...commandChecks.referencedIds,
  ...agentChecks.flatMap((c) => c.referencedIds),
];

// 6. Strict Privacy, NDA Confidentiality & Public Jargon Gate
const FORBIDDEN_ALL = [
  /family-finance/i,
  /\bOPS-006\b/i,
  /\bGenentech\b/i,
  /\bTopcon\b/i,
  /\bVSP\b/i,
  /C:[\\/]+Users[\\/]/i,
  /G:[\\/]+My Drive/i,
  /H:[\\/]+My Drive/i,
  /x-access-token/i,
  /\bghp_[A-Za-z0-9_]+/,
  /\bSinnie\b/i,
  /Rental call sheet/i,
  /Mover Quotes/i,
  /SECRET_BALANCE/i,
  /9285257/,
  /\bChase\s+late\s+fee\b/i,
];

const FORBIDDEN_PUBLIC_ONLY = [
  /\bOPS-\d{3}\b/,
  /\bmgr-[a-z-]+/i,
  /\bsnapshot\.py\b/i,
  /\bops_cli\.py\b/i,
  /\btsc\s+--noEmit\b/i,
];

const allFiles = [
  { name: "executive-ops/index.html", text: dashHtml, publicOnly: true },
  { name: "executive-ops/data/public_overview.json", text: pubJsonRaw, publicOnly: true },
  { name: "executive-ops/data/public_overview.js", text: pubJsRaw, publicOnly: true },
  { name: "executive-ops/data/muse_layer.json", text: museJsonRaw, publicOnly: true },
  { name: "executive-ops/data/muse_layer.js", text: museJsRaw, publicOnly: true },
  { name: "executive-ops/data/digest_key_wrap.json", text: digestKeyWrapRaw, publicOnly: false },
  { name: "executive-ops/data/protected_digest.json", text: digestJsonRaw, publicOnly: false },
  { name: "executive-ops/data/protected_digest.js", text: digestJsRaw, publicOnly: false },
  { name: "executive-ops/digest/index.html", text: digestHtml, publicOnly: true },
  { name: "executive-ops/deck/index.html", text: deckHtml, publicOnly: true },
  ...agentPages.map((ap) => ({
    name: `executive-ops/agents/${ap.slug}/index.html`,
    text: ap.text,
    publicOnly: true,
  })),
  { name: "executive-ops/data/protected_vault.json", text: vaultJsonRaw, publicOnly: false },
  { name: "executive-ops/data/protected_vault.js", text: vaultJsRaw, publicOnly: false },
  { name: "command/index.html", text: commandHtml, publicOnly: true },
  { name: "command/data/tactical_ops.json", text: commandJsonRaw, publicOnly: true },
  { name: "command/data/tactical_ops.js", text: commandJsRaw, publicOnly: true },
  { name: "Personal-Website/index.html", text: rootHtml, publicOnly: true },
];

for (const f of allFiles) {
  for (const re of FORBIDDEN_ALL) {
    assert.ok(!re.test(f.text), `PRIVACY/CONFIDENTIALITY LEAK (${re}) detected in ${f.name}`);
  }
  if (f.publicOnly) {
    for (const re of FORBIDDEN_PUBLIC_ONLY) {
      assert.ok(!re.test(f.text), `PUBLIC VIEW LEAK (${re}) detected in ${f.name}`);
    }
  }
}

// 7. Optional full Node decryption verification when EXEC_OPS_DASHBOARD_PASSWORD is supplied
const pw = process.env.EXEC_OPS_DASHBOARD_PASSWORD;
let decryptedSummary = "skipped (no env pw)";
let digestSummary = "skipped (no env pw)";
if (pw) {
  assert.equal(decryptVaultNode(vaultEnv, "wrong-password-123"), null, "Wrong password must fail vault HMAC verification");
  const dec = decryptVaultNode(vaultEnv, pw);
  assert.ok(dec && Array.isArray(dec.areas), "Correct password must decrypt vault JSON cleanly");

  const areasById = Object.fromEntries(dec.areas.map((a) => [a.id, a]));
  for (const aid of EXPECTED_PUBLIC_AREAS) {
    const area = areasById[aid];
    assert.ok(area, `Missing area in decrypted vault: ${aid}`);
    for (const prio of PRIORITIES) {
      const pStats = area.prioritySummary?.[prio];
      assert.ok(pStats && pStats.total >= 1, `Area '${aid}' missing priority '${prio}'`);
    }
  }
  const decTxt = JSON.stringify(dec);
  for (const re of FORBIDDEN_ALL) {
    assert.ok(!re.test(decTxt), `PRIVACY/NDA LEAK (${re}) inside decrypted vault JSON`);
  }

  assert.equal(decryptProtectedDigestNode(digestEnv, "wrong-password-123"), null, "Wrong password must fail digest HMAC verification");
  const decDigest = decryptProtectedDigestNode(digestEnv, pw);
  assert.ok(decDigest && Array.isArray(decDigest.domainChecks), "Correct password must decrypt protected_digest.json cleanly");
  assert.equal(decDigest.domainChecks.length, 5, "Decrypted digest domainChecks.length must === 5");
  assert.equal(decDigest.equityWatch.length, 5, "Decrypted digest equityWatch.length must === 5");
  assert.ok(Array.isArray(decDigest.actionAlerts) && decDigest.actionAlerts.length >= 1, "Decrypted digest actionAlerts.length must be >= 1");
  assert.ok(
    decDigest.equityWatch.every((e) => ["ALIGNED", "WATCH DRIFT", "UNDER REVIEW", "THESIS REVIEW REQUIRED"].includes(e.digestSignal)),
    "Decrypted digest contains invalid equityWatch digestSignal"
  );
  const decDigestTxt = JSON.stringify(decDigest);
  for (const re of FORBIDDEN_ALL) {
    assert.ok(!re.test(decDigestTxt), `PRIVACY/NDA LEAK (${re}) inside decrypted digest JSON`);
  }

  // Confirm plaintext passcode is NEVER stored in any repository file
  for (const f of [
    ...allFiles,
    { name: "verify_dashboard.mjs", text: fs.readFileSync(path.join(__dirname, "verify_dashboard.mjs"), "utf8") },
    { name: "build_daily_digest.py", text: buildDigestPyRaw },
    { name: "daily_cos_digest.yml", text: digestCronRaw },
  ]) {
    assert.ok(!f.text.includes(pw), `SECURITY FAILURE: plaintext password found in ${f.name}`);
  }
  decryptedSummary = `decrypted (${dec.summary.publicAreasCount} areas x P0-P5, ${dec.summary.totalTasks} tasks, ${dec.summary.doneTasks} done)`;
  digestSummary = `decrypted (${decDigest.domainChecks.length} domains, ${decDigest.equityWatch.length} equities, 0 leaks)`;
}

console.log(
  `VERIFIED: executive-ops two-tier showcase (6 public workstreams, ${inlineScriptsChecked} inline scripts, ${referencedIds.length} DOM refs, vault=${decryptedSummary}, digest=${digestSummary}, 0 leaks)`
);
