import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { band, formatDate, formatTime, lockKey, type Plan, type PlanAction } from "@/domain";
import { createHttpSource, createMockGateway, readPublicPlan } from "@/services";

describe("Atlas Tata Air", () => {
  it("distinguishes missing data, zero and capacity boundaries", () => {
    expect([null, undefined, NaN, 0, 79, 80, 100, 101].map(band)).toEqual([
      "unknown",
      "unknown",
      "unknown",
      "safe",
      "safe",
      "watch",
      "watch",
      "limit",
    ]);
  });

  it("displays the WITA date even at midnight and on machines in other timezones", () => {
    expect(formatTime("2026-12-14T16:00:00Z")).toBe("00.00");
    expect(formatDate("2026-12-14T16:00:00Z")).toBe("15 Des 2026");
    expect(formatTime("2026-12-15T16:00:00+08:00")).toBe("16.00");
  });

  it("supplies 24 hourly slots, stable identifiers and deterministic independent copies", async () => {
    const gateway = createMockGateway();
    const network = (await gateway.load())!;
    expect(network.baseline).toHaveLength(24);
    expect(network.gates).toHaveLength(4);
    expect(network.segments).toHaveLength(5);
    expect(network.parcels).toHaveLength(6);
    expect(network.clusters.reduce((sum, item) => sum + item.units, 0)).toBe(140);
    for (const [index, slot] of network.baseline.entries()) {
      expect(formatTime(slot.timestamp)).toBe(`${String(index).padStart(2, "0")}.00`);
      for (const { id } of network.segments) expect(slot.loads[id]).toBeTypeOf("number");
      for (const { id } of network.parcels) expect(slot.parcelStatus[id]).toBeTruthy();
      for (const { id } of network.gates) expect(slot.openings[id] % 10).toBe(0);
    }
    expect(network.baseline[16]).toMatchObject({ rain: 35, loads: { hilir: 128 } });
    network.baseline[16].rain = 0;
    expect((await gateway.load())?.baseline[16].rain).toBe(35);
  });

  it("keeps missing, stale, empty and unavailable data distinct", async () => {
    expect(await createMockGateway("empty").load()).toBeNull();
    await expect(createMockGateway("error").load()).rejects.toThrow();
    const missing = createMockGateway("missing");
    expect((await missing.load())?.baseline[16]).toMatchObject({
      rain: null,
      loads: { hilir: null },
    });
    expect(missing.transition(null, { type: "start" })).toBeNull();
    const stale = createMockGateway("stale");
    expect((await stale.load())?.stale).toBe(true);
    expect(stale.transition(null, { type: "start" })).toBeNull();
  });

  it("never falls back to simulated responses for HTTP errors", async () => {
    const decode = vi.fn();
    const source = (status: number) =>
      createHttpSource(async () => new Response(null, { status }), decode);
    await expect(source(403).load()).rejects.toThrow(/403/);
    await expect(source(204).load()).resolves.toBeNull();
    expect(decode).not.toHaveBeenCalled();
  });
});

describe("simulated decisions", () => {
  const storage = new Map<string, string>();
  beforeEach(() => {
    storage.clear();
    vi.stubGlobal("localStorage", {
      getItem: (key: string) => storage.get(key) ?? null,
      setItem: (key: string, value: string) => storage.set(key, value),
      removeItem: (key: string) => storage.delete(key),
    });
  });
  afterEach(() => vi.unstubAllGlobals());

  function session() {
    const gateway = createMockGateway();
    let current: Plan | null = null;
    const act = (action: PlanAction) => (current = gateway.transition(current, action));
    act({ type: "start" });
    const draft = act({ type: "review" })!;
    return { gateway, act, draft };
  }

  it("keeps the weather and horizon aligned while comparing the fixture", async () => {
    const { gateway, draft, act } = session();
    const { baseline } = (await gateway.load())!;
    const projection = (s: Plan["proposed"][number]) => [s.timestamp, s.rain, s.downstreamRain];
    expect(draft.proposed.map(projection)).toEqual(baseline.map(projection));
    expect(draft.proposed[16].openings["T-04"]).toBe(20);
    expect(act({ type: "reject" })).toBeNull();
    expect(readPublicPlan()).toBeNull();
  });

  it("enforces slot locks, rejects stale revisions and blocks invalid schedules", () => {
    const { gateway, draft, act } = session();
    const timestamp = draft.proposed[16].timestamp;
    const edit = (opening: number, locked = false) =>
      act({ type: "edit", gateId: "T-04", timestamp, opening, locked })!;
    expect(edit(35)).toBe(draft);
    const pinned = edit(20, true);
    expect(pinned.locked).toContain(lockKey("T-04", timestamp));
    expect(edit(40)).toBe(pinned);
    edit(20);
    const invalid = edit(100);
    expect(invalid.status).toBe("invalid");
    expect(invalid.proposed[16].loads.hilir).toBeNull();
    expect(gateway.transition(draft, { type: "approve" })).toBe(invalid);
    expect(act({ type: "approve" })).toBe(invalid);
    const restored = edit(20);
    expect(restored.status).toBe("draft");
    expect(restored.proposed[16].loads.hilir).toBe(draft.proposed[16].loads.hilir);
    expect(restored.revision).toBeGreaterThan(invalid.revision);
  });

  it("publishes only a final allowlisted schedule after every required confirmation", () => {
    const { act } = session();
    expect(act({ type: "approve" })?.status).toBe("pending");
    for (const gateId of ["T-01", "T-01", "T-02", "T-03", "invalid"]) {
      expect(act({ type: "ready", gateId })?.status).toBe("pending");
      expect(readPublicPlan()).toBeNull();
    }
    const final = act({ type: "ready", gateId: "T-04" })!;
    expect(final.status).toBe("final");
    expect(act({ type: "reject" })).toBe(final);
    const preview = {
      version: final.version,
      slots: final.proposed.map(({ timestamp, openings }) => ({ timestamp, openings })),
    };
    expect(readPublicPlan()).toEqual(preview);
    expect([...storage.values()].map((json) => JSON.parse(json))).toEqual([preview]);
    expect(act({ type: "reset" })).toBeNull();
    expect(readPublicPlan()).toBeNull();
  });

  it("reopens approval with a blocked gate fixed and readiness cleared", async () => {
    const { gateway, act, draft } = session();
    act({ type: "approve" });
    act({ type: "ready", gateId: "T-01" });
    const replan = act({ type: "block", gateId: "T-03" })!;
    expect(replan).toMatchObject({ status: "replanning", blocked: "T-03", ready: [] });
    expect(replan.version).toBeGreaterThan(draft.version);
    expect(act({ type: "approve" })).toBe(replan);
    const revised = act({ type: "review" })!;
    const actual = (await gateway.load())!.gates.find(({ id }) => id === "T-03")!.actual;
    expect(revised.proposed.every((s) => s.openings["T-03"] === actual)).toBe(true);
    expect(act({ type: "approve" })?.status).toBe("pending");
    expect(act({ type: "ready", gateId: "T-03" })?.ready).toHaveLength(0);
    for (const gateId of ["T-01", "T-02", "T-04"]) act({ type: "ready", gateId });
    expect(readPublicPlan()?.version).toBe(revised.version);
  });

  it("preserves the last published version during a new draft and ignores malformed previews", () => {
    const { act } = session();
    act({ type: "approve" });
    for (const gateId of ["T-01", "T-02", "T-03", "T-04"]) act({ type: "ready", gateId });
    const published = readPublicPlan()!;
    const { draft } = session();
    expect(draft.version).toBeGreaterThan(published.version);
    expect(readPublicPlan()).toEqual(published);
    const [key] = storage.keys();
    storage.set(key, JSON.stringify({ ...published, trace: "private" }));
    expect(readPublicPlan()).toEqual(published);
    storage.set(key, JSON.stringify({ ...published, slots: published.slots.slice(1) }));
    expect(readPublicPlan()).toBeNull();
    storage.set(key, "corrupt");
    expect(readPublicPlan()).toBeNull();
  });
});
