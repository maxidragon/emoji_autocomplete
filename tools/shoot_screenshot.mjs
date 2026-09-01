/**
 * Capture store/screenshot-1280x800.png (and .jpg) for the Chrome Web Store.
 *
 *   npx playwright@1 -y >/dev/null 2>&1   # once, if playwright isn't around
 *   node tools/shoot_screenshot.mjs
 *
 * Loads store/screenshot.html over http (content scripts and <script src> want
 * a real origin), types `:part` into the mock composer so the *real* suggestion
 * popup from src/content.js renders, then shoots the viewport at exactly
 * 1280x800. The store rejects PNGs with an alpha channel, so the RGBA capture
 * Chrome hands back is re-encoded as 24-bit truecolour here.
 */
import { createServer } from 'node:http';
import { readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { deflateSync, inflateSync } from 'node:zlib';
import { extname, join, normalize, resolve } from 'node:path';

const ROOT = resolve(import.meta.dirname, '..');
const OUT_PNG = join(ROOT, 'store', 'screenshot-1280x800.png');
const OUT_JPG = join(ROOT, 'store', 'screenshot-1280x800.jpg');
const WIDTH = 1280;
const HEIGHT = 800;

const require = createRequire(import.meta.url);
// playwright-core is enough — the shot is taken in the Chrome that's already
// installed (channel: 'chrome'), so no bundled browser needs downloading.
const { chromium } = (() => {
  for (const pkg of ['playwright', 'playwright-core']) {
    try {
      return require(pkg);
    } catch {}
  }
  throw new Error('install playwright-core first: npm i -g playwright-core (or npm i playwright)');
})();

const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.png': 'image/png',
};

// ------------------------------------------------------------ static server

const server = createServer(async (req, res) => {
  const path = normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname));
  const file = join(ROOT, path);
  if (!file.startsWith(ROOT)) {
    res.writeHead(403).end();
    return;
  }
  try {
    const body = await readFile(file);
    res.writeHead(200, { 'content-type': TYPES[extname(file)] || 'application/octet-stream' });
    res.end(body);
  } catch {
    res.writeHead(404).end('not found');
  }
});
await new Promise((done) => server.listen(0, '127.0.0.1', done));
const origin = `http://127.0.0.1:${server.address().port}`;

// -------------------------------------------------------------- the capture

const browser = await chromium.launch({ channel: 'chrome' });
const page = await browser.newPage({
  viewport: { width: WIDTH, height: HEIGHT },
  deviceScaleFactor: 1,
  colorScheme: 'light',
});
await page.goto(`${origin}/store/screenshot.html`, { waitUntil: 'load' });

// Caret to the end of the composer, then type for real so content.js reacts.
await page.evaluate(() => {
  const el = document.getElementById('composer');
  el.focus();
  const range = document.createRange();
  range.selectNodeContents(el);
  range.collapse(false);
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(range);
});
await page.keyboard.type(':part', { delay: 60 });

// The popup lives in a shadow root on a host marked data-emoji-autocomplete=off.
await page.waitForFunction(() => {
  const host = document.querySelector('div[data-emoji-autocomplete="off"]');
  return !!host?.shadowRoot?.querySelector('.item');
});
// Arrow down once so :party_popper: is highlighted, matching the headline.
await page.keyboard.press('ArrowDown');
const rows = await page.evaluate(
  () =>
    document.querySelector('div[data-emoji-autocomplete="off"]').shadowRoot.querySelectorAll('.item')
      .length,
);
await page.waitForTimeout(400);

const rgba = await page.screenshot({ type: 'png' });
await page.screenshot({ path: OUT_JPG, type: 'jpeg', quality: 96 });
await browser.close();
server.close();

// ------------------------------------------------- RGBA png -> 24-bit png
// Chrome's screenshot is colour type 6. Undo the row filters, drop the alpha
// byte and write the rows back out unfiltered as colour type 2.

function chunks(png) {
  const out = [];
  let at = 8;
  while (at < png.length) {
    const len = png.readUInt32BE(at);
    out.push({ tag: png.toString('ascii', at + 4, at + 8), data: png.subarray(at + 8, at + 8 + len) });
    at += len + 12;
  }
  return out;
}

function paeth(a, b, c) {
  const p = a + b - c;
  const pa = Math.abs(p - a);
  const pb = Math.abs(p - b);
  const pc = Math.abs(p - c);
  return pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
}

function toRgb(png) {
  const parts = chunks(png);
  const ihdr = parts.find((c) => c.tag === 'IHDR').data;
  const width = ihdr.readUInt32BE(0);
  const height = ihdr.readUInt32BE(4);
  const [depth, colour, , , interlace] = ihdr.subarray(8);
  // Chrome usually notices the page is opaque and hands back colour type 2
  // already; nothing to do then.
  if (depth === 8 && colour === 2 && interlace === 0) return png;
  if (depth !== 8 || colour !== 6 || interlace !== 0) {
    throw new Error(`unexpected capture format: depth=${depth} colour=${colour}`);
  }
  const raw = inflateSync(Buffer.concat(parts.filter((c) => c.tag === 'IDAT').map((c) => c.data)));

  const bpp = 4;
  const stride = width * bpp;
  const cur = Buffer.alloc(stride);
  const prev = Buffer.alloc(stride);
  const rgb = Buffer.alloc(height * (1 + width * 3));

  for (let y = 0, at = 0; y < height; y++) {
    const filter = raw[at++];
    raw.copy(cur, 0, at, at + stride);
    at += stride;
    for (let i = 0; i < stride; i++) {
      const a = i >= bpp ? cur[i - bpp] : 0;
      const b = prev[i];
      const c = i >= bpp ? prev[i - bpp] : 0;
      switch (filter) {
        case 1: cur[i] = (cur[i] + a) & 0xff; break;
        case 2: cur[i] = (cur[i] + b) & 0xff; break;
        case 3: cur[i] = (cur[i] + ((a + b) >> 1)) & 0xff; break;
        case 4: cur[i] = (cur[i] + paeth(a, b, c)) & 0xff; break;
      }
    }
    // The page is fully opaque, so alpha can simply be dropped.
    let out = y * (1 + width * 3) + 1;
    for (let x = 0; x < width; x++) {
      rgb[out++] = cur[x * 4];
      rgb[out++] = cur[x * 4 + 1];
      rgb[out++] = cur[x * 4 + 2];
    }
    cur.copy(prev);
  }

  const chunk = (tag, data) => {
    const head = Buffer.alloc(8);
    head.writeUInt32BE(data.length, 0);
    head.write(tag, 4, 'ascii');
    const crc = Buffer.alloc(4);
    crc.writeUInt32BE(crc32(Buffer.concat([Buffer.from(tag, 'ascii'), data])) >>> 0);
    return Buffer.concat([head, data, crc]);
  };
  const head = Buffer.alloc(13);
  head.writeUInt32BE(width, 0);
  head.writeUInt32BE(height, 4);
  head.set([8, 2, 0, 0, 0], 8);
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', head),
    chunk('IDAT', deflateSync(rgb, { level: 9 })),
    chunk('IEND', Buffer.alloc(0)),
  ]);
}

const CRC_TABLE = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
function crc32(buf) {
  let c = 0xffffffff;
  for (const byte of buf) c = CRC_TABLE[(c ^ byte) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

await writeFile(OUT_PNG, toRgb(rgba));
console.log(`${OUT_PNG} — ${WIDTH}x${HEIGHT}, 24-bit, ${rows} suggestions`);
console.log(`${OUT_JPG} — same frame as JPEG`);
