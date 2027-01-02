const fs = require('node:fs');
const path = require('node:path');
// Puppeteer creates browser profiles here but not the directory itself.
const temporaryDirectory = process.env.PUPPETEER_TMP_DIR || path.join(__dirname, '.runtime', 'cache', 'puppeteer-tmp');
fs.mkdirSync(temporaryDirectory, { recursive: true });
module.exports = {
  cacheDirectory: path.join(__dirname, '.runtime', 'cache', 'puppeteer'),
  temporaryDirectory,
  'chrome-headless-shell': { skipDownload: true },
  firefox: { skipDownload: true },
};
