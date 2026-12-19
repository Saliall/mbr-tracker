const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const assert = require("node:assert/strict");
const { pathToFileURL } = require("node:url");
(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM || undefined});
  try {
    const page = await browser.newPage({
      viewport: { width: 1440, height: 1000 },
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(pathToFileURL("dist/index.html").href);
    const button = (name) => page.getByRole("button", { name, exact: true });
    const click = (name) => button(name).click({ timeout: 3000 });
    const snap = async (name) => {
      await page.waitForTimeout(220);
      await page.screenshot({ path: `screens/${name}.png` });
    };
    await page.waitForSelector("tbody tr");
    await snap("overview");
    await click("Expand chart");
    await page.locator(".plot").hover();
    await page.waitForSelector(".tip");
    await page.keyboard.press("Escape");
    await click("Filters");
    await page.locator("form select").first().selectOption("BTN");
    await snap("filters");
    await click("Apply filters");
    await page.waitForSelector(".applied");
    assert.equal(await page.locator(".value").first().innerText(), "2,496");
    await click("Clear all");
    await click("View all");
    await snap("rush");
    await click("Frequency");
    await page.locator('aside [title="Hands"]').click();
    await snap("hands");
    await click("Net won");
    await page.locator(".search input").fill("BR4278612950");
    assert.equal(await page.locator("tbody tr").count(), 1);
    await page.locator("tbody tr").first().click();
    // The browser demo does not fabricate a replay for generated summary rows.
    await page.getByText("Recorded hand histories are available in the desktop app.").waitFor();
    await snap("replayer");
    await click("Settings");
    await snap("settings");
    await click("Import hands");
    await page.waitForSelector("[role=dialog]");
    await page.keyboard.press("Escape");
    await click("Overview");
    await page.setViewportSize({ width: 1280, height: 720 });
    await snap("compact");
    await page.setViewportSize({ width: 390, height: 844 });
    await click("Menu");
    await click("Rush");
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth),
      390,
    );
    assert.deepEqual(errors, []);
    console.log("Browser smoke tests passed");
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
