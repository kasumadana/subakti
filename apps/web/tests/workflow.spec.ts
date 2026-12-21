import { expect, test, type Page } from "@playwright/test";

const decisions = (page: Page) =>
  page.getByRole("complementary", { name: "Rincian dan keputusan" });

async function review(page: Page) {
  await page.goto("/command-center");
  await page.getByRole("button", { name: "Susun rencana AI", exact: true }).click();
  const panel = decisions(page);
  await expect(panel.getByRole("heading", { name: "Jejak simulasi" })).toBeVisible();
  await panel.getByRole("button", { name: "Tinjau draf" }).click();
  await expect(panel.getByRole("heading", { name: "Tinjau draf" })).toBeVisible();
}

async function confirm(page: Page, label: string, trigger = label) {
  await decisions(page).getByRole("button", { name: trigger, exact: true }).click();
  const dialog = page.getByRole("dialog", { name: label + "?" });
  await dialog.getByRole("button", { name: label, exact: true }).click();
  await expect(dialog).not.toBeVisible();
}

function publicPayload(state: "UNPUBLISHED" | "PUBLISHED", t04At16 = 30) {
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
      openings: { "T-01": 40, "T-02": 70, "T-03": 30, "T-04": hour === 16 ? t04At16 : 60 },
    };
  });
  return {
    schemaVersion: "0.3.0",
    corridor: {
      name: "Tukad Badung — Gajah Mada",
      publicSlug: "tukad-badung-gajah-mada",
      timezone: "Asia/Makassar",
    },
    publicationState: state,
    versionNumber: state === "PUBLISHED" ? 1 : null,
    effectiveFrom: state === "PUBLISHED" ? "2026-12-15T00:00:00+08:00" : null,
    publishedAt: state === "PUBLISHED" ? "2026-12-15T14:00:00+08:00" : null,
    source: "SYNTHETIC_DEMO_FIXTURE",
    executionKind: state === "PUBLISHED" ? "ILLUSTRATIVE_SEED" : "NONE",
    freshness: state === "PUBLISHED" ? "FRESH" : "UNKNOWN",
    modelStatus: {
      code: state === "PUBLISHED" ? "FINAL" : "UNPUBLISHED",
      note:
        state === "PUBLISHED"
          ? "Jadwal terbit dari server untuk verifikasi antarmuka."
          : "Belum ada jadwal final untuk koridor ini.",
    },
    geometryMode: "SCHEMATIC_ONLY",
    schedule: state === "PUBLISHED" ? schedule : null,
    curatedSummary: null,
    usageNotice: "Hanya untuk informasi demonstrasi.",
  };
}

test("a rejected or invalid revision never becomes public", async ({ page }) => {
  await page.route("**/api/v1/public/corridors/tukad-badung", async (route) => {
    await route.fulfill({ json: publicPayload("UNPUBLISHED") });
  });
  await review(page);
  const panel = decisions(page);
  const opening = panel.getByRole("combobox", { name: /Usulan bukaan T-04 pukul 16\.00/ });
  const approve = panel.getByRole("button", { name: "Setujui rencana", exact: true });

  await expect(opening).toHaveValue("20");
  await panel.getByRole("button", { name: /^Kunci T-04/ }).click();
  await expect(opening).toBeDisabled();
  await panel.getByRole("button", { name: /^Buka kunci T-04/ }).click();
  await opening.selectOption("100");
  await expect(panel.getByRole("status")).toContainText(/100%.*T-04.*16\.00/);
  await expect(approve).toBeDisabled();

  // Validation must apply to the entire revision, even at a different hour.
  await page.getByRole("button", { name: "Jam berikutnya" }).click();
  await expect(approve).toBeDisabled();
  await page.getByRole("button", { name: "Jam sebelumnya" }).click();
  await opening.selectOption("20");
  await expect(approve).toBeEnabled();
  await confirm(page, "Tolak rencana", "Tolak");
  await expect(page.getByRole("button", { name: "Susun rencana" })).toBeEnabled();
  await page.goto("/status/tukad-badung");
  await expect(page.getByRole("heading", { name: "Belum ada jadwal final" })).toBeVisible();
});

test("approval waits for all gates and public status reads server state", async ({
  page,
  context,
}) => {
  let state: "UNPUBLISHED" | "PUBLISHED" = "UNPUBLISHED";
  await context.route("**/api/v1/public/corridors/tukad-badung", async (route) => {
    await route.fulfill({ json: publicPayload(state, 30) });
  });
  await review(page);
  const panel = decisions(page);
  await panel.getByRole("combobox", { name: /Usulan bukaan T-04 pukul 16\.00/ }).selectOption("30");
  await panel.getByRole("button", { name: /^Kunci T-04/ }).click();
  await confirm(page, "Setujui rencana");
  await expect(panel.getByRole("heading", { name: "0 dari 4 temuku siap" })).toBeVisible();

  for (const id of ["T-01", "T-02", "T-03"]) {
    await panel.getByRole("button", { name: "Buka tugas " + id }).click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Konfirmasi siap " + id })
      .click();
  }
  await expect(panel.getByRole("heading", { name: "3 dari 4 temuku siap" })).toBeVisible();
  const preview = await context.newPage();
  await preview.goto("/status/tukad-badung");
  const empty = preview.getByRole("heading", { name: "Belum ada jadwal final" });
  await expect(empty).toBeVisible();
  await expect(preview.getByRole("slider")).toHaveCount(0);
  await preview.getByRole("button", { name: "Subak Sembung" }).click();
  await expect(preview.getByText("Pintu T-01")).toBeVisible();
  await panel.getByRole("button", { name: "Buka tugas T-04" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Konfirmasi siap T-04" }).click();
  await expect(panel.getByRole("heading", { name: "Jadwal final simulasi" })).toBeVisible();
  await expect(panel.getByRole("link", { name: /Lihat status publik/ })).toHaveAttribute(
    "href",
    "/status/tukad-badung-gajah-mada",
  );
  state = "PUBLISHED";
  await preview.getByRole("button", { name: "Muat ulang" }).click();
  await expect(preview.getByRole("heading", { name: "Jadwal final simulasi" })).toBeVisible();
  await preview.getByRole("button", { name: "Gajah Mada" }).click();
  await expect(preview.getByText("Pintu T-04 · Bukaan 60%")).toBeVisible();
  await preview.getByRole("slider").press("End");
  await expect(preview.getByRole("rowheader")).toHaveCount(24);
  await expect(
    preview
      .getByRole("row", { name: /^16\.00/ })
      .getByRole("cell")
      .last(),
  ).toHaveText("30%");
});

test("a blockage invalidates old readiness and requires new human approval", async ({ page }) => {
  await review(page);
  const panel = decisions(page);
  await confirm(page, "Setujui rencana");
  await panel.getByRole("button", { name: "Buka tugas T-01" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Konfirmasi siap T-01" }).click();
  await panel.getByRole("button", { name: "Buka tugas T-03" }).click();
  await page.getByText("Ada hambatan", { exact: true }).click();
  await page.getByRole("button", { name: "Laporkan hambatan" }).click();
  await expect(panel.getByRole("heading", { name: "Rencana perlu diubah" })).toBeVisible();
  await expect(panel.getByText("Versi 2 · revisi 1", { exact: true })).toBeVisible();
  await panel.getByRole("button", { name: "Tinjau draf" }).click();
  await expect(panel.getByText("Terhambat · 30%")).toBeVisible();
  await expect(panel.getByRole("combobox", { name: /T-03/ })).toHaveCount(0);
  await confirm(page, "Setujui rencana");
  await expect(panel.getByRole("heading", { name: "0 dari 3 temuku siap" })).toBeVisible();
  for (const id of ["T-01", "T-02", "T-04"]) {
    await panel.getByRole("button", { name: "Buka tugas " + id }).click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Konfirmasi siap " + id })
      .click();
  }
  await expect(panel.getByRole("heading", { name: "Jadwal final simulasi" })).toBeVisible();
});

for (const [scenario, text] of [
  ["loading", "Memuat jaringan…"],
  ["empty", "Data jaringan belum tersedia"],
  ["error", "Jaringan gagal dimuat"],
]) {
  test(`network state: ${scenario}`, async ({ page }) => {
    await page.goto("/command-center?scenario=" + scenario);
    await expect(page.getByRole("status")).toHaveText(text);
    await expect(page.getByRole("button", { name: "Susun rencana" })).toHaveCount(0);
    if (scenario !== "loading") {
      await page.getByRole("link", { name: "Buka simulasi hujan hulu" }).click();
      await expect(page.getByRole("button", { name: "Susun rencana" })).toBeEnabled();
    }
  });
}

for (const [scenario, reason] of [
  ["stale", "Data kedaluwarsa"],
  ["missing", "Prakiraan tidak lengkap"],
]) {
  test(`planning is disabled when the forecast is ${scenario}`, async ({ page }) => {
    await page.goto("/command-center?scenario=" + scenario);
    await expect(page.getByText(reason, { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Susun rencana" })).toBeDisabled();
    if (scenario === "missing") {
      const time = page.getByRole("slider", { name: "Jam proyeksi" });
      await time.press("End");
      for (let hour = 23; hour > 16; hour--) await time.press("ArrowLeft");
      await expect(time).toHaveAttribute("aria-valuetext", "16.00 WITA");
      const timeline = page.getByRole("region", { name: "Proyeksi 24 jam" });
      await expect(timeline).toContainText(/Hujan hulu\s*—/);
      await expect(timeline).toContainText(/Beban Gajah Mada\s*—/);
    }
  });
}

test("a guard confirms only T-04 and the coordinator resumes the same plan on mobile", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/command-center#rencana");
  const click = async (name: string) => page.getByRole("button", { name, exact: true }).click();
  await click("Susun rencana AI");
  await click("Tinjau draf");
  await confirm(page, "Setujui rencana");
  await page.getByRole("button", { name: /Bali.*Tukad Badung/ }).click();
  await page.getByRole("link", { name: /Buka peta Bali/ }).click();
  await click("Koordinator");
  await page.getByRole("dialog").getByText("Penjaga pintu", { exact: true }).click();
  await expect(page.getByText("Bukaan 20%")).toBeVisible();
  await expect(page.getByRole("button", { name: /Konfirmasi siap/ })).toHaveCount(1);
  await click("Konfirmasi siap T-04");
  await expect(page.getByText(/Kesiapan tercatat/)).toBeVisible();
  await click("Penjaga pintu");
  await page.getByRole("dialog").getByText("Koordinator", { exact: true }).click();
  await page.getByRole("link", { name: /Lanjutkan rencana/ }).click();
  await expect(page.getByText("1 dari 4 temuku siap")).toBeVisible();
});
