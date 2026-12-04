/** Quick visual spot-check at the widths where the earlier run showed layout issues. */
import { expect, test } from "@playwright/test";

const SHOTS = [
  { name: "spot-1366-overview", width: 1366, height: 768, path: "/overview" },
  { name: "spot-1280-overview", width: 1280, height: 720, path: "/overview" },
  { name: "spot-768-portfolio", width: 768, height: 1024, path: "/portfolio" },
  { name: "spot-2560-overview", width: 2560, height: 1440, path: "/overview" },
  { name: "spot-375-stock", width: 375, height: 812, path: "/stocks/RELIANCE" },
  { name: "spot-1366-risk", width: 1366, height: 768, path: "/risk" },
];

test("spot-check screenshots", async ({ browser }) => {
  test.setTimeout(180_000);
  for (const s of SHOTS) {
    const ctx = await browser.newContext({ viewport: { width: s.width, height: s.height } });
    const page = await ctx.newPage();
    await page.goto("/login");
    await page.getByLabel("Email").fill("demo@investos.app");
    await page.getByLabel("Password", { exact: true }).fill("Demo@12345");
    await page.getByRole("button", { name: "Sign in" }).click();
    await page.waitForURL("**/overview");
    await page.goto(s.path, { waitUntil: "networkidle" });
    await page.waitForTimeout(800);
    // The performance chart must actually draw a path
    if (s.path === "/overview") await expect(page.locator(".recharts-area-curve, .recharts-line-curve").first()).toBeVisible();
    await page.screenshot({ path: `screenshots/${s.name}.png`, fullPage: s.width < 1024 });
    await ctx.close();
  }
});
