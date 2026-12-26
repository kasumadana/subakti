import { CommandCenter } from "@/features/command-center/CommandCenter";

export default async function CommandCenterPage({
  searchParams,
}: {
  searchParams: Promise<{ scenario?: string; lokasi?: string; jam?: string; mode?: string }>;
}) {
  const { scenario, lokasi, jam, mode } = await searchParams;
  return (
    <CommandCenter
      key={[mode, scenario, lokasi, jam].join(":")}
      mode={mode}
      scenario={scenario}
      location={lokasi}
      hour={jam}
    />
  );
}
