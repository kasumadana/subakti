"use client";
import { createContext, useContext, useState, type ReactNode } from "react";
import { createMockGateway } from "@/services";
import type { Plan } from "@/domain";

function useSession(scenario?: string) {
  const [gateway] = useState(() => createMockGateway(scenario));
  const [plan, setPlan] = useState<Plan | null>(null);
  return { gateway, plan, setPlan };
}
const Demo = createContext<ReturnType<typeof useSession> | null>(null);
export function DemoSession({ children }: { children: ReactNode }) {
  const session = useSession();
  return <Demo.Provider value={session}>{children}</Demo.Provider>;
}
// Keep failure scenarios isolated from the plan shared within this tab.
export function useDemo(scenario?: string) {
  const shared = useContext(Demo);
  const isolated = useSession(scenario);
  return scenario && scenario !== "rain" ? isolated : (shared ?? isolated);
}
