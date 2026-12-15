import { CommandCenter } from "@/features/command-center/CommandCenter";

export default async function CommandCenterPage({
  searchParams,
}: {
  searchParams: Promise<{ scenario?: string }>;
}) {
  const { scenario } = await searchParams;
  return <CommandCenter key={scenario} scenario={scenario} />;
}
