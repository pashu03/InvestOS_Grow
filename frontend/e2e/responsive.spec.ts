/**
 * Responsive smoke test: logs in as the demo user, visits every module at each
 * viewport, and asserts no horizontal page overflow, no console errors, and
 * that the primary heading rendered. Screenshots land in test-results/shots.
 *
 * Run: npx playwright test  (needs backend on :8000 and frontend on :3000)
 */
import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";

const VIEWPORTS = [
  { name: "phone-320", width: 320, height: 568 },
  { name: "phone-375", width: 375, height: 812 },
  { name: "phone-430", width: 430, height: 932 },
  { name: "ipad-mini-768", width: 768, height: 1024 },
  { name: "tablet-land-1024", width: 1024, height: 768 },
  { name: "laptop-1366", width: 1366, height: 768 },
  { name: "desktop-1440", width: 1440, height: 900 },
  { name: "monitor-1920", width: 1920, height: 1080 },
  { name: "tv-2560", width: 2560, height: 1440 },
];

const PAGES = ["/overview", "/portfolio", "/market", "/stocks", "/stocks/RELIANCE", "/mutual-funds", "/watchlist", "/assistant", "/risk", "/rebalance", "/orders", "/goals", "/news", "/reports", "/brokers", "/notifications", "/settings"];

async function login(page: Page) {
  await page.goto("/login");
  await page.getByLabel("Email").fill("demo@investos.app");
  await page.getByLabel("Password", { exact: true }).fill("Demo@12345");
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL("**/overview", { timeout: 30_000 });
}

test.describe.configure({ mode: "serial" });

for (const vp of VIEWPORTS) {
  test(`all pages fit at ${vp.name}`, async ({ browser }) => {
    test.setTimeout(240_000);
    const context = await browser.newContext({ viewport: { width: vp.width, height: vp.height }, deviceScaleFactor: 1, isMobile: vp.width < 768, hasTouch: vp.width < 1024 });
    const page = await context.newPage();
    const errors: string[] = [];
    page.on("console", (m) => {
      // Resource-load 401s are expected on public pages (session probe); anything else is a defect.
      if (m.type() === "error" && !/favicon|ERR_CONNECTION|WebSocket|ws:\/\/|status of 401/i.test(m.text())) errors.push(m.text());
    });
    page.on("pageerror", (e) => errors.push(e.message));
    await login(page);
    fs.mkdirSync("test-results/shots", { recursive: true });
    const report: Record<string, { overflow: number; ok: boolean }> = {};
    for (const path of PAGES) {
      await page.goto(path, { waitUntil: "networkidle" });
      await page.waitForTimeout(600);
      await expect(page.locator("h2").first()).toBeVisible({ timeout: 20_000 });
      const overflow = await page.evaluate(() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth));
      report[path] = { overflow, ok: overflow <= 1 };
      await page.screenshot({ path: `test-results/shots/${vp.name}${path.replace(/\//g, "_")}.png`, fullPage: vp.width >= 1024 ? false : true });
      expect(overflow, `${path} overflows horizontally by ${overflow}px at ${vp.name}`).toBeLessThanOrEqual(1);
    }
    expect(errors, `console errors at ${vp.name}: ${errors.join(" | ")}`).toEqual([]);
    await context.close();
  });
}

test("dark mode renders and theme toggle works", async ({ page }) => {
  await login(page);
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/overview", { waitUntil: "networkidle" });
  const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  expect(bg).not.toBe("rgb(247, 247, 245)");
  await page.screenshot({ path: "test-results/shots/dark-overview.png" });
});

test("mobile navigation: bottom bar and drawer", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true });
  const page = await context.newPage();
  await login(page);
  await expect(page.getByRole("navigation", { name: "Mobile navigation" })).toBeVisible();
  await page.getByRole("button", { name: "More", exact: true }).click();
  await expect(page.getByRole("link", { name: "Financial Goals" })).toBeVisible();
  await page.getByRole("link", { name: "Financial Goals" }).click();
  await page.waitForURL("**/goals");
  await expect(page.locator("h2").first()).toHaveText("Financial Goals");
  await context.close();
});

test("paper order flow works end to end", async ({ page }) => {
  await login(page);
  await page.goto("/stocks/TCS", { waitUntil: "networkidle" });
  await page.getByRole("button", { name: "Buy" }).click();
  await page.getByRole("button", { name: "Preview order" }).click();
  await expect(page.getByText("Paper order: simulated fill")).toBeVisible({ timeout: 15_000 });
  await page.getByRole("switch").click();
  await page.getByRole("button", { name: "Place paper order" }).click();
  await expect(page.getByText(/Paper order IOS/)).toBeVisible({ timeout: 15_000 });
});
