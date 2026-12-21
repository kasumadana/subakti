import type { Metadata } from "next";
import { MasterDataWorkspace } from "@/features/master-data/MasterDataWorkspace";

export const metadata: Metadata = {
  title: "Master data",
};

export default function MasterDataPage() {
  return <MasterDataWorkspace />;
}
