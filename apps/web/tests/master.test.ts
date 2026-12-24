import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchSession, loginDemo } from "../services/auth";
import { ApiError } from "../services/http";
import { fetchCorridorMaster, updateZone } from "../services/master";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("BE-02 auth and master services", () => {
  it("posts demo persona with credentials included", async () => {
    const fetchMock = vi.fn(async () =>
      Response.json({
        sessionId: "ses_1",
        mode: "DEMO",
        isolationSessionId: "demo_1",
        expiresAt: "2026-12-20T23:00:00+08:00",
        logoutEndpoint: "/api/v1/auth/logout",
        accessToken: "tok_demo",
        tokenType: "Bearer",
        user: {
          userId: "coord-demo-1",
          username: "coord_1",
          displayName: "Koordinator Demo 1",
          role: "COORDINATOR",
          allowedCorridorIds: ["cor-tukad-badung"],
          assignedGateId: null,
          isDemo: true,
        },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const session = await loginDemo("coord_1");
    expect(session.mode).toBe("DEMO");
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/auth/demo",
      expect.objectContaining({
        method: "POST",
        credentials: "include",
        body: JSON.stringify({ persona: "coord_1" }),
      }),
    );
  });

  it("returns null on 401 UNAUTHENTICATED, SESSION_EXPIRED, or SESSION_REVOKED from fetchSession", async () => {
    for (const code of ["UNAUTHENTICATED", "SESSION_EXPIRED", "SESSION_REVOKED"]) {
      vi.stubGlobal(
        "fetch",
        vi.fn(async () =>
          Response.json({ error: { code, message: "Sesi tidak aktif." } }, { status: 401 }),
        ),
      );
      await expect(fetchSession()).resolves.toBeNull();
    }
  });

  it("throws API_UNAVAILABLE on non-JSON HTML responses or network failures", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response("<html>404</html>", {
            status: 404,
            headers: { "content-type": "text/html" },
          }),
      ),
    );
    await expect(fetchSession()).rejects.toMatchObject({
      status: 0,
      code: "API_UNAVAILABLE",
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Promise.reject(new TypeError("Failed to fetch"))),
    );
    await expect(fetchCorridorMaster("cor-tukad-badung")).rejects.toMatchObject({
      status: 0,
      code: "API_UNAVAILABLE",
    });
  });

  it("sends only mutated zone fields with expectedMasterVersion and surfaces 409 conflicts", async () => {
    const fetchMock = vi.fn(async () =>
      Response.json(
        {
          error: {
            code: "MASTER_VERSION_CONFLICT",
            message: "Versi master berubah.",
            currentRevision: 4,
            correlationId: "req_409",
          },
        },
        { status: 409 },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      updateZone("cor-tukad-badung", "hilir", { expectedMasterVersion: 2, safeCapacity: 11.5 }),
    ).rejects.toBeInstanceOf(ApiError);

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/corridors/cor-tukad-badung/zones/hilir",
      expect.objectContaining({
        method: "PATCH",
        credentials: "include",
        body: JSON.stringify({ expectedMasterVersion: 2, safeCapacity: 11.5 }),
      }),
    );

    await expect(
      updateZone("cor-tukad-badung", "hilir", { expectedMasterVersion: 2, safeCapacity: 11.5 }),
    ).rejects.toMatchObject({
      status: 409,
      code: "MASTER_VERSION_CONFLICT",
      currentRevision: 4,
    });
  });
});
