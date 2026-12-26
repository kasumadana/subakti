import { expect, test, type Page } from "@playwright/test";

function baseMaster(masterVersion = 1, parcelsCount = 1) {
  return {
    corridorId: "cor-tukad-badung",
    name: "Tukad Badung — Gajah Mada",
    publicSlug: "tukad-badung-gajah-mada",
    timezone: "Asia/Makassar",
    alertStatus: "NORMAL",
    alertSource: "SYNTHETIC_DEMO",
    masterVersion,
    origin: "SYNTHETIC_DEMO",
    updatedAt: "2026-12-20T14:00:00+08:00",
    impactedDraftCount: 0,
    zones: [
      {
        id: "hilir",
        corridorId: "cor-tukad-badung",
        name: "Gajah Mada",
        zoneType: "DOWNSTREAM_DRAINAGE",
        safeCapacity: masterVersion >= 2 ? 11.5 : 10,
        capacityUnit: "sm",
        unitBasis: "SYNTHETIC_MODEL",
        baseFlow: null,
        retentionVolume: null,
        initialVolume: null,
        releaseLimit: null,
        geometrySource: "NONE",
        origin: "SYNTHETIC_DEMO",
      },
    ],
    gates: [
      {
        id: "T-01",
        corridorId: "cor-tukad-badung",
        name: "Sembung",
        fromZoneId: "hulu",
        toZoneId: "subak",
        maxDischarge: null,
        actualOpeningPct: 40,
        observedAt: "2026-12-20T13:55:00+08:00",
        condition: "OPERATIONAL",
        origin: "SYNTHETIC_DEMO",
      },
      {
        id: "T-04",
        corridorId: "cor-tukad-badung",
        name: "Gajah Mada",
        fromZoneId: "induk",
        toZoneId: "hilir",
        maxDischarge: null,
        actualOpeningPct: 60,
        observedAt: "2026-12-20T13:55:00+08:00",
        condition: "OPERATIONAL",
        origin: "SYNTHETIC_DEMO",
      },
    ],
    parcels:
      parcelsCount === 0
        ? []
        : [
            {
              id: "P-01",
              corridorId: "cor-tukad-badung",
              supplyGateId: "T-01",
              zoneId: "subak",
              name: "Tempek A",
              areaHa: null,
              phase: "PERSEMAIAN",
              minDemand: null,
              maxDemand: null,
              demandUnit: "sm*slot",
              effectiveDate: "2026-12-20",
              origin: "SYNTHETIC_DEMO",
            },
          ],
    economicClusters: [
      {
        id: "CL-01",
        corridorId: "cor-tukad-badung",
        zoneId: "hilir",
        name: "Pertokoan Gajah Mada",
        unitCount: 80,
        overlapStatus: "UNKNOWN",
        exposureThresholdPct: 100,
        method: "UNIQUE_UNITS_AT_LEAST_ONCE",
        source: "SYNTHETIC_DEMO",
        effectiveDate: "2026-12-20",
        origin: "SYNTHETIC_DEMO",
      },
    ],
  };
}

async function mockAuth(page: Page, initialSession: object | null = null) {
  let session = initialSession;
  await page.route("**/api/v1/auth/me", async (route) => {
    if (!session) {
      await route.fulfill({
        status: 401,
        contentType: "application/json",
        body: JSON.stringify({ error: { code: "UNAUTHENTICATED", message: "Belum masuk." } }),
      });
      return;
    }
    await route.fulfill({ json: session });
  });
  await page.route("**/api/v1/auth/demo", async (route) => {
    const body = route.request().postDataJSON() as { persona?: string };
    const isGate = body.persona === "gate_t04";
    session = {
      sessionId: "ses_demo",
      mode: "DEMO",
      isolationSessionId: "demo_iso",
      expiresAt: "2026-12-20T23:00:00+08:00",
      logoutEndpoint: "/api/v1/auth/logout",
      accessToken: "tok_demo",
      tokenType: "Bearer",
      user: {
        userId: isGate ? "gate-t04-demo" : "coord-demo-1",
        username: body.persona ?? "coord_1",
        displayName: isGate ? "Penjaga Pintu T-04" : "Koordinator Demo 1",
        role: isGate ? "GATEKEEPER" : "COORDINATOR",
        allowedCorridorIds: ["cor-tukad-badung"],
        assignedGateId: isGate ? "T-04" : null,
        isDemo: true,
      },
    };
    await route.fulfill({ json: session });
  });
  await page.route("**/api/v1/auth/logout", async (route) => {
    session = null;
    await route.fulfill({ json: { sessionId: "ses_demo", revoked: true } });
  });
}

test("coordinator demo login updates zone capacity with diff preview and audit id", async ({
  page,
}) => {
  await mockAuth(page);
  let version = 1;
  await page.route("**/api/v1/corridors/cor-tukad-badung/master", async (route) => {
    await route.fulfill({ json: baseMaster(version) });
  });
  await page.route("**/api/v1/corridors/cor-tukad-badung/zones/hilir", async (route) => {
    const req = route.request().postDataJSON() as {
      expectedMasterVersion: number;
      safeCapacity: number;
    };
    expect(req.expectedMasterVersion).toBe(1);
    expect(req.safeCapacity).toBe(11.5);
    version = 2;
    await route.fulfill({
      json: {
        corridorId: "cor-tukad-badung",
        masterVersion: 2,
        updatedAt: "2026-12-20T14:05:00+08:00",
        auditEventId: "aud_test_001",
        impact: { affectedDraftCount: 1, requiresRevalidation: true },
        zone: baseMaster(2).zones[0],
      },
    });
  });

  await page.goto("/master-data");
  await page.getByRole("button", { name: /Koordinator 1/ }).click();
  await expect(page.getByText("Versi master v1")).toBeVisible();
  await expect(page.getByRole("table").getByText("Gajah Mada")).toBeVisible();

  await page.getByRole("button", { name: "Ubah" }).click();
  await page.getByLabel(/Kapasitas aman/).fill("11.5");
  await expect(page.getByLabel("Ringkasan perubahan")).toContainText("10");
  await expect(page.getByLabel("Ringkasan perubahan")).toContainText("11.5");
  await page.getByRole("button", { name: "Simpan perubahan" }).click();

  await expect(page.getByText("Versi master v2")).toBeVisible();
  await expect(page.getByText("aud_test_001")).toBeVisible();
  await expect(page.getByText("1 draf memerlukan validasi ulang.")).toBeVisible();
});

test("handles 409 MASTER_VERSION_CONFLICT and reloads latest version", async ({ page }) => {
  await mockAuth(page);
  let serverVersion = 1;
  await page.route("**/api/v1/corridors/cor-tukad-badung/master", async (route) => {
    await route.fulfill({ json: baseMaster(serverVersion) });
  });
  await page.route("**/api/v1/corridors/cor-tukad-badung/zones/hilir", async (route) => {
    serverVersion = 2;
    await route.fulfill({
      status: 409,
      contentType: "application/json",
      body: JSON.stringify({
        error: {
          code: "MASTER_VERSION_CONFLICT",
          message: "Versi master koridor telah berubah.",
          currentRevision: 2,
          correlationId: "req_conflict",
        },
      }),
    });
  });

  await page.goto("/master-data");
  await page.getByRole("button", { name: /Koordinator 1/ }).click();
  await page.getByRole("button", { name: "Ubah" }).click();
  await page.getByLabel(/Kapasitas aman/).fill("12");
  await page.getByRole("button", { name: "Simpan perubahan" }).click();

  await expect(page.getByText(/Versi terbaru di server: v2/)).toBeVisible();
  await page.getByRole("button", { name: "Muat versi terbaru" }).click();
  await expect(page.getByText("Versi master v2")).toBeVisible();
});

test("gatekeeper sees read-only notice and filtered assigned gate", async ({ page }) => {
  await mockAuth(page);
  await page.route("**/api/v1/corridors/cor-tukad-badung/master", async (route) => {
    const data = baseMaster(1);
    data.gates = data.gates.filter((g) => g.id === "T-04");
    data.parcels = [];
    await route.fulfill({ json: data });
  });

  await page.goto("/master-data");
  await page.getByRole("button", { name: /Penjaga T-04/ }).click();
  await expect(page.getByText("Akses baca terbatas untuk Penjaga pintu.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Ubah" })).toHaveCount(0);
  await expect(page.getByRole("tab", { name: "Riwayat audit" })).toHaveCount(0);

  await page.getByRole("tab", { name: /Temuku/ }).click();
  await expect(page.getByRole("table").getByText("T-04")).toBeVisible();
  await expect(page.getByRole("table").getByText("T-01")).toHaveCount(0);

  await page.getByRole("tab", { name: /Petak sawah/ }).click();
  await expect(
    page.getByText("Koridor ini tidak memiliki petak sawah (drainase perkotaan murni)."),
  ).toBeVisible();
});

for (const vp of [
  { width: 1280, height: 720 },
  { width: 390, height: 844 },
]) {
  test(`master-data avoids horizontal overflow at ${vp.width} × ${vp.height}`, async ({ page }) => {
    await page.setViewportSize(vp);
    await mockAuth(page);
    await page.route("**/api/v1/corridors/cor-tukad-badung/master", async (route) => {
      await route.fulfill({ json: baseMaster(1, 0) });
    });

    await page.goto("/master-data");
    const overflowAuth = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 1,
    );
    expect(overflowAuth).toBe(false);

    await page.getByRole("button", { name: /Koordinator 1/ }).click();
    await expect(page.getByText("Versi master v1")).toBeVisible();
    const overflowTable = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 1,
    );
    expect(overflowTable).toBe(false);
  });
}
