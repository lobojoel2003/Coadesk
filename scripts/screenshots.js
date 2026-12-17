// Capture the README screenshots from a running Coadesk loaded with the demo.
//
//   python manage.py seed_demo --flush --password demo-pass-2026
//   python manage.py runserver 8765
//   node scripts/screenshots.js http://127.0.0.1:8765 docs/images demo-pass-2026
//
// Needs Node.js with Playwright and Chromium.
const path = require("path");
const { chromium } = require("playwright");

const base = (process.argv[2] || "http://127.0.0.1:8765").replace(/\/$/, "");
const outDir = process.argv[3] || "docs/images";
const password = process.argv[4] || "demo-pass-2026";
const scale = Number(process.env.SCALE || 2);

async function shot(page, name, options = {}) {
  const file = path.join(outDir, `${name}.png`);
  await page.waitForTimeout(options.wait || 400);
  if (options.selector) {
    await page.locator(options.selector).first().screenshot({ path: file });
  } else {
    await page.screenshot({ path: file, fullPage: Boolean(options.fullPage) });
  }
  console.log(`wrote ${file}`);
}

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1360, height: 900 }, deviceScaleFactor: scale });
  const page = await context.newPage();

  // Public pages -----------------------------------------------------------
  await page.goto(`${base}/`);
  await page.waitForSelector(".leaflet-interactive");
  await shot(page, "home");

  await page.goto(`${base}/apply/`);
  await page.waitForSelector(".leaflet-interactive");
  await page.selectOption("#id_property", { label: "41 Church Street" });
  await page.dispatchEvent("#id_property", "change");
  await page.fill("#id_project_summary", "Replace the windows on the side elevation; the bottom sashes are rotted.");
  await page.selectOption("#id_items-0-work_type", { label: "Windows" });
  await page.selectOption("#id_items-0-action", "replace");
  await page.selectOption("#id_items-0-elevation", "side");
  await page.fill("#id_items-0-existing_material", "wood, 2-over-2");
  await page.fill("#id_items-0-proposed_material", "wood, 2-over-2");
  await page.check("#id_items-0-in_kind");
  await page.check("#id_items-0-visible_from_street");
  await page.fill("#id_items-0-description", "Three 2-over-2 wood windows on the south side with rotted bottom rails.");
  await page.waitForSelector("[data-guidance] .verdict");
  await page.waitForTimeout(800);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.locator("[data-items]").scrollIntoViewIfNeeded();
  await page.evaluate(() => window.scrollBy(0, -260));
  await shot(page, "apply-guidance", { wait: 600 });

  await page.goto(`${base}/guidelines/2.3/`);
  await shot(page, "guideline-section");

  await page.goto(`${base}/decisions/?q=vinyl+windows`);
  await shot(page, "decision-archive");

  await page.goto(`${base}/properties/`);
  await page.waitForSelector(".leaflet-interactive");
  await shot(page, "district-map");

  await page.goto(`${base}/guidelines/`);
  await shot(page, "guidelines");

  // Staff pages ------------------------------------------------------------
  await page.goto(`${base}/accounts/login/`);
  await page.fill("#id_username", "staff");
  await page.fill("#id_password", password);
  await Promise.all([page.waitForNavigation(), page.click("button[type=submit]")]);
  await shot(page, "staff-dashboard");

  await page.goto(`${base}/staff/applications/?status=open`);
  const firstLink = page.locator("a.row-link", { hasText: "7 Water Street" }).first();
  await Promise.all([page.waitForNavigation(), firstLink.click()]);
  await shot(page, "staff-application");
  await page.locator("#report").scrollIntoViewIfNeeded();
  await page.evaluate(() => window.scrollBy(0, -90));
  await shot(page, "staff-report", { wait: 300 });

  await page.goto(`${base}/staff/applications/?status=all&q=29+Church`);
  await Promise.all([page.waitForNavigation(), page.locator("a.row-link").first().click()]);
  await page.goto(page.url() + "certificate/");
  await page.addStyleTag({ content: ".site-header { position: static !important; }" });
  await shot(page, "certificate", { selector: ".certificate" });

  await page.goto(`${base}/staff/meetings/`);
  await Promise.all([page.waitForNavigation(), page.locator("a.title").first().click()]);
  await shot(page, "meeting");

  await browser.close();
})();
