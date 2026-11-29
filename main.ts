// The Global Ledger — Saturday 28 November 2026
// make.fun entry program for news-image-20261128.
//
// The front page is a single HTML file (index.html) rendered once to
// entry.png (1024 x 1024, a whole PNG under 1 MiB). This program is the
// entrypoint the grader runs: it writes that image to
// $MAKEFUN_OUTPUT_DIR/entry.png, byte for byte, with no network access,
// no randomness and no clock reads, so both grading runs produce the
// same file.
//
// The output directory comes from MAKEFUN_OUTPUT_DIR (the harness sets
// it); when it is absent we fall back to a local "out" folder so the
// program can also be run by hand for a smoke test.

import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = dirname(fileURLToPath(import.meta.url));
const sourcePath = join(repoRoot, "entry.png");

const outDir = resolve(process.env.MAKEFUN_OUTPUT_DIR ?? "out");
mkdirSync(outDir, { recursive: true });

const targetPath = join(outDir, "entry.png");

// Read the repository image once and write those exact bytes out.
const image = readFileSync(sourcePath);
writeFileSync(targetPath, image);

// Self-check: the copy must be a whole PNG of the right size, identical
// to the repository file. Anything else is a loud failure, never a silent
// one.
const written = readFileSync(targetPath);
if (!written.equals(image)) {
  throw new Error("entry.png copy differs from the repository file");
}

// A PNG starts with its 8-byte signature; the IHDR chunk follows, and
// the width and height live at bytes 16-23, big-endian.
const pngSignature = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];
if (!pngSignature.every((byte, i) => written[i] === byte)) {
  throw new Error("entry.png does not start with the PNG signature");
}
const width = written.readUInt32BE(16);
const height = written.readUInt32BE(20);
if (width !== 1024 || height !== 1024) {
  throw new Error(`entry.png is ${width}x${height}, want 1024x1024`);
}
if (written.length > 1048576) {
  throw new Error(`entry.png is ${written.length} bytes, over the 1 MiB limit`);
}

console.log(`wrote ${targetPath} (${written.length} bytes, ${width}x${height})`);
console.log(`sha256 ${createHash("sha256").update(written).digest("hex")}`);
