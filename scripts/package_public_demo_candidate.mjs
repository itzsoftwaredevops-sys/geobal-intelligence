/**
 * Milestone B.3C — Deterministic Static Candidate Packager & Round-Trip Verifier.
 *
 * Pure Node 24 zero-dependency script using built-in node:zlib, node:crypto,
 * node:fs, node:os, node:path, and node:child_process.
 *
 * - Packages ONLY verified static site root contents (no enclosing out/ folder).
 * - Uses sorted POSIX relative paths, stabilized DOS timestamp (2026-01-01 00:00:00),
 *   CRC32, and deflate level 9.
 * - Rejects symlinks, traversal, leading slashes, backslashes, dotfiles, source maps,
 *   duplicates, case collisions, forbidden operational files/routes, and missing
 *   index.html / 404.html.
 * - Independently parses the written ZIP archive, verifies CRCs, extracts to an
 *   empty task-owned directory, and confirms 100% path, byte-count, and SHA-256
 *   equality against the source directory.
 */

import { execFileSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import process from "node:process";
import zlib from "node:zlib";

const FORBIDDEN_ROUTE_SEGMENTS = new Set([
  "discover", "farms", "scan", "advisor", "more",
  "surveillance", "monitoring", "reports", "datasets",
  "evaluation", "login", "api"
]);

const ALLOWED_EXTS = new Set([".html", ".css", ".js", ".txt", ".png", ".webp", ".jpg", ".jpeg", ".woff2"]);

// Fixed DOS timestamp: 2026-01-01 00:00:00 UTC for reproducible archives.
const FIXED_DOS_TIME = 0;
const FIXED_DOS_DATE = ((2026 - 1980) << 9) | (1 << 5) | 1;

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let i = 0; i < 256; i++) {
    let c = i;
    for (let k = 0; k < 8; k++) {
      c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
    }
    table[i] = c >>> 0;
  }
  return table;
})();

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  }
  return (c ^ 0xffffffff) >>> 0;
}

function sha256(buf) {
  return crypto.createHash("sha256").update(buf).digest("hex");
}

function getGitValue(args) {
  try {
    return execFileSync("git", args, { stdio: ["ignore", "pipe", "ignore"] }).toString().trim();
  } catch {
    return "UNKNOWN";
  }
}

function getCheckedOutSha() {
  if (process.env.GITHUB_SHA && /^[0-9a-f]{40}$/i.test(process.env.GITHUB_SHA)) {
    return process.env.GITHUB_SHA.toLowerCase();
  }
  return getGitValue(["rev-parse", "HEAD"]);
}

function parseArgs(argv) {
  const args = {
    outDir: "apps/public-demo/out",
    zipOut: null,
    manifestOut: null,
    verifyExtract: null,
    runNegativeControls: false
  };
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === "--out-dir" && argv[i + 1]) args.outDir = argv[++i];
    else if (argv[i] === "--zip-out" && argv[i + 1]) args.zipOut = argv[++i];
    else if (argv[i] === "--manifest-out" && argv[i + 1]) args.manifestOut = argv[++i];
    else if (argv[i] === "--verify-extract" && argv[i + 1]) args.verifyExtract = argv[++i];
    else if (argv[i] === "--run-negative-controls") args.runNegativeControls = true;
  }
  return args;
}

function validateAndCollect(outDir) {
  const root = path.resolve(outDir);
  if (!fs.existsSync(root) || !fs.statSync(root).isDirectory()) {
    throw new Error(`MISSING_OUT_DIR: ${root}`);
  }
  const files = [];
  const seenLower = new Map();

  function walk(dir) {
    for (const dirent of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, dirent.name);
      const lst = fs.lstatSync(full);
      if (lst.isSymbolicLink()) {
        throw new Error(`FORBIDDEN_SYMLINK: ${full}`);
      }
      const rel = path.relative(root, full).replace(/\\/g, "/");
      if (!rel || rel.startsWith("..") || path.isAbsolute(rel) || rel.includes("\\") || rel.includes("\0")) {
        throw new Error(`UNSAFE_PATH: ${rel}`);
      }
      if (rel.split("/").some((p) => p.startsWith("."))) {
        throw new Error(`FORBIDDEN_DOTFILE: ${rel}`);
      }
      if (lst.isDirectory()) {
        walk(full);
      } else if (lst.isFile()) {
        const lower = rel.toLowerCase();
        if (seenLower.has(lower)) {
          throw new Error(`CASE_COLLISION: ${seenLower.get(lower)} vs ${rel}`);
        }
        seenLower.set(lower, rel);

        const ext = path.extname(rel).toLowerCase();
        const base = path.basename(rel).toLowerCase();
        if (ext === ".map") throw new Error(`FORBIDDEN_SOURCE_MAP: ${rel}`);
        if (base === "sw.js" || base.startsWith("service-worker") || base === "manifest.json" || base.endsWith(".webmanifest")) {
          throw new Error(`FORBIDDEN_PWA_FILE: ${rel}`);
        }
        if (!ALLOWED_EXTS.has(ext) && !rel.startsWith("_next/")) {
          throw new Error(`UNEXPECTED_EXTENSION: ${rel}`);
        }
        const seg0 = rel.split("/")[0].toLowerCase().replace(/\.html$|\.txt$/, "");
        if (FORBIDDEN_ROUTE_SEGMENTS.has(seg0) && !rel.startsWith("_next/")) {
          throw new Error(`FORBIDDEN_ROUTE_OUTPUT: ${rel}`);
        }
        const buf = fs.readFileSync(full);
        files.push({ rel, bytes: buf.length, sha256: sha256(buf), data: buf });
      }
    }
  }

  walk(root);
  files.sort((a, b) => a.rel.localeCompare(b.rel));
  const relSet = new Set(files.map((f) => f.rel));
  if (!relSet.has("index.html")) throw new Error("MISSING_INDEX_HTML");
  if (!relSet.has("404.html")) throw new Error("MISSING_404_HTML");
  return files;
}

function buildDeterministicZip(entries) {
  const localChunks = [];
  const centralChunks = [];
  let offset = 0;

  for (const entry of entries) {
    const nameBuf = Buffer.from(entry.rel, "utf8");
    const crc = crc32(entry.data);
    const compressed = zlib.deflateRawSync(entry.data, { level: 9 });

    // Local file header (30 bytes + name)
    const lh = Buffer.alloc(30);
    lh.writeUInt32LE(0x04034b50, 0);
    lh.writeUInt16LE(20, 4); // version needed
    lh.writeUInt16LE(0x0800, 6); // UTF-8 flag
    lh.writeUInt16LE(8, 8); // deflate
    lh.writeUInt16LE(FIXED_DOS_TIME, 10);
    lh.writeUInt16LE(FIXED_DOS_DATE, 12);
    lh.writeUInt32LE(crc, 14);
    lh.writeUInt32LE(compressed.length, 18);
    lh.writeUInt32LE(entry.data.length, 22);
    lh.writeUInt16LE(nameBuf.length, 26);
    lh.writeUInt16LE(0, 28);
    localChunks.push(lh, nameBuf, compressed);

    // Central directory header (46 bytes + name)
    const ch = Buffer.alloc(46);
    ch.writeUInt32LE(0x02014b50, 0);
    ch.writeUInt16LE(20, 4); // version made by
    ch.writeUInt16LE(20, 6); // version needed
    ch.writeUInt16LE(0x0800, 8); // UTF-8 flag
    ch.writeUInt16LE(8, 10); // deflate
    ch.writeUInt16LE(FIXED_DOS_TIME, 12);
    ch.writeUInt16LE(FIXED_DOS_DATE, 14);
    ch.writeUInt32LE(crc, 16);
    ch.writeUInt32LE(compressed.length, 20);
    ch.writeUInt32LE(entry.data.length, 24);
    ch.writeUInt16LE(nameBuf.length, 28);
    ch.writeUInt16LE(0, 30); // extra
    ch.writeUInt16LE(0, 32); // comment
    ch.writeUInt16LE(0, 34); // disk
    ch.writeUInt16LE(0, 36); // internal attrs
    ch.writeUInt32LE(0, 38); // external attrs
    ch.writeUInt32LE(offset, 42);
    centralChunks.push(ch, nameBuf);

    offset += lh.length + nameBuf.length + compressed.length;
  }

  const centralDir = Buffer.concat(centralChunks);
  const eocd = Buffer.alloc(22);
  eocd.writeUInt32LE(0x06054b50, 0);
  eocd.writeUInt16LE(0, 4);
  eocd.writeUInt16LE(0, 6);
  eocd.writeUInt16LE(entries.length, 8);
  eocd.writeUInt16LE(entries.length, 10);
  eocd.writeUInt32LE(centralDir.length, 12);
  eocd.writeUInt32LE(offset, 16);
  eocd.writeUInt16LE(0, 20);

  return Buffer.concat([...localChunks, centralDir, eocd]);
}

function readAndVerifyZip(zipBuf, extractDir) {
  // Locate EOCD signature at end (no archive comment expected).
  let eocdOffset = -1;
  for (let i = zipBuf.length - 22; i >= Math.max(0, zipBuf.length - 65557); i--) {
    if (zipBuf.readUInt32LE(i) === 0x06054b50) {
      eocdOffset = i;
      break;
    }
  }
  if (eocdOffset < 0) throw new Error("INVALID_ZIP_EOCD");
  const entryCount = zipBuf.readUInt16LE(eocdOffset + 10);
  const cdOffset = zipBuf.readUInt32LE(eocdOffset + 16);
  let pos = cdOffset;
  const extracted = [];
  const seen = new Set();
  const seenLower = new Set();
  const dstRoot = extractDir ? path.resolve(extractDir) : null;
  if (dstRoot) {
    fs.rmSync(dstRoot, { recursive: true, force: true });
    fs.mkdirSync(dstRoot, { recursive: true });
  }

  for (let i = 0; i < entryCount; i++) {
    if (zipBuf.readUInt32LE(pos) !== 0x02014b50) throw new Error(`INVALID_CD_ENTRY_${i}`);
    const method = zipBuf.readUInt16LE(pos + 10);
    const expectedCrc = zipBuf.readUInt32LE(pos + 16);
    const compSize = zipBuf.readUInt32LE(pos + 20);
    const uncompSize = zipBuf.readUInt32LE(pos + 24);
    const nameLen = zipBuf.readUInt16LE(pos + 28);
    const extraLen = zipBuf.readUInt16LE(pos + 30);
    const commentLen = zipBuf.readUInt16LE(pos + 32);
    const localOffset = zipBuf.readUInt32LE(pos + 42);
    const name = zipBuf.slice(pos + 46, pos + 46 + nameLen).toString("utf8");
    pos += 46 + nameLen + extraLen + commentLen;

    if (!name || name.startsWith("/") || name.includes("\\") || name.includes("..") || name.includes("\0")) {
      throw new Error(`UNSAFE_ZIP_ENTRY: ${name}`);
    }
    if (seen.has(name) || seenLower.has(name.toLowerCase())) {
      throw new Error(`DUPLICATE_OR_COLLIDING_ZIP_ENTRY: ${name}`);
    }
    seen.add(name);
    seenLower.add(name.toLowerCase());

    if (zipBuf.readUInt32LE(localOffset) !== 0x04034b50) throw new Error(`INVALID_LOCAL_HEADER: ${name}`);
    const lhNameLen = zipBuf.readUInt16LE(localOffset + 26);
    const lhExtraLen = zipBuf.readUInt16LE(localOffset + 28);
    const dataStart = localOffset + 30 + lhNameLen + lhExtraLen;
    const compData = zipBuf.slice(dataStart, dataStart + compSize);
    const raw = method === 8 ? zlib.inflateRawSync(compData) : compData;
    if (raw.length !== uncompSize) throw new Error(`SIZE_MISMATCH: ${name}`);
    if (crc32(raw) !== expectedCrc) throw new Error(`CRC_MISMATCH: ${name}`);

    if (dstRoot) {
      const target = path.resolve(dstRoot, name);
      if (!target.startsWith(dstRoot + path.sep)) throw new Error(`EXTRACT_ESCAPE: ${name}`);
      fs.mkdirSync(path.dirname(target), { recursive: true });
      fs.writeFileSync(target, raw);
    }
    extracted.push({ rel: name, bytes: raw.length, sha256: sha256(raw) });
  }
  return extracted.sort((a, b) => a.rel.localeCompare(b.rel));
}

function runNegativeControls(realOutDir) {
  const results = [];
  // 1. Unsafe traversal entry rejected by ZIP reader
  try {
    const badZip = buildDeterministicZip([{ rel: "../evil.txt", data: Buffer.from("bad") }]);
    readAndVerifyZip(badZip, null);
    results.push({ control: "unsafe_zip_traversal", rejected: false });
  } catch (e) {
    results.push({ control: "unsafe_zip_traversal", rejected: String(e.message).includes("UNSAFE_ZIP_ENTRY"), reason: e.message });
  }
  // 2. Source map rejected by packager collector
  const tmpMap = fs.mkdtempSync(path.join(os.tmpdir(), "geobal-b3-pkg-map-"));
  try {
    fs.writeFileSync(path.join(tmpMap, "index.html"), "<html></html>");
    fs.writeFileSync(path.join(tmpMap, "404.html"), "<html></html>");
    fs.writeFileSync(path.join(tmpMap, "chunk.js.map"), "{}");
    validateAndCollect(tmpMap);
    results.push({ control: "forbidden_source_map", rejected: false });
  } catch (e) {
    results.push({ control: "forbidden_source_map", rejected: String(e.message).includes("FORBIDDEN_SOURCE_MAP"), reason: e.message });
  } finally {
    fs.rmSync(tmpMap, { recursive: true, force: true });
  }
  // 3. Duplicate / case collision rejected by ZIP reader
  try {
    const collZip = buildDeterministicZip([
      { rel: "Index.html", data: Buffer.from("a") },
      { rel: "index.html", data: Buffer.from("b") }
    ]);
    readAndVerifyZip(collZip, null);
    results.push({ control: "case_collision", rejected: false });
  } catch (e) {
    results.push({ control: "case_collision", rejected: String(e.message).includes("COLLIDING"), reason: e.message });
  }
  // 4. Real export clean check
  const realCount = validateAndCollect(realOutDir).length;
  results.push({ control: "clean_source_collect", ok: realCount > 0, fileCount: realCount });
  return results;
}

function main() {
  const args = parseArgs(process.argv);
  const checkedOutSha = getCheckedOutSha();
  const checkedOutTreeSha = getGitValue(["rev-parse", "HEAD^{tree}"]);

  const files = validateAndCollect(args.outDir);
  const totalBytes = files.reduce((s, f) => s + f.bytes, 0);
  const zipBuf = buildDeterministicZip(files);
  const zipSha256 = sha256(zipBuf);

  if (args.zipOut) {
    const zPath = path.resolve(args.zipOut);
    fs.mkdirSync(path.dirname(zPath), { recursive: true });
    fs.writeFileSync(zPath, zipBuf);
  }

  const extracted = readAndVerifyZip(zipBuf, args.verifyExtract);
  const expectedMeta = files.map((f) => ({ rel: f.rel, bytes: f.bytes, sha256: f.sha256 }));
  const roundTripOk = JSON.stringify(expectedMeta) === JSON.stringify(extracted);
  if (!roundTripOk) throw new Error("ROUND_TRIP_MISMATCH");

  let negativeControls = [];
  let negOk = true;
  if (args.runNegativeControls) {
    negativeControls = runNegativeControls(args.outDir);
    negOk = negativeControls.every((c) => c.rejected === true || c.ok === true);
  }

  const treeDigest = sha256(Buffer.from(expectedMeta.map((f) => `${f.bytes}\t${f.sha256}\t${f.rel}`).join("\n"), "utf8"));
  const manifest = {
    packagedAt: new Date().toISOString(),
    checkedOutSha,
    checkedOutTreeSha,
    outDir: path.resolve(args.outDir),
    zipOut: args.zipOut ? path.resolve(args.zipOut) : null,
    zipBytes: zipBuf.length,
    zipSha256,
    fileCount: expectedMeta.length,
    totalBytes,
    fileTreeDigest: treeDigest,
    roundTripVerified: roundTripOk,
    negativeControls,
    files: expectedMeta
  };

  if (args.manifestOut) {
    const mPath = path.resolve(args.manifestOut);
    fs.mkdirSync(path.dirname(mPath), { recursive: true });
    fs.writeFileSync(mPath, JSON.stringify(manifest, null, 2), "utf8");
  }

  const ok = roundTripOk && negOk;
  console.log(JSON.stringify({
    ok,
    checkedOutSha,
    checkedOutTreeSha,
    zipBytes: zipBuf.length,
    zipSha256,
    fileCount: expectedMeta.length,
    totalBytes,
    fileTreeDigest: treeDigest,
    roundTripVerified: roundTripOk,
    negativeControlsOk: negOk
  }, null, 2));
  console.log(`CHECKED_OUT_SHA=${checkedOutSha}`);
  console.log(`CHECKED_OUT_TREE_SHA=${checkedOutTreeSha}`);
  console.log(`CANDIDATE_FILE_COUNT=${expectedMeta.length}`);
  console.log(`CANDIDATE_TOTAL_BYTES=${totalBytes}`);
  console.log(`CANDIDATE_TREE_DIGEST=${treeDigest}`);
  console.log(`CANDIDATE_ZIP_SHA256=${zipSha256}`);
  console.log(`CANDIDATE_ROUNDTRIP_VERIFIED=${ok}`);
  if (!ok) process.exit(1);
}

main();
