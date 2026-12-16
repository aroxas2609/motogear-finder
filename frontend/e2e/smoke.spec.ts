import { expect, test } from "@playwright/test";

/**
 * End-to-end smoke journey.
 * Requires backend (8000) and frontend (3000) to be running.
 * Does not fabricate retailer prices — asserts UI behaviour only.
 */
test("homepage search journey", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("banner").getByText("MotoGear")).toBeVisible();
  await expect(page.getByPlaceholder(/Search brand/i)).toBeVisible();

  await page.getByPlaceholder(/Search brand/i).fill("Shoei NXR2");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page).toHaveURL(/\/search\?q=/);
  await expect(page.getByRole("heading", { name: /Search results/i })).toBeVisible();
});
