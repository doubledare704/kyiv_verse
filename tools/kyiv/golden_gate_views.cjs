// With Vite running, use node tools/kyiv/golden_gate_views.cjs <output-directory>.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');

const views = [
  ['passage', -856, 107.7, -408, -873, 110, -397, 61],
  ['sirotkin', -745, 105, -430, -715, 114, -452, 62],
  ['yaroslaviv-val', -783, 106, -451, -769, 108, -459, 60],
  ['metro', -801, 107, -399, -818, 109, -387, 62],
  ['night', -870, 108, -415, -863, 110, -398, 56],
];

async function run() {
  assert(process.argv[2], 'Provide an output directory');
  const browser = await chromium.launch({ channel: 'chrome' });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 840 } });
    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));
    page.on('console', (m) => {
      if (m.type() === 'error') errors.push(m.text());
    });
    await page.route('**/src/main.ts*', async (route) => {
      const response = await route.fetch();
      const code = await response.text();
      assert(code.includes('loop.start();'));
      await route.fulfill({
        response,
        body: code.replace(
          'loop.start();',
          `
        const draw = pipeline.render.bind(pipeline);
        let bookmark;
        pipeline.render = frame => draw({...frame,...bookmark});
        window.square = {
          group: () => pipeline.scene.getObjectByName('golden_gate_frontages'),
          ready: () => !!vegetationRenderer && !stream.pending.size,
          view: ([name,x,y,z,a,b,c,fov]) => {
            player.reset({x,y,z},0);
            pipeline.setNight(name === 'night' ? 1 : 0);
            bookmark = {cameraPosition:{x,y,z},cameraLookAt:{x:a,y:b,z:c},cameraFov:fov};
          },
        };
        loop.start();`,
        ),
      });
    });
    await page.goto(process.env.BASE_URL || 'http://127.0.0.1:5173/');
    await page.waitForFunction(() => window.square?.ready() && square.group(), null, { timeout: 60000 });
    const stats = await page.evaluate(() => {
      const [masonry, windows] = square.group().children;
      const uv = windows.geometry.getAttribute('uv');
      return { blocks: masonry.count, panes: uv.count / 4, valid: uv.array.every((v) => v >= 0 && v <= 1) };
    });
    assert(stats.valid && stats.blocks > 0 && stats.panes > 0);
    console.log(stats);
    await page.addStyleTag({
      content: 'body * {visibility:hidden!important} body canvas:not([id]) {visibility:visible!important}',
    });
    await page.evaluate(() => square.view(['far', 0, 150, 0, -800, 110, -420, 55]));
    await page.waitForFunction(() => !square.group().visible);
    for (const view of views) {
      await page.evaluate((v) => square.view(v), view);
      await page.waitForFunction(() => square.group().visible && square.ready());
      await page.waitForTimeout(1200);
      await page.screenshot({ path: path.join(process.argv[2], view[0] + '.jpg'), quality: 92 });
    }
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}
run().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
