import { expect, test } from "@playwright/test";

test("previewing another time preserves selection and keyboard panning follows the list", async ({
  page,
}) => {
  await page.goto("/command-center");
  const slider = page.getByRole("slider");
  await slider.hover({ position: { x: 10, y: 20 } });
  await expect(page.getByText("00.00 WITA", { exact: true })).toBeVisible();
  await expect(slider).toHaveValue("16");
  const map = page.getByRole("region", { name: "Peta skematik jaringan" });
  await map.getByTitle("Perbesar").click();
  const point = map.getByRole("button", { name: /^Subak Sembung/ });
  const x = (await point.boundingBox())!.x;
  await map.getByRole("group").press("ArrowRight");
  expect((await point.boundingBox())!.x).toBeLessThan(x);
  await page
    .getByRole("complementary", { name: "Operasi" })
    .getByRole("button", { name: /Subak Sembung/ })
    .click();
  await expect(point).toBeInViewport();
  await expect(point).toHaveAttribute("aria-pressed", "true");
  await map.getByTitle("Perluas peta").click();
  await page.keyboard.press("Escape");
  await expect(map.getByTitle("Perluas peta")).toBeVisible();
});

for (const [width, height] of [
  [1440, 900],
  [1366, 768],
  [1280, 720],
  [1024, 768],
  [390, 844],
  [640, 360],
]) {
  test(`network interaction at ${width} × ${height}`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.setViewportSize({ width, height });
    await page.goto("/command-center");
    const map = page.getByRole("region", { name: "Peta skematik jaringan" });
    await expect(map).toBeVisible();
    await page.evaluate(() => document.fonts.ready);
    expect(
      await page.evaluate(() =>
        [...document.fonts].some((f) => f.family.includes("Atkinson") && f.status === "loaded"),
      ),
    ).toBe(true);
    expect(await page.evaluate(() => document.body.scrollWidth)).toBeLessThanOrEqual(width);
    expect((await map.boundingBox())!.height).toBeGreaterThanOrEqual(width < 768 ? 280 : 300);
    const detail = page.getByRole("complementary", { name: "Rincian dan keputusan" });
    for (const name of [
      "Hulu Penatih",
      "Subak Sembung",
      "Induk Renon",
      "Kolam retensi",
      "Gajah Mada",
    ]) {
      await map.getByRole("button", { name: new RegExp("^" + name) }).click();
      await expect(page.locator("h1")).toHaveText(name);
      if (width < 1024) await page.getByText("Rincian", { exact: true }).click();
      await expect(detail.getByRole("heading", { name, exact: true })).toBeVisible();
      if (width < 1024) await page.getByText("Peta", { exact: true }).click();
    }
    for (const gate of ["T-01", "T-02", "T-03", "T-04"]) {
      await map.getByRole("button", { name: new RegExp("^Temuku " + gate) }).click();
      await expect(page.locator("h1")).toContainText(gate);
      if (width < 1024) await page.getByText("Rincian", { exact: true }).click();
      await expect(detail.getByRole("heading", { name: "Temuku " + gate })).toBeVisible();
      if (width < 1024) await page.getByText("Peta", { exact: true }).click();
    }
    const slider = page.getByRole("slider");
    await slider.press("Home");
    await expect(slider).toHaveAttribute("aria-valuetext", "00.00 WITA");
    await slider.press("End");
    await expect(slider).toHaveValue("23");
    await page.getByRole("button", { name: "Jam sebelumnya" }).click();
    await page.getByRole("button", { name: "Putar proyeksi" }).click();
    await expect(slider).toHaveValue("23");
    await expect(page.getByRole("button", { name: "Putar proyeksi" })).toBeVisible();
    await map.getByRole("button", { name: "Lapisan" }).click();
    await map.getByRole("button", { name: "Temuku", exact: true }).click();
    await expect(map.getByRole("button", { name: /^Temuku T-/ })).toHaveCount(0);
    await page.keyboard.press("Escape");
    await map.getByTitle("Perbesar").click();
    await map.getByTitle("Kembali ke seluruh jaringan").click();
    expect(errors).toEqual([]);
  });
}

test("keyboard navigation, slot and focus survive comparison", async ({ page }) => {
  await page.goto("/command-center");
  const list = page.getByRole("complementary", { name: "Operasi" });
  await list.getByRole("button", { name: /Subak Sembung/ }).press("Enter");
  await expect(page.getByText("Air berlebih")).toBeVisible();
  await list.getByRole("button", { name: "Susun rencana" }).click();
  await page.getByRole("button", { name: "Tinjau draf", exact: true }).click();
  await expect(page.getByRole("slider")).toHaveValue("16");
  await expect(page.getByRole("button", { name: /^Subak Sembung, 74%/ })).toBeVisible();
  await page.getByRole("button", { name: "Jadwal awal", exact: true }).click();
  await expect(page.getByRole("button", { name: /^Subak Sembung, 64%/ })).toBeVisible();
  await page.getByRole("button", { name: "Panduan" }).click();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "Panduan" })).toBeFocused();
});
