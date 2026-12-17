import { expect, test } from "@playwright/test";

for (const [width, height] of [
  [1440, 900],
  [1366, 768],
  [1280, 720],
  [1024, 768],
  [390, 844],
  [320, 640],
]) {
  test("landing and illustrated map at " + width + " × " + height, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/");
    await page.evaluate(() => document.fonts.ready);
    const loaded = await page.evaluate(() =>
      [...document.fonts].filter((font) => font.status === "loaded").map((font) => font.family),
    );
    for (const family of ["Atkinson", "Newsreader"])
      expect(loaded.some((name) => name.includes(family))).toBeTruthy();
    await expect(page.getByRole("img")).toHaveJSProperty("complete", true);
    expect(
      await page.getByRole("img").evaluate((image) => (image as HTMLImageElement).naturalWidth),
    ).toBeGreaterThan(0);
    expect(await page.evaluate(() => document.body.scrollWidth)).toBeLessThanOrEqual(width);
    const sections = page.locator("main > section");
    await expect(sections).toHaveCount(3);
    for (const size of await sections.evaluateAll((items) =>
      items.map((item) => item.clientHeight),
    ))
      expect(size).toBeGreaterThanOrEqual(height);
    if (width < 760) {
      const menu = page.getByRole("button", { name: "Buka menu" });
      await menu.press("Enter");
      await page.keyboard.press("Tab");
      await expect(page.getByRole("link", { name: "Peta air" })).toBeFocused();
      await page.keyboard.press("Escape");
      await expect(menu).toBeFocused();
    }
    await page.getByRole("link", { name: /Lihat di peta · Sawah/ }).click();
    await expect(page.getByRole("heading", { name: "Subak Sembung" })).toBeInViewport();
    const map = page.getByRole("region", { name: "Peta skematik jaringan" });
    await expect(map.getByRole("button", { name: /Subak Sembung, 64%/ })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await map.getByRole("button", { name: /Gajah Mada, 128%/ }).click();
    await expect(page.getByText(/28% di atas kapasitas/)).toBeVisible();
    await page.getByRole("slider").press("Home");
    await expect(map.getByRole("button", { name: /Gajah Mada, 42%/ })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await page.getByRole("link", { name: "Bagaimana AI membantu?" }).click();
    await page.getByRole("button", { name: /Agen meninjau/ }).click();
    await expect(page.getByRole("columnheader", { name: "Usulan" })).toHaveCount(0);
    await page.getByRole("button", { name: /Agen menyiapkan/ }).click();
    await expect(page.getByText(/contoh usulan, bebannya 89%/)).toBeVisible();
    await page.getByRole("button", { name: /Koordinator memutuskan/ }).click();
    await expect(page.getByText(/petugas mengonfirmasi/)).toBeVisible();
    await expect(page.getByRole("heading", { name: /AI mengusulkan/ })).toBeVisible();
  });
}

test("the demo connects the agent preview to a human decision", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Buka demo" }).click();
  await page.getByRole("button", { name: "Susun rencana AI" }).click();
  await expect(page.getByRole("heading", { name: "Jejak simulasi agen AI" })).toBeVisible();
  await expect(page.getByText(/tanpa menjalankan AI/)).toBeVisible();
  await page.getByRole("button", { name: "Tinjau draf", exact: true }).click();
  await page.getByText("Perubahan di 2 petak sawah").click();
  await expect(page.getByText(/Tempek C.*Air berlebih → Kering/)).toBeVisible();
  await page.getByRole("link", { name: "Beranda Subakti" }).click();
  await page.locator("footer").getByRole("link", { name: "Status publik" }).click();
  await expect(page.getByText("Belum ada jadwal final")).toBeVisible();
});
