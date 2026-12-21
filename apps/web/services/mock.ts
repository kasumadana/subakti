import { formatTime, lockKey, type Plan, type PlanAction, type Slot } from "../domain";
import { proposal, rainNetwork } from "../fixtures/hujan-hulu";
import type { MockGateway } from "./contracts";
import { clearPreview, publishPreview, readPublicPlan } from "./public-preview";

const { gates } = rainNetwork;

// Reuse projections only when all four slot inputs match a known fixture.
// A manual change does not produce a new hydraulic or economic calculation.
function withOpening(slot: Slot, gateId: string, opening: number): Slot {
  const openings = { ...slot.openings, [gateId]: opening };
  const reference = proposal.find((item) => item.timestamp === slot.timestamp);
  const match = reference && gates.every(({ id }) => openings[id] === reference.openings[id]);
  return {
    ...slot,
    openings,
    loads: match
      ? { ...reference.loads }
      : Object.fromEntries(Object.keys(slot.loads).map((id) => [id, null])),
    parcelStatus: match ? { ...reference.parcelStatus } : {},
  };
}

// The 100% case is a scripted rejection to exercise the approval UI. It is
// intentionally local to this scenario, never a real-world operating limit.
function demoIssue(slots: Slot[]) {
  for (const { timestamp, openings } of slots) {
    for (const [id, value] of Object.entries(openings)) {
      if (value === 100) {
        return `Simulasi menolak bukaan 100% di ${id} pukul ${formatTime(timestamp)} WITA. Ubah nilai untuk memeriksa ulang.`;
      }
    }
  }
  return null;
}

function edit(plan: Plan, action: Extract<PlanAction, { type: "edit" }>): Plan {
  const { gateId, timestamp, opening, locked } = action;
  const target = plan.proposed.find((item) => item.timestamp === timestamp);
  const key = lockKey(gateId, timestamp);
  if (
    !target ||
    target.isPastObservation ||
    !Number.isInteger(opening) ||
    opening < 0 ||
    opening > 100 ||
    opening % 10
  )
    return plan;
  if (plan.locked.includes(key) && target.openings[gateId] !== opening) return plan;

  const proposed = plan.proposed.map((item) =>
    item === target ? withOpening(item, gateId, opening) : item,
  );
  const issue = demoIssue(proposed);
  const locks = new Set(plan.locked);
  if (locked) locks.add(key);
  else locks.delete(key);
  return {
    ...plan,
    proposed,
    revision: plan.revision + 1,
    status: issue ? "invalid" : "draft",
    issue,
    locked: [...locks],
    trace: [
      ...plan.trace,
      `${gateId} · ${formatTime(timestamp)} WITA · ${opening}%${locked ? " terkunci" : ""}. Pemeriksaan simulasi ${issue ? "gagal" : "lolos"}.`,
    ],
  };
}

function nextState(plan: Plan | null, action: PlanAction): Plan | null {
  if (!plan) {
    if (action.type !== "start") return null;
    return {
      version: (readPublicPlan()?.version ?? 0) + 1,
      revision: 1,
      status: "running",
      proposed: [],
      ready: [],
      locked: [],
      blocked: null,
      issue: null,
      trace: [
        "Puncak hujan hulu pukul 16.00 WITA.",
        "Beban hilir melebihi kapasitas selama tiga jam.",
        "Usulan mengubah empat pintu air. Periksa juga dampaknya pada sawah.",
      ],
    };
  }
  if (action.type === "reset") {
    if (plan.status === "final" && readPublicPlan()?.version === plan.version) clearPreview();
    return null;
  }
  if (action.type === "review" && (plan.status === "running" || plan.status === "replanning")) {
    const blocked = gates.find(({ id }) => id === plan.blocked);
    const proposed = blocked
      ? plan.proposed.map((slot) =>
          slot.isPastObservation ? slot : withOpening(slot, blocked.id, blocked.actual),
        )
      : structuredClone(proposal);
    return {
      ...plan,
      proposed,
      status: "draft",
      trace: [...plan.trace, "Contoh draf lolos pemeriksaan simulasi."],
    };
  }

  if (
    "gateId" in action &&
    (action.gateId === plan.blocked || !gates.some(({ id }) => id === action.gateId))
  )
    return plan;
  if (plan.status === "draft" || plan.status === "invalid") {
    if (action.type === "reject") return null;
    if (action.type === "edit") return edit(plan, action);
    if (action.type === "approve" && plan.status === "draft" && !plan.issue) {
      return {
        ...plan,
        status: "pending",
        trace: [...plan.trace, `Koordinator menyetujui revisi ${plan.revision}.`],
      };
    }
  }
  if (plan.status !== "pending") return plan;
  if (action.type === "block" && !plan.blocked) {
    return {
      ...plan,
      status: "replanning",
      version: plan.version + 1,
      revision: 1,
      blocked: action.gateId,
      locked: plan.locked.filter((key) => !key.startsWith(`${action.gateId}@`)),
      ready: [],
      trace: [
        ...plan.trace,
        `Sumbatan di ${action.gateId}. Bukaan mengikuti kondisi awal. Persetujuan dan kesiapan perlu diulang.`,
      ],
    };
  }
  if (action.type === "ready" && !plan.ready.includes(action.gateId)) {
    const ready = [...plan.ready, action.gateId];
    const trace = [...plan.trace, `${action.gateId} siap dalam simulasi.`];
    if (!gates.every(({ id }) => id === plan.blocked || ready.includes(id)))
      return { ...plan, ready, trace };

    const final: Plan = { ...plan, ready, trace, status: "final" };
    return publishPreview(final)
      ? final
      : { ...final, issue: "Pratinjau publik gagal disimpan di peramban ini." };
  }
  return plan;
}

// Read-only preview. Never start a run or read a coordinator's local plan on the public page.
export async function loadDemoPreview() {
  const network = await createMockGateway().load();
  if (!network) throw new Error("Skenario hujan hulu tidak tersedia.");
  return {
    network,
    proposedLoads: proposal.map(({ timestamp, loads }) => ({ timestamp, load: loads.hilir })),
  };
}

export function createMockGateway(scenario = "rain"): MockGateway {
  let current: Plan | null = null;
  return {
    async load(signal) {
      signal?.throwIfAborted();
      if (scenario === "empty") return null;
      if (scenario === "error") throw new Error("Simulasi gagal memuat data jaringan.");
      const network = structuredClone(rainNetwork);
      if (scenario === "stale") {
        network.updatedAt = "2026-12-14T14:00:00+08:00";
        network.stale = true;
      }
      if (scenario === "missing") {
        const peak = network.baseline[16];
        peak.rain = peak.downstreamRain = peak.loads.hilir = null;
      }
      return network;
    },
    transition(plan, action) {
      if (plan !== current || ["stale", "error", "empty", "missing"].includes(scenario))
        return current;
      current = nextState(plan, action);
      return current;
    },
  };
}
