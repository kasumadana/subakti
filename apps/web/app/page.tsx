import "@fontsource-variable/newsreader/standard.css";
import "@fontsource-variable/newsreader/standard-italic.css";
import { Landing } from "@/features/landing/Landing";
import { loadDemoPreview } from "@/services/mock";

export const metadata = { title: "Tata air Subak dan kawasan hilir" };

export default async function Home() {
  const preview = await loadDemoPreview();
  return <Landing {...preview} />;
}
