import { prepareZXingModule, readBarcodes } from "../.qr-build/node_modules/zxing-wasm/dist/es/reader/index.js";
prepareZXingModule({ overrides: {locateFile: () => new URL("./reader.wasm",import.meta.url).href} });
export async function read(pixels) {
  const results = await readBarcodes(pixels, {formats:["QRCode"],tryHarder:true,tryInvert:true,tryRotate:true,tryDownscale:true,maxNumberOfSymbols:12});
  return results.filter(r=>r.isValid!==false).map(r=>r.text);
}
