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

test("live mode connects demo login, SSE trace, metrics, 409 conflict, approve, and readiness", async ({
  page,
}) => {
  const slotStart = (hour: number) =>
    `2026-12-${hour === 24 ? "16" : "15"}T${String(hour % 24).padStart(2, "0")}:00:00+08:00`;
  const series = Array.from({ length: 24 }, (_, hour) => ({
    slotStart: slotStart(hour),
    slotEnd: slotStart(hour + 1),
    isPastObservation: hour < 14,
    upstreamPrecipitation: { value: hour === 16 ? 35 : 5, unit: "mm" },
    downstreamPrecipitation: { value: hour === 16 ? 14 : 2, unit: "mm" },
    missingReason: null,
  }));
  let draftRev = 1;
  let draftStatus = "DRAFT";
  const readiness: Record<string, unknown>[] = [];
  const makeDraft = () => ({
    versionId: "ver_live_1",
    corridorId: "cor-tukad-badung",
    runId: "run_live_1",
    versionNumber: 1,
    currentRevision: draftRev,
    mode: "DEMO",
    planStatus: draftStatus,
    validationStatus: "VALID",
    solverStatus: "OPTIMAL",
    inputSnapshotHash: "sha256:in",
    candidateHash: `sha256:rev${draftRev}`,
    validatorVersion: "validator-0.1.0",
    allocations: series.map((s) => ({
      kind: "PROPOSED",
      gateId: "T-04",
      slotStart: s.slotStart,
      openingPct: s.slotStart === slotStart(16) ? 20 : 60,
      isLocked: false,
      lockedBy: null,
    })),
    baselineAllocations: [],
    violations: [],
    impactMetrics: {
      status: "AVAILABLE",
      reason: null,
      zonePeaks: [{ zoneId: "hilir", baselinePct: "132", proposedPct: "92", deltaPoints: "-40" }],
      jainBaseline: { value: "0.75", unavailableReason: null },
      jainProposed: { value: "0.95", unavailableReason: null },
      exposedUnitsBaseline: { value: null, unavailableReason: "OVERLAP_UNKNOWN" },
      exposedUnitsProposed: { value: null, unavailableReason: "OVERLAP_UNKNOWN" },
    },
    rationales: [{ gateId: "T-04", text: "Menjaga kapasitas saluran hilir tetap aman." }],
    readiness,
    approvedRevision: draftStatus === "DRAFT" ? null : draftRev,
    approvedCandidateHash: draftStatus === "DRAFT" ? null : `sha256:rev${draftRev}`,
    approvedBy: null,
    approvedAt: null,
    finalizedAt: null,
    supersededByVersionId: null,
    createdAt: slotStart(14),
  });

  await page.route("**/api/v1/auth/demo", async (route) => {
    await route.fulfill({
      json: {
        sessionId: "ses_1",
        mode: "DEMO",
        isolationSessionId: "iso_1",
        expiresAt: "2026-12-23T20:00:00+08:00",
        accessToken: "tok",
        tokenType: "Bearer",
        logoutEndpoint: "/api/v1/auth/logout",
        user: {
          userId: "usr_c1",
          username: "coord-demo-1",
          displayName: "Koordinator Demo 1",
          role: "COORDINATOR",
          allowedCorridorIds: ["cor-tukad-badung"],
          assignedGateId: null,
          isDemo: true,
        },
      },
    });
  });
  await page.route("**/api/v1/auth/me", async (route) => {
    await route.fulfill({
      json: {
        sessionId: "ses_1",
        mode: "DEMO",
        isolationSessionId: "iso_1",
        expiresAt: "2026-12-23T20:00:00+08:00",
        logoutEndpoint: "/api/v1/auth/logout",
        user: {
          userId: "usr_c1",
          username: "coord-demo-1",
          displayName: "Koordinator Demo 1",
          role: "COORDINATOR",
          allowedCorridorIds: ["cor-tukad-badung"],
          assignedGateId: null,
          isDemo: true,
        },
      },
    });
  });
  await page.route("**/api/v1/corridors", async (route) => {
    await route.fulfill({
      json: {
        mode: "DEMO",
        items: [
          {
            corridorId: "cor-tukad-badung",
            name: "Tukad Badung — Gajah Mada",
            publicSlug: "tukad-badung-gajah-mada",
            timezone: "Asia/Makassar",
            alertStatus: "WATCH",
            alertSource: "SYNTHETIC_DEMO",
            masterVersion: 1,
            origin: "SYNTHETIC_DEMO",
            zoneCount: 1,
            gateCount: 1,
            parcelCount: 0,
            clusterCount: 0,
            hasPublishedSchedule: false,
            updatedAt: slotStart(14),
          },
        ],
      },
    });
  });
  await page.route("**/api/v1/corridors/cor-tukad-badung/snapshot", async (route) => {
    await route.fulfill({
      json: {
        schemaVersion: "0.3.0",
        snapshotId: "snap_live",
        inputSnapshotHash: "sha256:in",
        corridor: {
          corridorId: "cor-tukad-badung",
          name: "Tukad Badung — Gajah Mada",
          publicSlug: "tukad-badung-gajah-mada",
          timezone: "Asia/Makassar",
          mode: "DEMO",
          origin: "SYNTHETIC_DEMO",
          masterVersion: 1,
          alertStatus: "WATCH",
          alertSource: "SYNTHETIC_DEMO",
        },
        capturedAt: slotStart(14),
        horizon: {
          kind: "CALENDAR_DAY",
          start: slotStart(0),
          end: slotStart(24),
          intervalMinutes: 60,
          slotCount: 24,
          frozenThrough: slotStart(14),
        },
        baselinePolicy: {
          kind: "HOLD_INITIAL_OPENING",
          version: "v1",
          source: "CAPTURED_ACTUAL_OPENINGS",
          initialOpenings: { "T-04": 60 },
        },
        locks: [],
        weather: {
          weatherSnapshotId: "wx_1",
          source: "SYNTHETIC_FIXTURE",
          sourceVariable: "precipitation",
          fetchedAt: slotStart(14),
          freshness: "FRESH",
          staleThresholdMinutes: 90,
          completeness: "COMPLETE",
          fallbackReason: null,
          locations: [],
          series,
        },
        topology: {
          geometryMode: "SCHEMATIC_ONLY",
          unitBasis: "SYNTHETIC_MODEL",
          decisionStepPct: 10,
          sourceSupply: null,
          runoffCoefficient: { value: null, unit: "sm/mm", missingReason: "PENDING" },
          zones: [
            {
              zoneId: "hilir",
              name: "Gajah Mada",
              zoneType: "DOWNSTREAM_DRAINAGE",
              safeCapacity: { value: 10, unit: "sm" },
              baseFlow: null,
              retention: null,
              missingReason: null,
              geometry: null,
              geometrySource: "NONE",
            },
          ],
          gates: [
            {
              gateId: "T-04",
              name: "Gajah Mada",
              fromZoneId: "hilir",
              toZoneId: "hilir",
              maxDischarge: null,
              actualOpeningPct: 60,
              observedAt: slotStart(13),
              condition: "OPERATIONAL",
              missingReason: null,
            },
          ],
          parcels: [],
          clusters: [],
        },
        dataIssues: [],
      },
    });
  });
  await page.route("**/api/v1/drafts?corridorId=cor-tukad-badung", async (route) => {
    await route.fulfill({ json: [] });
  });
  let runIdemKey: string | null = null;
  let approveIdemKey: string | null = null;
  let readinessIdemKey: string | null = null;
  await page.route("**/api/v1/runs", async (route) => {
    const body = route.request().postDataJSON() as Record<string, unknown>;
    runIdemKey = typeof body.idempotencyKey === "string" ? body.idempotencyKey : null;
    await route.fulfill({
      status: 202,
      json: {
        runId: "run_live_1",
        corridorId: "cor-tukad-badung",
        mode: "DEMO",
        status: "RUNNING",
        streamUrl: "/api/v1/runs/run_live_1/stream",
        createdAt: slotStart(14),
        deduplicated: false,
      },
    });
  });
  await page.route("**/api/v1/runs/run_live_1/stream", async (route) => {
    const body = [
      `id: 1\nevent: run_started\ndata: ${JSON.stringify({ seq: 1, eventType: "run_started", kind: "DECISION", name: "run_started", status: "OK", summary: "Proses agen dimulai.", durationMs: 0, createdAt: slotStart(14), data: {} })}\n\n`,
      `id: 2\nevent: draft_created\ndata: ${JSON.stringify({ seq: 2, eventType: "draft_created", kind: "TOOL", name: "draft_created", status: "OK", summary: "Draf ver_live_1 revisi 1 tersimpan.", durationMs: 0, createdAt: slotStart(14), data: { versionId: "ver_live_1", revision: 1 } })}\n\n`,
      `id: 3\nevent: run_finished\ndata: ${JSON.stringify({ seq: 3, eventType: "run_finished", kind: "DECISION", name: "run_finished", status: "OK", summary: "Menunggu persetujuan manusia.", durationMs: 0, createdAt: slotStart(14), data: {} })}\n\n`,
    ].join("");
    await route.fulfill({
      status: 200,
      contentType: "text/event-stream",
      body,
    });
  });
  await page.route("**/api/v1/drafts/ver_live_1", async (route) => {
    if (route.request().method() === "PATCH") {
      draftRev = 2;
      await route.fulfill({
        status: 409,
        json: {
          error: {
            code: "REVISION_CONFLICT",
            message: "Rencana berubah.",
            correlationId: "req_1",
            currentRevision: 2,
            violations: [],
            retryable: false,
          },
        },
      });
      return;
    }
    await route.fulfill({ json: makeDraft() });
  });
  await page.route("**/api/v1/drafts/ver_live_1/approve", async (route) => {
    const body = route.request().postDataJSON() as Record<string, unknown>;
    approveIdemKey = typeof body.idempotencyKey === "string" ? body.idempotencyKey : null;
    draftStatus = "APPROVED_PENDING_READINESS";
    readiness.push({
      id: "rd_1",
      gateId: "T-04",
      state: "PENDING",
      reportedBy: null,
      issueType: null,
      note: null,
      reportedAt: slotStart(14),
      isEffective: true,
    });
    await route.fulfill({ json: makeDraft() });
  });
  await page.route("**/api/v1/drafts/ver_live_1/readiness", async (route) => {
    const body = route.request().postDataJSON() as Record<string, unknown>;
    readinessIdemKey = typeof body.idempotencyKey === "string" ? body.idempotencyKey : null;
    draftStatus = "FINAL";
    readiness[0] = { ...readiness[0], state: "READY" };
    await route.fulfill({
      json: { draft: makeDraft(), finalized: true, published: true, replanRunId: null },
    });
  });

  await page.goto("/");
  await page.getByRole("button", { name: "Masuk Mode Demo" }).click();
  await expect(page).toHaveURL(/\/command-center\?mode=live/);
  await page.getByRole("button", { name: "Susun rencana AI" }).click();
  await expect(page.getByText("Jain Index: 0.75 → 0.95")).toBeVisible();
  await expect(page.getByText("Menjaga kapasitas saluran hilir tetap aman.")).toBeVisible();
  await page.getByRole("combobox", { name: /Usulan bukaan T-04 pukul 16\.00/ }).selectOption("30");
  await expect(page.getByText(/revisi 2/i).first()).toBeVisible();
  await confirm(page, "Setujui rencana");
  await page.getByRole("button", { name: "Buka tugas T-04" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Konfirmasi siap T-04" }).click();
  await expect(page.getByRole("heading", { name: "Jadwal final" })).toBeVisible();
  expect(runIdemKey).toBeTruthy();
  expect(approveIdemKey).toBeTruthy();
  expect(readinessIdemKey).toBeTruthy();
});

test("live mode shows honest error when API is unreachable without mock fallback", async ({
  page,
}) => {
  await page.route("**/api/v1/auth/me", async (route) => {
    await route.abort("failed");
  });
  await page.goto("/command-center?mode=live");
  await expect(page.getByRole("heading", { name: /Layanan API belum siap/ })).toBeVisible();
  await expect(page.getByRole("button", { name: "Susun rencana AI" })).toHaveCount(0);
});

test("live mode escalates safely when agent finishes with NO_VALID_PLAN and no draft", async ({
  page,
}) => {
  const slotStart = (hour: number) =>
    `2026-12-${hour === 24 ? "16" : "15"}T${String(hour % 24).padStart(2, "0")}:00:00+08:00`;
  const series = Array.from({ length: 24 }, (_, hour) => ({
    slotStart: slotStart(hour),
    slotEnd: slotStart(hour + 1),
    isPastObservation: hour < 14,
    upstreamPrecipitation: { value: hour === 16 ? 35 : 5, unit: "mm" },
    downstreamPrecipitation: { value: hour === 16 ? 14 : 2, unit: "mm" },
    missingReason: null,
  }));

  await page.route("**/api/v1/auth/me", async (route) => {
    await route.fulfill({
      json: {
        sessionId: "ses_inf",
        mode: "DEMO",
        isolationSessionId: "iso_inf",
        expiresAt: "2026-12-23T20:00:00+08:00",
        logoutEndpoint: "/api/v1/auth/logout",
        user: {
          userId: "usr_c1",
          username: "coord-demo-1",
          displayName: "Koordinator Demo 1",
          role: "COORDINATOR",
          allowedCorridorIds: ["cor-tukad-badung"],
          assignedGateId: null,
          isDemo: true,
        },
      },
    });
  });
  await page.route("**/api/v1/corridors", async (route) => {
    await route.fulfill({
      json: {
        mode: "DEMO",
        items: [
          {
            corridorId: "cor-tukad-badung",
            name: "Tukad Badung — Gajah Mada",
            publicSlug: "tukad-badung-gajah-mada",
            timezone: "Asia/Makassar",
            alertStatus: "WATCH",
            alertSource: "SYNTHETIC_DEMO",
            masterVersion: 1,
            origin: "SYNTHETIC_DEMO",
            zoneCount: 1,
            gateCount: 1,
            parcelCount: 0,
            clusterCount: 0,
            hasPublishedSchedule: false,
            updatedAt: slotStart(14),
          },
        ],
      },
    });
  });
  await page.route("**/api/v1/corridors/cor-tukad-badung/snapshot", async (route) => {
    await route.fulfill({
      json: {
        schemaVersion: "0.3.0",
        snapshotId: "snap_inf",
        inputSnapshotHash: "sha256:in",
        corridor: {
          corridorId: "cor-tukad-badung",
          name: "Tukad Badung — Gajah Mada",
          publicSlug: "tukad-badung-gajah-mada",
          timezone: "Asia/Makassar",
          mode: "DEMO",
          origin: "SYNTHETIC_DEMO",
          masterVersion: 1,
          alertStatus: "WATCH",
          alertSource: "SYNTHETIC_DEMO",
        },
        capturedAt: slotStart(14),
        horizon: {
          kind: "CALENDAR_DAY",
          start: slotStart(0),
          end: slotStart(24),
          intervalMinutes: 60,
          slotCount: 24,
          frozenThrough: slotStart(14),
        },
        baselinePolicy: {
          kind: "HOLD_INITIAL_OPENING",
          version: "v1",
          source: "CAPTURED_ACTUAL_OPENINGS",
          initialOpenings: { "T-04": 60 },
        },
        locks: [],
        weather: {
          weatherSnapshotId: "wx_inf",
          source: "SYNTHETIC_FIXTURE",
          sourceVariable: "precipitation",
          fetchedAt: slotStart(14),
          freshness: "FRESH",
          staleThresholdMinutes: 90,
          completeness: "COMPLETE",
          fallbackReason: null,
          locations: [],
          series,
        },
        topology: {
          geometryMode: "SCHEMATIC_ONLY",
          unitBasis: "SYNTHETIC_MODEL",
          decisionStepPct: 10,
          sourceSupply: null,
          runoffCoefficient: { value: null, unit: "sm/mm", missingReason: "PENDING" },
          zones: [
            {
              zoneId: "hilir",
              name: "Gajah Mada",
              zoneType: "DOWNSTREAM_DRAINAGE",
              safeCapacity: { value: 10, unit: "sm" },
              baseFlow: null,
              retention: null,
              missingReason: null,
              geometry: null,
              geometrySource: "NONE",
            },
          ],
          gates: [
            {
              gateId: "T-04",
              name: "Gajah Mada",
              fromZoneId: "hilir",
              toZoneId: "hilir",
              maxDischarge: null,
              actualOpeningPct: 60,
              observedAt: slotStart(13),
              condition: "OPERATIONAL",
              missingReason: null,
            },
          ],
          parcels: [],
          clusters: [],
        },
        dataIssues: [],
      },
    });
  });
  await page.route("**/api/v1/drafts?corridorId=cor-tukad-badung", async (route) => {
    await route.fulfill({ json: [] });
  });
  await page.route("**/api/v1/runs", async (route) => {
    await route.fulfill({
      status: 202,
      json: {
        runId: "run_inf_1",
        corridorId: "cor-tukad-badung",
        mode: "DEMO",
        status: "RUNNING",
        streamUrl: "/api/v1/runs/run_inf_1/stream",
        createdAt: slotStart(14),
        deduplicated: false,
      },
    });
  });
  await page.route("**/api/v1/runs/run_inf_1/stream", async (route) => {
    const body = [
      `id: 1\nevent: run_started\ndata: ${JSON.stringify({ seq: 1, eventType: "run_started", kind: "DECISION", name: "run_started", status: "OK", summary: "Proses agen dimulai untuk koridor cor-tukad-badung.", durationMs: 0, createdAt: slotStart(14), data: {} })}\n\n`,
      `id: 2\nevent: run_finished\ndata: ${JSON.stringify({ seq: 2, eventType: "run_finished", kind: "DECISION", name: "run_finished", status: "STOPPED", summary: "Status proses: FAILED (NO_VALID_PLAN).", durationMs: 0, createdAt: slotStart(14), data: { runStatus: "FAILED", outcome: "NO_VALID_PLAN", reason: "INFEASIBLE_CAPACITY" } })}\n\n`,
    ].join("");
    await route.fulfill({ status: 200, contentType: "text/event-stream", body });
  });

  await page.goto("/command-center?mode=live");
  await page.getByRole("button", { name: "Susun rencana AI" }).click();
  const alert = page.getByRole("complementary", { name: "Operasi" }).getByRole("alert");
  await expect(alert).toContainText(/tidak dapat menyusun jadwal yang layak/i);
  await expect(alert).toContainText("INFEASIBLE_CAPACITY");
  await expect(page.getByRole("list", { name: "Jejak SSE langsung" })).toContainText(
    "Proses agen dimulai untuk koridor cor-tukad-badung.",
  );
  await expect(page.getByRole("button", { name: "Setujui rencana" })).toHaveCount(0);
});

test("sandbox mode sends crisis scenario overrides and resets isolated session", async ({
  page,
}) => {
  const slotStart = (hour: number) =>
    `2026-12-${hour === 24 ? "16" : "15"}T${String(hour % 24).padStart(2, "0")}:00:00+08:00`;
  const series = Array.from({ length: 24 }, (_, hour) => ({
    slotStart: slotStart(hour),
    slotEnd: slotStart(hour + 1),
    isPastObservation: hour < 14,
    upstreamPrecipitation: { value: hour === 16 ? 35 : 5, unit: "mm" },
    downstreamPrecipitation: { value: hour === 16 ? 14 : 2, unit: "mm" },
    missingReason: null,
  }));
  let mode: "DEMO" | "SANDBOX" = "DEMO";
  let capturedScenario: Record<string, unknown> | null = null;
  let capturedResetIdem: string | null = null;

  await page.route("**/api/v1/auth/me", async (route) => {
    await route.fulfill({
      json: {
        sessionId: "ses_sbx",
        mode,
        isolationSessionId: mode === "SANDBOX" ? "sbx_ui_1" : "demo_ui_1",
        expiresAt: "2026-12-26T23:00:00+08:00",
        logoutEndpoint: "/api/v1/auth/logout",
        user: {
          userId: "usr_c1",
          username: "coord-demo-1",
          displayName: "Koordinator Demo 1",
          role: "COORDINATOR",
          allowedCorridorIds: ["cor-tukad-badung"],
          assignedGateId: null,
          isDemo: true,
        },
      },
    });
  });
  await page.route("**/api/v1/sandbox/sessions", async (route) => {
    mode = "SANDBOX";
    await route.fulfill({
      status: 201,
      json: {
        sandboxSessionId: "sbx_ui_1",
        corridorId: "cor-tukad-badung",
        mode: "SANDBOX",
        scenarioKey: "crisis-sim",
        status: "ACTIVE",
        resetCount: 0,
        createdAt: slotStart(14),
        lastResetAt: null,
        expiresAt: slotStart(23),
      },
    });
  });
  await page.route("**/api/v1/sandbox/sessions/current/reset", async (route) => {
    const body = route.request().postDataJSON() as Record<string, unknown>;
    capturedResetIdem = typeof body.idempotencyKey === "string" ? body.idempotencyKey : null;
    await route.fulfill({
      json: {
        sandboxSessionId: "sbx_ui_1",
        status: "ACTIVE",
        resetCount: 1,
        lastResetAt: slotStart(15),
        deletedCounts: { agent_runs: 1 },
        deduplicated: false,
      },
    });
  });
  await page.route("**/api/v1/corridors", async (route) => {
    await route.fulfill({
      json: {
        mode,
        items: [
          {
            corridorId: "cor-tukad-badung",
            name: "Tukad Badung — Gajah Mada",
            publicSlug: "tukad-badung-gajah-mada",
            timezone: "Asia/Makassar",
            alertStatus: "WATCH",
            alertSource: "SYNTHETIC_DEMO",
            masterVersion: 1,
            origin: "SYNTHETIC_DEMO",
            zoneCount: 1,
            gateCount: 1,
            parcelCount: 0,
            clusterCount: 0,
            hasPublishedSchedule: false,
            updatedAt: slotStart(14),
          },
        ],
      },
    });
  });
  await page.route("**/api/v1/corridors/cor-tukad-badung/snapshot", async (route) => {
    await route.fulfill({
      json: {
        schemaVersion: "0.3.0",
        snapshotId: "snap_sbx",
        inputSnapshotHash: "sha256:sbx",
        corridor: {
          corridorId: "cor-tukad-badung",
          name: "Tukad Badung — Gajah Mada",
          publicSlug: "tukad-badung-gajah-mada",
          timezone: "Asia/Makassar",
          mode,
          origin: "SYNTHETIC_DEMO",
          masterVersion: 1,
          alertStatus: "WATCH",
          alertSource: "SYNTHETIC_DEMO",
        },
        capturedAt: slotStart(14),
        horizon: {
          kind: "CALENDAR_DAY",
          start: slotStart(0),
          end: slotStart(24),
          intervalMinutes: 60,
          slotCount: 24,
          frozenThrough: slotStart(14),
        },
        baselinePolicy: {
          kind: "HOLD_INITIAL_OPENING",
          version: "v1",
          source: "CAPTURED_ACTUAL_OPENINGS",
          initialOpenings: { "T-03": 30 },
        },
        locks: [],
        weather: {
          weatherSnapshotId: "wx_sbx",
          source: "SYNTHETIC_FIXTURE",
          sourceVariable: "precipitation",
          fetchedAt: slotStart(14),
          freshness: "FRESH",
          staleThresholdMinutes: 90,
          completeness: "COMPLETE",
          fallbackReason: null,
          locations: [],
          series,
        },
        topology: {
          geometryMode: "SCHEMATIC_ONLY",
          unitBasis: "SYNTHETIC_MODEL",
          decisionStepPct: 10,
          sourceSupply: null,
          runoffCoefficient: { value: null, unit: "sm/mm", missingReason: "PENDING" },
          zones: [
            {
              zoneId: "hilir",
              name: "Gajah Mada",
              zoneType: "DOWNSTREAM_DRAINAGE",
              safeCapacity: { value: 10, unit: "sm" },
              baseFlow: null,
              retention: null,
              missingReason: null,
              geometry: null,
              geometrySource: "NONE",
            },
          ],
          gates: [
            {
              gateId: "T-03",
              name: "Retensi",
              fromZoneId: "hilir",
              toZoneId: "hilir",
              maxDischarge: null,
              actualOpeningPct: 30,
              observedAt: slotStart(13),
              condition: "OPERATIONAL",
              missingReason: null,
            },
          ],
          parcels: [],
          clusters: [],
        },
        dataIssues: [],
      },
    });
  });
  await page.route("**/api/v1/drafts?corridorId=cor-tukad-badung", async (route) => {
    await route.fulfill({ json: [] });
  });
  await page.route("**/api/v1/runs", async (route) => {
    const body = route.request().postDataJSON() as Record<string, unknown>;
    capturedScenario = (body.sandboxScenario ?? null) as Record<string, unknown> | null;
    await route.fulfill({
      status: 202,
      json: {
        runId: "run_sbx_1",
        corridorId: "cor-tukad-badung",
        mode: "SANDBOX",
        status: "RUNNING",
        streamUrl: "/api/v1/runs/run_sbx_1/stream",
        createdAt: slotStart(14),
        deduplicated: false,
      },
    });
  });
  await page.route("**/api/v1/runs/run_sbx_1/stream", async (route) => {
    const body = [
      `id: 1\nevent: run_started\ndata: ${JSON.stringify({ seq: 1, eventType: "run_started", kind: "DECISION", name: "run_started", status: "OK", summary: "Sandbox dimulai.", durationMs: 0, createdAt: slotStart(14), data: {} })}\n\n`,
      `id: 2\nevent: run_finished\ndata: ${JSON.stringify({ seq: 2, eventType: "run_finished", kind: "DECISION", name: "run_finished", status: "STOPPED", summary: "Selesai.", durationMs: 0, createdAt: slotStart(14), data: { runStatus: "FAILED", outcome: "NO_VALID_PLAN", reason: "INFEASIBLE_CAPACITY" } })}\n\n`,
    ].join("");
    await route.fulfill({ status: 200, contentType: "text/event-stream", body });
  });

  await page.goto("/command-center?mode=live");
  await page.getByRole("button", { name: "Mode Sandbox" }).click();
  await expect(page.getByText("Simulasi Krisis Sandbox")).toBeVisible();
  await page.getByLabel("Pengali curah hujan").selectOption("1.5");
  await page.getByLabel("T-03 terhambat").check();
  await page.getByRole("button", { name: "Susun rencana AI" }).click();
  await expect
    .poll(() => capturedScenario)
    .toEqual({
      rainfallMultiplier: 1.5,
      blockedGateIds: ["T-03"],
    });
  await page.getByRole("button", { name: "Reset Sandbox" }).click();
  await expect.poll(() => capturedResetIdem).toBeTruthy();
  await expect(page.getByText(/reset ke-1/i)).toBeVisible();
});
