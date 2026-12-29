// Only pixel buffers enter the decoders. No photo leaves this browser.
import jsQR from "./qr.js";
const multiple = "Several Matter labels found. Tap the one you want in the photo.";
const hint = "Tap the centre of the QR in the photo to zoom in and retry.";
const pause = () => new Promise((resolve) => setTimeout(resolve, 0));

function one(values) {
  const codes = [...new Set(values.map((x) => x?.trim()).filter((x) => x?.startsWith("MT:")))];
  if (codes.length > 1) throw Error(multiple);
  return codes[0];
}

function pixels(source, x, y, w, h, limit) {
  const c = document.createElement("canvas");
  const scale = Math.min(1, limit / Math.max(w, h));
  c.width = Math.max(1, Math.round(w * scale));
  c.height = Math.max(1, Math.round(h * scale));
  try {
    const ctx = c.getContext("2d", { willReadFrequently: true });
    ctx.fillStyle = "white";
    ctx.fillRect(0, 0, c.width, c.height);
    ctx.drawImage(source, x, y, w, h, 0, 0, c.width, c.height);
    return ctx.getImageData(0, 0, c.width, c.height);
  } finally {
    c.width = c.height = 0;
  }
}

let detector;
let nativeStalled = false;
async function decode(image, fallback = true) {
  let hits = [];
  if (!nativeStalled && typeof BarcodeDetector !== "undefined") {
    let timer;
    try {
      detector ??= new BarcodeDetector({ formats: ["qr_code"] });
      // Some browsers expose detect() but never settle its promise. Don't
      // block the local decoders or repeat that wait on every crop and frame.
      const timeout = new Promise((resolve) => {
        timer = setTimeout(() => {
          nativeStalled = true;
          detector = undefined;
          resolve([]);
        }, 1000);
      });
      const results = await Promise.race([detector.detect(image), timeout]);
      hits = results.map((hit) => hit.rawValue);
    } catch {
      /* Unsupported native detector. */
    } finally {
      clearTimeout(timer);
    }
  }
  try {
    const { read } = await import("./reader.js");
    hits.push(...(await read(image)));
  } catch {
    /* Some webviews disable WebAssembly. */
  }
  const code = one(hits);
  if (code || !fallback) return code;
  const { data, width, height } = image;
  try {
    return one([jsQR(data, width, height, { inversionAttempts: "attemptBoth" })?.data]);
  } catch {
    return undefined;
  }
}

function sharpen(image) {
  const { data, width, height } = image;
  const gray = new Uint8Array(width * height);
  for (let i = 0; i < gray.length; i++)
    gray[i] = (data[4 * i] + 2 * data[4 * i + 1] + data[4 * i + 2]) >> 2;
  for (let i = width + 1; i < gray.length - width - 1; i++) {
    const edge = 4 * gray[i] - gray[i - 1] - gray[i + 1] - gray[i - width] - gray[i + width];
    const value = (gray[i] - 128) * 1.6 + 128 + edge;
    data[4 * i] = data[4 * i + 1] = data[4 * i + 2] = value;
  }
  return image;
}

export async function openPhoto(file) {
  if (!file || file.size > 24000000 || !file.type.startsWith("image/"))
    throw Error("Choose one photo under 24 MB.");
  let source;
  try {
    source = await createImageBitmap(file);
  } catch {
    const url = URL.createObjectURL(file);
    try {
      source = new Image();
      source.src = url;
      await source.decode();
    } catch {
      throw Error("Cannot open this format. Try a JPEG or a screenshot of the label.");
    } finally {
      URL.revokeObjectURL(url);
    }
  }
  const { width: w, height: h } = source;
  if (!w || !h || w * h > 50000000) {
    source.close?.();
    throw Error("Crop this photo below 50 megapixels and try again.");
  }
  return source;
}

export async function photoCode(source, active, focus) {
  const { width: w, height: h } = source;
  const region = (cx, cy, W, H, limit) =>
    pixels(
      source,
      Math.min(w - W, Math.max(0, cx * w - W / 2)),
      Math.min(h - H, Math.max(0, cy * h - H / 2)),
      W,
      H,
      limit,
    );
  if (focus) {
    for (const fraction of [0.36, 0.16, 0.68]) {
      if (!active()) return;
      const side = Math.min(w, h) * fraction;
      const crop = region(focus.x, focus.y, side, side, 1300);
      const code = (await decode(crop)) || (await decode(sharpen(crop)));
      if (code) return code;
      await pause();
    }
    throw Error("Try a sharper photo with just one label, or paste its MT: text.");
  }
  const full = region(0.5, 0.5, w, h, 2100);
  const first = await decode(full);
  if (first) return first;
  if (!active()) return;
  const enhanced = await decode(sharpen(full), false);
  if (enhanced) return enhanced;
  // Search overlapping sections at the original resolution for tiny print.
  const values = [];
  for (const y of [0.5, 0.23, 0.77])
    for (const x of [0.5, 0.23, 0.77]) {
      await pause();
      if (!active()) return;
      const value = await decode(region(x, y, w * 0.46, h * 0.46, 1700), x === 0.5 && y === 0.5);
      if (value) values.push(value);
    }
  const code = one(values);
  if (code) return code;
  throw Error(hint);
}

export async function frameCode(video) {
  const { videoWidth: w, videoHeight: h } = video;
  if (!w || !h) return;
  const a = Math.min(w, h);
  return decode(pixels(video, (w - a) / 2, (h - a) / 2, a, a, 950));
}
