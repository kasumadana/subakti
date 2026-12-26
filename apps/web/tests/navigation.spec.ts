import { test, expect } from "@playwright/test";

test("panel controls preserve the selected hour and open the AI workflow", async ({ page }) => {
  await page.goto("/command-center");
  const toggle = page.getByRole("button", { name: "Panel jaringan" });
  const map = page.getByRole("region", { name: "Peta skematik jaringan" });
  await expect(map).toBeVisible();
  const width = (await map.boundingBox())!.width;
  await toggle.click();
  await expect.poll(async () => (await map.boundingBox())!.width).toBeGreaterThan(width + 180);
  await toggle.click();
  await page.getByRole("button", { name: "Panel rincian" }).click();
  await page.getByRole("button", { name: "Susun rencana AI" }).click();
  await page.getByRole("button", { name: /15.00.*110%/ }).click();
  await expect(page.getByRole("slider")).toHaveValue("15");
  await page.getByRole("button", { name: "Tinjau draf", exact: true }).click();
  const timeline = page.getByRole("region", { name: "Proyeksi 24 jam" });
  await expect(timeline).toContainText(/Awal\s*110%/);
  await expect(timeline).toContainText(/Beban Gajah Mada\s*81%/);
});

test("mobile navigation returns from the agent to the relevant location", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/command-center");
  const nav = page.getByRole("navigation", { name: "Menu ponsel" });
  await page.locator("h1 button").click();
  await page.getByRole("dialog").getByText("Subak Sembung").click();
  await nav.getByText("Rincian").click();
  await expect(page.locator("h1")).toHaveText("Subak Sembung");
  await nav.getByText("Rencana AI").click();
  await expect(page).toHaveURL(/#rencana$/);
  await page.goBack();
  await expect(page).toHaveURL(/#lokasi$/);
  await expect(
    page.getByRole("heading", { name: "Subak Sembung", level: 2, exact: true }),
  ).toBeInViewport();
  await nav.getByText("Rencana AI").click();
  await page.getByRole("button", { name: "Susun rencana AI", exact: true }).click();
  await page.getByRole("button", { name: /17.00.*116%/ }).click();
  await expect(page.getByRole("slider")).toHaveValue("17");
  await expect(page.getByRole("region", { name: "Peta skematik jaringan" })).toBeInViewport();
  await nav.getByText("Rencana AI").click();
  await page.getByRole("button", { name: "Tinjau draf", exact: true }).click();
  await nav.getByText("Peta").click();
  await expect(page.getByRole("button", { name: "Usulan", exact: true })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
});

test("unavailable tiles preserve the timeline and allow returning to the schematic", async ({
  page,
}) => {
  await page.route("https://tile.openstreetmap.org/**", (r) => r.abort());
  await page.goto("/command-center");
  await page.getByRole("slider").press("End");
  await page.getByRole("button", { name: "Wilayah", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("tidak dapat", { timeout: 18000 });
  await page.getByRole("button", { name: "Gunakan skema" }).click();
  await expect(page.getByRole("slider")).toHaveValue("23");
  await expect(page.getByRole("region", { name: "Peta skematik jaringan" })).toBeVisible();
});

test("city markers stay in sync with the selected hour and gate", async ({ page }) => {
  // Use a transparent local raster so this test does not contact the tile provider.
  await page.route("https://tile.openstreetmap.org/**", (route) =>
    route.fulfill({
      contentType: "image/png",
      body: Buffer.from(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
        "base64",
      ),
    }),
  );
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/command-center");
  await page.getByRole("button", { name: "Wilayah", exact: true }).click();
  const map = page.getByRole("region", { name: "Peta wilayah Denpasar" });
  const markers = map.locator("button[data-id]");
  await expect(markers).toHaveCount(5);
  const rects = await markers.evaluateAll((items) =>
    items.map((item) => item.getBoundingClientRect().toJSON()),
  );
  for (const [i, a] of rects.entries())
    for (const b of rects.slice(i + 1)) {
      expect(a.right <= b.left || a.left >= b.right || a.bottom <= b.top || a.top >= b.bottom).toBe(
        true,
      );
    }
  await map.getByRole("button", { name: /Gajah Mada, 128%/ }).click();
  await page.getByRole("slider").press("Home");
  await expect(map.getByRole("button", { name: /Gajah Mada, 42%/ })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await map.getByRole("button", { name: "Temuku", exact: true }).click();
  await map.getByRole("button", { name: /Temuku T-04/ }).click();
  await page.getByRole("button", { name: "Skema", exact: true }).click();
  await expect(
    page
      .getByRole("region", { name: "Peta skematik jaringan" })
      .getByRole("button", { name: /Temuku T-04/ }),
  ).toHaveAttribute("aria-pressed", "true");
});

test("a location and time chosen on the landing map follow the user to the workspace", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("link", { name: /Lihat di peta · Sawah/ }).click();
  await page.getByRole("slider").press("Home");
  await page.getByRole("link", { name: /Buka Subak Sembung di peta/ }).click();
  await page.getByRole("link", { name: "Buka pusat kendali" }).click();
  await expect(page.locator("h1")).toHaveText("Subak Sembung");
  await expect(page.getByRole("slider")).toHaveValue("0");
  await page.getByRole("button", { name: /Bali.*Tukad Badung/ }).click();
  await page.getByRole("button", { name: /Tukad Badung · Denpasar/ }).click();
  await page.getByRole("dialog").getByText("Kolam retensi").click();
  await expect(page.locator("h1")).toHaveText("Kolam retensi");
  await page.getByRole("button", { name: "Susun rencana AI" }).click();
  await page.getByRole("button", { name: "Tinjau draf", exact: true }).click();
  const work = page.getByRole("complementary", { name: "Rincian dan keputusan" });
  await expect(work.getByText("Kolam retensi")).toBeVisible();
  await expect(work.getByText("Hilir · Gajah Mada")).toBeVisible();
});
test("poster URL opens anonymously with live BE-03 PUBLISHED payload", async ({ page }) => {
  const schedule = Array.from({ length: 24 }, (_, hour) => {
    const start =
      "2026-12-" +
      (hour === 24 ? "16" : "15") +
      "T" +
      String(hour % 24).padStart(2, "0") +
      ":00:00+08:00";
    const end =
      "2026-12-" +
      (hour + 1 === 24 ? "16" : "15") +
      "T" +
      String((hour + 1) % 24).padStart(2, "0") +
      ":00:00+08:00";
    return {
      slotStart: start,
      slotEnd: end,
      openings: { "T-01": 50, "T-02": 60, "T-03": 60, "T-04": 20 },
    };
  });
  await page.route("**/api/v1/public/corridors/tukad-badung-gajah-mada", async (route) => {
    await route.fulfill({
      json: {
        schemaVersion: "0.3.0",
        corridor: {
          name: "Tukad Badung — Gajah Mada",
          publicSlug: "tukad-badung-gajah-mada",
          timezone: "Asia/Makassar",
        },
        publicationState: "PUBLISHED",
        versionNumber: 1,
        effectiveFrom: "2026-12-15T00:00:00+08:00",
        publishedAt: "2026-12-15T14:00:00+08:00",
        source: "SYNTHETIC_DEMO_FIXTURE",
        executionKind: "ILLUSTRATIVE_SEED",
        freshness: "FRESH",
        modelStatus: { code: "ADVISORY_ONLY", note: "Jadwal demo awal dari server." },
        geometryMode: "SCHEMATIC_ONLY",
        schedule,
        curatedSummary: "Ilustrasi pengalihan sementara ke kolam retensi.",
        usageNotice: "Hanya untuk informasi demonstrasi.",
      },
    });
  });

  await page.goto("/status/tukad-badung-gajah-mada");
  await expect(page.getByRole("heading", { name: "Jadwal final simulasi" })).toBeVisible();
  await expect(page.getByText("Ilustrasi pengalihan sementara ke kolam retensi.")).toBeVisible();
  await expect(page.getByRole("rowheader")).toHaveCount(24);
});

test("poster URL shows honest error without mock fallback when API is unreachable", async ({
  page,
}) => {
  await page.route("**/api/v1/public/corridors/tukad-badung-gajah-mada", (route) => route.abort());
  await page.goto("/status/tukad-badung-gajah-mada");
  await expect(
    page.getByRole("heading", { name: "Status publik belum dapat dimuat" }),
  ).toBeVisible();
  await expect(page.getByText("Lihat contoh jadwal awal")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Muat ulang" })).toBeVisible();
});

test("the chosen starting zone follows the user and past slots cannot be edited", async ({
  page,
}) => {
  await page.goto("/bali?lokasi=subak&jam=10");
  await page.getByLabel("Lokasi awal").selectOption("retensi");
  await page.getByRole("link", { name: "Buka pusat kendali" }).click();
  await expect(page.locator("h1")).toHaveText("Kolam retensi");
  await expect(page.getByText("Kapasitas model").locator("..")).toContainText("Belum tersedia");
  await page.getByRole("button", { name: "Susun rencana AI" }).click();
  await page.getByRole("button", { name: "Tinjau draf", exact: true }).click();
  await expect(page.getByRole("combobox", { name: /Usulan bukaan T-01/ })).toBeDisabled();
  await expect(page.getByRole("button", { name: /Kunci T-01/ })).toBeDisabled();
});
