// Run after env_screenshots.cjs <source> '' seasons.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const cameras = require('./baseline_cameras.json');

async function main(source, out) {
  assert(source && out, 'Expected source and output directories');
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ channel: 'chrome' });
  try {
    const page = await browser.newPage({ viewport: { width: 2000, height: 900 } });
    for (let i = 0; i < cameras.length; i += 5) {
      const group = cameras.slice(i, i + 5);
      const rows = [];
      for (const camera of group) {
        rows.push(`<h2>${camera.id.slice(0, 2)} &nbsp; ${camera.name}</h2>`);
        for (const light of ['day', 'night']) {
          for (const season of ['spring', 'summer', 'autumn', 'winter']) {
            const name = `${camera.id}_${season}_${light}.jpg`;
            const file = path.join(source, name);
            const image = fs.readFileSync(file).toString('base64');
            rows.push(`<div>${season} · ${light}<img src="data:image/jpeg;base64,${image}"></div>`);
            if (camera.id.startsWith('08_') ||
                (season === camera.season && light === (camera.night ? 'night' : 'day'))) {
              fs.copyFileSync(file, path.join(out, name));
            }
          }
        }
      }
      await page.setContent(`<style>
        body { background:#141e32; color:#e3edf8; display:grid; grid-template-columns:repeat(4,1fr);
          margin:20px; gap:12px; font:18px system-ui; text-transform:capitalize }
        h2 { grid-column:1/-1; font-size:25px; margin:12px 0 0; text-transform:none }
        img { width:100%; display:block; margin-top:6px }
      </style>${rows.join('')}`);
      const brightness = await page.evaluate(async () => {
        const context = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
        return Promise.all([...document.images].map(async image => {
          await image.decode();
          context.drawImage(image, 0, 0, 150, 98);
          const { data } = context.getImageData(0, 0, 150, 98);
          let total = 0;
          for (let j = 0; j < data.length; j += 4) {
            total += 0.2126 * data[j] + 0.7152 * data[j + 1] + 0.0722 * data[j + 2];
          }
          return total / (data.length / 4);
        }));
      });
      for (let j = 0; j < brightness.length; j++) {
        if (j % 8 < 4) assert(brightness[j] > brightness[j + 4], `Expected brighter daytime image at index ${i * 8 + j}`);
      }
      const range = group[0].id.slice(0, 2) + '-' + group.at(-1).id.slice(0, 2);
      await page.screenshot({ path: path.join(out, `matrix_${range}.jpg`), fullPage: true, quality: 90 });
    }
  } finally {
    await browser.close();
  }
}

main(process.argv[2], process.argv[3]).catch(error => { console.error(error); process.exitCode = 1; });
