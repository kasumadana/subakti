import { test, expect } from "@playwright/test";
for (const width of [390, 1366]) {
  test(
    "regional drafts can be checked, corrected and kept separate from access at " + width,
    async ({ page }) => {
      await page.route("https://tile.openstreetmap.org/**", (route) => route.abort());
      await page.setViewportSize({ width, height: 844 });
      await page.goto("/bali");
      const button = (name: string) => page.getByRole("button", { name, exact: true });
      await expect(page.getByRole("link", { name: "Buka pusat kendali" })).toBeVisible();
      await expect(button("Tambah jaringan")).toHaveCount(0);
      await button("Koordinator").click();
      await page.getByRole("dialog").getByText("Pengelola wilayah").click();
      await button("Tambah jaringan").click();
      await page.getByLabel("Nama jaringan").fill("Saluran uji");
      await page.getByLabel("Kabupaten atau kota").selectOption("Tabanan");
      await page.getByLabel("Bujur").fill("0");
      await page.getByLabel("Lintang").fill("-8.52");
      await page.getByLabel("Koordinator jaringan").selectOption({ index: 1 });
      await page.getByLabel("Nama pintu pertama").fill("Pintu uji");
      await page.getByLabel("Penjaga pintu ini").selectOption({ index: 1 });
      await button("Simpan draf").click();
      await expect(page.locator("form").getByRole("alert")).toContainText("Bali");
      await page.getByLabel("Bujur").fill("115.12");
      await button("Simpan draf").click();
      await expect(page.getByText("Draf lokal · Belum aktif")).toBeVisible();
      await expect(page.getByText("Pintu uji", { exact: true })).toBeVisible();
      await button("Tambah saluran").click();
      const form = page.getByRole("dialog");
      await form.getByLabel("Nama saluran").fill("Saluran utama");
      await form.getByLabel("Petak sawah").fill("Sawah A, sawah a");
      await button("Simpan saluran").click();
      await expect(form.getByRole("alert")).toContainText("sekali");
      await form.getByLabel("Petak sawah").fill("Sawah A, Sawah B");
      await button("Simpan saluran").click();
      await expect(page.getByText("1 saluran · 2 petak sawah")).toBeVisible();
      await button("Tambah saluran").click();
      await form.getByLabel("Nama saluran").fill("Saluran kedua");
      await form.getByLabel("Nama pintu").fill("Pintu kedua");
      await form.getByLabel("Penjaga pintu").selectOption({ index: 1 });
      // Urban drainage requires no agricultural parcels.
      await button("Simpan saluran").click();
      await expect(page.getByText("2 saluran · 2 petak sawah")).toBeVisible();
      await page.getByRole("button", { name: /Saluran kedua/ }).click();
      await button("Hapus saluran").click();
      await button("Ya, hapus saluran").click();
      await button("Ubah draf").click();
      await page.getByLabel("Nama pintu pertama").fill("Pintu uji B");
      await button("Simpan draf").click();
      await expect(page.getByText("Pintu uji B", { exact: true })).toBeVisible();
      expect(await page.evaluate(() => document.body.scrollWidth)).toBeLessThanOrEqual(width);
      await button("Pengelola wilayah").click();
      await page.getByRole("dialog").getByText("Penjaga pintu", { exact: true }).click();
      await expect(page.getByText("Pintu T-04 · Gajah Mada")).toBeVisible();
      await expect(page.getByText("Saluran uji")).toHaveCount(0);
      await expect(page.getByRole("link", { name: "Buka pusat kendali" })).toHaveCount(0);
      await button("Penjaga pintu").click();
      await page.getByRole("dialog").getByText("Pengunjung", { exact: true }).click();
      await expect(page.getByText("Pintu T-04 · Gajah Mada")).toHaveCount(0);
      await expect(button("Tambah jaringan")).toHaveCount(0);
      await page.getByRole("link", { name: "Lihat status publik" }).click();
      await expect(page).toHaveURL(/status\/tukad-badung-gajah-mada$/);
    },
  );
}
