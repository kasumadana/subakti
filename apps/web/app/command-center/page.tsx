import { CommandCenter } from "@/features/command-center/CommandCenter";

export default async function CommandCenterPage({
  searchParams,
}: {
  searchParams: Promise<{ scenario?: string; lokasi?: string; jam?: string }>;
}) {
  const { scenario, lokasi, jam } = await searchParams;
  return (
    <CommandCenter
      key={[scenario, lokasi, jam].join(":")}
      scenario={scenario}
      location={lokasi}
      hour={jam}
    />
  );
}
