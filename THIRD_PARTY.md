# Third party software

The file `custom_components/matter_keeper/qr.js` is a bundled, minified ES module built from [jsQR](https://github.com/cozmo/jsQR) 1.4.0, distributed under the [Apache License 2.0](custom_components/matter_keeper/jsqr-LICENSE.txt). The transformation changes module format and whitespace and minifies identifiers. The upstream decoder runs entirely in the browser.

Reproduce from the repository root with Node and npm installed.

```sh
mkdir -p .qr-build
npm install --prefix .qr-build --ignore-scripts --no-audit --no-fund jsqr@1.4.0 esbuild@0.27.2
.qr-build/node_modules/.bin/esbuild .qr-build/node_modules/jsqr/dist/jsQR.js --bundle --format=esm --minify --outfile=custom_components/matter_keeper/qr.js
```

## ZXing reader

The browser uses [zxing-wasm](https://github.com/Sec-ant/zxing-wasm) 3.1.9 under the [MIT license](custom_components/matter_keeper/zxing-LICENSE.txt). Its reader is compiled from [ZXing-C++](https://github.com/zxing-cpp/zxing-cpp) under the [Apache License 2.0](custom_components/matter_keeper/zxing-cpp-LICENSE.txt). Only the reader is included. The bundle has a local module URL for the WebAssembly binary and replaces the unused CDN default with the same local URL.

Run `sh tools/build-reader.sh` from the repository root with Node, npm and Python installed. The wrapper is in `tools/reader.js`.
