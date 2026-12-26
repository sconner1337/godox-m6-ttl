// Takes Godox's own firmware file and adds the film-TTL patch to it, in the browser. Nothing is uploaded.
// md5, readTrailer and unzip are from https://github.com/Rotor-Pro/it30pro-analog (PolyForm Noncommercial 1.0.0).
'use strict';
const FW = { PAYLOAD: 0xA8000, MAGIC: [0xAA, 0x55, 0x66, 0x99, 0x77, 0x88, 0x22, 0x33] };

// ---- MD5 (the trailer of a Godox firmware file carries one, and the updater checks it)

function md5(bytes) {
  const S = [7, 12, 17, 22, 5, 9, 14, 20, 4, 11, 16, 23, 6, 10, 15, 21];
  const n = bytes.length, total = (((n + 8) >>> 6) + 1) * 64;
  const m = new Uint8Array(total), dv = new DataView(m.buffer), w = new Int32Array(16);
  m.set(bytes);
  m[n] = 0x80;
  dv.setUint32(total - 8, (n * 8) >>> 0, true);
  dv.setUint32(total - 4, Math.floor(n / 0x20000000), true);
  let a0 = 0x67452301, b0 = 0xEFCDAB89 | 0, c0 = 0x98BADCFE | 0, d0 = 0x10325476;
  for (let o = 0; o < total; o += 64) {
    for (let i = 0; i < 16; i++) w[i] = dv.getInt32(o + 4 * i, true);
    let a = a0, b = b0, c = c0, d = d0;
    for (let i = 0; i < 64; i++) {
      let f, g;
      if (i < 16) { f = (b & c) | (~b & d); g = i; }
      else if (i < 32) { f = (d & b) | (~d & c); g = (5 * i + 1) & 15; }
      else if (i < 48) { f = b ^ c ^ d; g = (3 * i + 5) & 15; }
      else { f = c ^ (b | ~d); g = (7 * i) & 15; }
      f = (f + a + MD5_K[i] + w[g]) | 0;
      a = d; d = c; c = b;
      const s = S[(i >> 4) * 4 + (i & 3)];
      b = (b + ((f << s) | (f >>> (32 - s)))) | 0;
    }
    a0 = (a0 + a) | 0; b0 = (b0 + b) | 0; c0 = (c0 + c) | 0; d0 = (d0 + d) | 0;
  }
  const out = new Uint8Array(16);
  new DataView(out.buffer).setInt32(0, a0, true);
  new DataView(out.buffer).setInt32(4, b0, true);
  new DataView(out.buffer).setInt32(8, c0, true);
  new DataView(out.buffer).setInt32(12, d0, true);
  return out;
}
const MD5_K = Int32Array.from({ length: 64 }, (_, i) => Math.floor(Math.abs(Math.sin(i + 1)) * 4294967296) | 0);
const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');

// ---- the file

/** The trailer of a Godox firmware file: { payload length, name } or null. Checks the end mark and the MD5. */
function readTrailer(bytes) {
  const n = bytes.length;
  if (n < 26 || FW.MAGIC.some((b, i) => bytes[n - 8 + i] !== b)) return null;
  const nameLen = bytes[n - 10] | (bytes[n - 9] << 8), cut = n - (nameLen + 26);
  if (cut <= 0) return null;
  if (hex(md5(bytes.subarray(0, cut))) !== hex(bytes.subarray(cut, cut + 16))) return null;
  let name = '';
  for (let i = cut + 16; i < cut + 16 + nameLen && bytes[i]; i++) name += String.fromCharCode(bytes[i]);
  return { payload: cut, name };
}

/** The firmware files (*.bin) in a zip archive, unpacked: [{ name, bytes }]. Godox's archives hold one, beside a PDF. */
async function unzip(bytes) {
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength), found = [];
  let end = bytes.length - 22;
  while (end >= 0 && dv.getUint32(end, true) !== 0x06054B50) end--;              // the end of the central directory
  if (end < 0) throw new Error('not a zip archive');
  let at = dv.getUint32(end + 16, true);
  for (let n = dv.getUint16(end + 10, true); n > 0 && dv.getUint32(at, true) === 0x02014B50; n--) {
    const method = dv.getUint16(at + 10, true), packed = dv.getUint32(at + 20, true), local = dv.getUint32(at + 42, true);
    const nameLen = dv.getUint16(at + 28, true), name = new TextDecoder().decode(bytes.subarray(at + 46, at + 46 + nameLen));
    if (/\.bin$/i.test(name)) {
      const from = local + 30 + dv.getUint16(local + 26, true) + dv.getUint16(local + 28, true), data = bytes.subarray(from, from + packed);
      if (method === 0) found.push({ name: name.split('/').pop(), bytes: data.slice() });
      else if (method === 8) found.push({ name: name.split('/').pop(), bytes: new Uint8Array(
        await new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer()) });
    }
    at += 46 + nameLen + dv.getUint16(at + 30, true) + dv.getUint16(at + 32, true);
  }
  return found;
}

// ---- the patch

/** Stock file in, finished file out. Throws unless the result is, byte for byte, the published build. */
function applyPatch(stock, p) {
  if (hex(md5(stock)) !== p.stock_md5) throw new Error('not the stock file ' + p.name);
  const out = stock.slice();
  for (const [at, b64] of p.writes) out.set(Uint8Array.from(atob(b64), c => c.charCodeAt(0)), at);
  out.set(md5(out.subarray(0, FW.PAYLOAD)), FW.PAYLOAD);
  if (hex(md5(out)) !== p.patched_md5) throw new Error('the result is not the published build; nothing was made');
  return out;
}

/** Whatever was dropped: { patch, bytes } for a stock file we know, else { problem }. */
async function look(bytes) {
  if (bytes[0] === 0x50 && bytes[1] === 0x4B) {
    let inside = [];
    try { inside = await unzip(bytes); } catch (e) { }
    if (inside.length !== 1) return { problem: 'There is no single firmware file in this zip.' };
    bytes = inside[0].bytes;
  }
  const sum = hex(md5(bytes)), all = Object.values(PATCHES);
  if (all.some(p => p.patched_md5 === sum)) return { problem: 'This file already has the patch in it. It is ready for G3.' };
  const patch = all.find(p => p.stock_md5 === sum);
  if (patch) return { patch, bytes };
  const t = readTrailer(bytes);
  return { problem: t ? `This is a Godox firmware (${t.name}), but not one of the two versions the patch was made for.` : "This is not a Godox firmware file, or the download is damaged." };
}
