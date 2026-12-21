import type { Plan, PublicPlan } from "../domain";
import { rainNetwork } from "../fixtures/hujan-hulu";

// Same-browser preview only. The real public route will receive an allowlisted
// response for a published version from the server.
// The public map has no draft allocations, forecasts or live risk data.
export const publicNetwork = {
  segments: rainNetwork.segments,
  gates: rainNetwork.gates.map(({ id, name, segmentId }) => ({ id, name, segmentId })),
};

const key = `subakti:preview:${rainNetwork.version}`;

export function publishPreview(plan: Plan): boolean {
  if (plan.status !== "final") return false;
  const preview: PublicPlan = {
    version: plan.version,
    slots: plan.proposed.map(({ timestamp, openings }) => ({ timestamp, openings })),
  };
  try {
    localStorage.setItem(key, JSON.stringify(preview));
    return true;
  } catch {
    return false;
  }
}

export function clearPreview() {
  try {
    localStorage.removeItem(key);
  } catch {
    // Private storage may be unavailable in a restricted browser.
  }
}

export function readPublicPlan(): PublicPlan | null {
  try {
    const data = JSON.parse(localStorage.getItem(key) ?? "null");
    if (
      !Number.isSafeInteger(data?.version) ||
      data.version < 1 ||
      !Array.isArray(data.slots) ||
      data.slots.length !== rainNetwork.baseline.length
    ) {
      return null;
    }
    const slots = [];
    for (const [index, { timestamp }] of rainNetwork.baseline.entries()) {
      const slot = data.slots[index];
      if (slot?.timestamp !== timestamp) return null;
      const openings: Record<string, number> = {};
      for (const { id } of rainNetwork.gates) {
        const value = slot.openings?.[id];
        if (!Number.isInteger(value) || value < 0 || value > 100 || value % 10 !== 0) return null;
        openings[id] = value;
      }
      slots.push({ timestamp, openings });
    }
    return { version: data.version, slots };
  } catch {
    return null;
  }
}
