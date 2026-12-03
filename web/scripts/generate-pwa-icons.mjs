import { readFile, writeFile } from "node:fs/promises";
import sharp from "sharp";

const source = await readFile(new URL("../public/icons/ratefreak.svg", import.meta.url));
for (const size of [192, 512]) {
  await sharp(source).resize(size, size).png().toFile(new URL(`../public/icons/ratefreak-${size}.png`, import.meta.url).pathname);
}
// Artwork fits within the central 80%-diameter maskable safe circle.
await sharp(source).resize(512, 512).png().toFile(new URL("../public/icons/ratefreak-maskable-512.png", import.meta.url).pathname);
await sharp(source).resize(180, 180).png().toFile(new URL("../app/apple-icon.png", import.meta.url).pathname);

const png = await sharp(source).resize(32, 32).png().toBuffer();
const ico = Buffer.alloc(22);
ico.writeUInt16LE(1, 2);
ico.writeUInt16LE(1, 4);
ico[6] = 32; ico[7] = 32;
ico.writeUInt16LE(1, 10);
ico.writeUInt16LE(32, 12);
ico.writeUInt32LE(png.length, 14);
ico.writeUInt32LE(22, 18);
await writeFile(new URL("../app/favicon.ico", import.meta.url), Buffer.concat([ico, png]));
