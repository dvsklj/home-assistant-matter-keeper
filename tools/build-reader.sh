#!/bin/sh
set -eu
dest=custom_components/matter_keeper
npm install --prefix .qr-build --ignore-scripts --no-audit --no-fund --save-exact zxing-wasm@3.1.9 esbuild@0.27.2
.qr-build/node_modules/.bin/esbuild tools/reader.js --bundle --format=esm --minify --outfile="$dest/reader.js"
python3 - <<'PY'
from pathlib import Path
import re
path = Path("custom_components/matter_keeper/reader.js")
text, count = re.subn(r"`https://fastly\.jsdelivr\.net/npm/zxing-wasm@[^`]+`", 'new URL("./reader.wasm",import.meta.url).href', path.read_text())
assert count == 1 and "https://" not in text
path.write_text(text)
PY
cp .qr-build/node_modules/zxing-wasm/dist/reader/zxing_reader.wasm "$dest/reader.wasm"
cp .qr-build/node_modules/zxing-wasm/LICENSE "$dest/zxing-LICENSE.txt"
