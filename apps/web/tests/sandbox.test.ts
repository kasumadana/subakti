import { expect, it, vi } from "vitest";
import {
  createSandboxSession,
  fetchCurrentSandboxSession,
  resetCurrentSandboxSession,
} from "../services/sandbox";

it("calls sandbox session create, inspect, and reset endpoints with expected contracts", async () => {
  const spy = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(
      Response.json(
        {
          sandboxSessionId: "sbx_1",
          corridorId: "cor-tukad-badung",
          mode: "SANDBOX",
          scenarioKey: "crisis-sim",
          status: "ACTIVE",
          resetCount: 0,
          createdAt: "2026-12-26T15:00:00+08:00",
          lastResetAt: null,
          expiresAt: "2026-12-26T23:00:00+08:00",
        },
        { status: 201 },
      ),
    )
    .mockResolvedValueOnce(
      Response.json({
        sandboxSessionId: "sbx_1",
        corridorId: "cor-tukad-badung",
        mode: "SANDBOX",
        scenarioKey: "crisis-sim",
        status: "ACTIVE",
        resetCount: 0,
        createdAt: "2026-12-26T15:00:00+08:00",
        lastResetAt: null,
        expiresAt: "2026-12-26T23:00:00+08:00",
      }),
    )
    .mockResolvedValueOnce(
      Response.json({
        sandboxSessionId: "sbx_1",
        status: "ACTIVE",
        resetCount: 1,
        lastResetAt: "2026-12-26T15:05:00+08:00",
        deletedCounts: { agent_runs: 1 },
        deduplicated: false,
      }),
    );

  const created = await createSandboxSession({
    corridorId: "cor-tukad-badung",
    scenarioKey: "crisis-sim",
  });
  expect(created.mode).toBe("SANDBOX");
  expect(spy).toHaveBeenNthCalledWith(
    1,
    "/api/v1/sandbox/sessions",
    expect.objectContaining({
      method: "POST",
      credentials: "include",
      body: JSON.stringify({ corridorId: "cor-tukad-badung", scenarioKey: "crisis-sim" }),
    }),
  );

  const current = await fetchCurrentSandboxSession();
  expect(current.sandboxSessionId).toBe("sbx_1");

  const reset = await resetCurrentSandboxSession({ idempotencyKey: "idem-sbx-1" });
  expect(reset.resetCount).toBe(1);
  expect(spy).toHaveBeenNthCalledWith(
    3,
    "/api/v1/sandbox/sessions/current/reset",
    expect.objectContaining({
      method: "POST",
      credentials: "include",
      body: JSON.stringify({ idempotencyKey: "idem-sbx-1" }),
    }),
  );

  spy.mockRestore();
});
