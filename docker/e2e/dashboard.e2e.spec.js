const { test, expect } = require("@playwright/test");

const DASHBOARD_URL = "/dashboard";


test("dashboard loads and renders at least one chart container", async ({ page }) => {
  await page.goto(DASHBOARD_URL, { waitUntil: "domcontentloaded" });
  await expect(page.locator(".layout .react-grid-item").first()).toBeVisible({ timeout: 90000 });
});
