import "@fontsource-variable/newsreader/standard.css";
import { BaliExplorer } from "@/features/regions/BaliExplorer";
import { rainNetwork } from "@/fixtures/hujan-hulu";

export const metadata = { title: "Jaringan air Bali" };

export default async function BaliPage({
  searchParams,
}: {
  searchParams: Promise<{ lokasi?: string; jam?: string }>;
}) {
  const { lokasi, jam } = await searchParams;
  const selected = rainNetwork.segments.find((item) => item.id === lokasi);
  const slot = jam && /^([0-9]|1[0-9]|2[0-3])$/.test(jam) ? Number(jam) : 16;
  const context = selected
    ? {
        id: selected.id,
        hour: slot,
      }
    : null;
  return <BaliExplorer context={context} />;
}
