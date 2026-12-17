// Rasterise SVG files to PNG with headless Chromium. Used by render_demo_art.py.
const fs = require("fs");
const { chromium } = require("playwright");

(async () => {
  const manifest = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const browser = await chromium.launch();
  const page = await browser.newPage({
    viewport: { width: manifest.width, height: manifest.height },
    deviceScaleFactor: 1.5,
  });
  for (const job of manifest.jobs) {
    const markup = fs.readFileSync(job.svg, "utf8");
    await page.setContent(`<html><body style="margin:0">${markup}</body></html>`);
    await page.locator("svg").screenshot({ path: job.png });
    console.log(`wrote ${job.png}`);
  }
  await browser.close();
})();
