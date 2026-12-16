import { writeFile } from 'node:fs/promises';
import { setTimeout as pause } from 'node:timers/promises';
import { chromium } from 'playwright';

const output = process.argv[2];
if (!output) throw new Error('Provide an output JSON path.');
const origin = process.env.BASE_URL || 'http://127.0.0.1:5087';
const viewport = { width: 390, height: 844 };
const browser = await chromium.launch({
  executablePath: process.env.PLAYWRIGHT_EXECUTABLE || undefined,
  args: ['--disable-dev-shm-usage', '--use-mock-keychain'],
});
const samples = [];
const profile = { viewport, isMobile: true, hasTouch: true, deviceScaleFactor: 3 };
try {
  const context = await browser.newContext(profile);
  const page = await context.newPage();
  async function visit(index) {
    const id = `seed-${String(index + 1).padStart(3, '0')}`;
    const utc = new Date().toISOString();
    const response = await page.goto(`${origin}/refund-status/${id}`, { waitUntil: 'load', timeout: 5000 });
    if (response?.status() !== 200 ||
        (await page.locator('#refund-state').textContent({ timeout: 3000 })) !== 'Issued') {
      throw new Error(`Unexpected refund page for ${id}`);
    }
    await page.waitForFunction(
      () => performance.getEntriesByType('navigation')[0]?.loadEventEnd > 0,
      undefined, { timeout: 3000 },
    );
    return {
      utc, id, ...await page.evaluate(() => {
        const nav = performance.getEntriesByType('navigation')[0];
        if (window.innerWidth !== 390 || navigator.maxTouchPoints < 1 ||
            document.documentElement.scrollWidth > window.innerWidth) {
          throw new Error('Mobile viewport or page width check failed.');
        }
        return {
          ttfb_ms: nav.responseStart - nav.startTime,
          dcl_ms: nav.domContentLoadedEventEnd - nav.startTime,
          load_ms: nav.loadEventEnd - nav.startTime,
        };
      }),
    };
  }
  await visit(0); // Warm the browser and first connection outside the sample.
  for (let i = 1; i <= 24; i++) {
    samples.push(await visit(i));
    await pause(350);
  }
  const metrics = {};
  for (const key of ['ttfb_ms', 'dcl_ms', 'load_ms']) {
    const ordered = samples.map((sample) => sample[key]).sort((a, b) => a - b);
    metrics[key] = {
      median: (ordered[11] + ordered[12]) / 2,
      p95: ordered[Math.ceil(0.95 * ordered.length) - 1],
    };
  }
  await writeFile(output, JSON.stringify({ chromium: browser.version(), profile, samples, metrics }, null, 2) + '\n');
} finally {
  await browser.close();
}
