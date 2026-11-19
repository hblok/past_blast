#!/usr/bin/env bash
# OPTIONAL: headless Chromium for the port's browser checks (port_kit/js/browser.mjs, browser_smoke.mjs). Installs Playwright into vendor/node-tools (gitignored) and downloads the Chromium
# headless shell to ~/.cache/ms-playwright (~100 MB; skipped when that version is already cached). No root and no apt packages needed in the Another World container.
# Software GL only (no GPU): use it for console errors, pixels, audio smoke and RELATIVE timing. The checks skip with exit 2 / SKIPPED when Playwright is missing.
# PLAYWRIGHT_VERSION=1.65.0 scripts/setup_browser.sh to pin; prints the PW= value if you want to export it (browser.mjs also finds vendor/node-tools by itself).
set -euo pipefail
V=$(cd "$(dirname "$0")/.." && pwd)/vendor/node-tools; mkdir -p "$V"; cd "$V"
[ -f package.json ] || npm init -y >/dev/null
npm install --silent "playwright@${PLAYWRIGHT_VERSION:-latest}"
npx --no-install playwright install chromium-headless-shell
echo "PW=$V/node_modules/playwright"
node -e "require('$V/node_modules/playwright').chromium.launch({args:['--no-sandbox']}).then(b=>b.close()).then(()=>console.log('chromium launches'))"
