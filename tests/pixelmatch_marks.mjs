// node pixelmatch_marks.mjs INDEX_JS < PAIRS > MARKS
// Runs pixelmatch on many pairs of pictures: for each, width and height in 32 bits and then both as RGBA. The answer is a byte for each pixel: 0 the same for it, 2 an edge that is smoothed in another way, 3 wrong.
import {readFileSync, writeSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const {default: pixelmatch} = await import(pathToFileURL(process.argv[2]));
const all = readFileSync(0);
const out = [];
for (let at = 0; at < all.length;) {
    const w = all.readUInt32LE(at), h = all.readUInt32LE(at + 4), n = 4 * w * h;
    at += 8;
    const one = new Uint8Array(all.subarray(at, at + n)), two = new Uint8Array(all.subarray(at + n, at + 2 * n));
    at += 2 * n;
    const drawn = new Uint8Array(n);
    pixelmatch(one, two, drawn, w, h, {threshold: 0.1, alpha: 0, aaColor: [0, 0, 1], diffColor: [0, 0, 2]});
    const marks = Buffer.alloc(w * h);
    for (let i = 0; i < w * h; i++) marks[i] = drawn[4 * i] === 255 ? 0 : 1 + drawn[4 * i + 2];
    out.push(marks);
}
let bytes = Buffer.concat(out);
while (bytes.length) bytes = bytes.subarray(writeSync(1, bytes));
