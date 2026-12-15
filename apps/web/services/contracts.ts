import type { Network, Plan, PlanAction } from "../domain";

/** Draft frontend boundary. No endpoint paths or server enums are assumed. */
export interface NetworkSource {
  load(signal?: AbortSignal): Promise<Network | null>;
}

// Only the isolated demo can step between predefined states synchronously.
// Server mutations will require version references and confirmed responses.
export interface MockGateway extends NetworkSource {
  transition(plan: Plan | null, action: PlanAction): Plan | null;
}
