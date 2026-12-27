import type { Metadata } from "next";
import "@fontsource-variable/inter/index.css";
import "@fontsource-variable/jetbrains-mono/index.css";
import "@cloudflare/kumo/styles/standalone";
import "@/styles/tokens.css";
import "@/styles/globals.css";
import { KumoProviders } from "@/components/KumoProviders";
import { DemoSession } from "@/features/approval/DemoSession";

export const metadata: Metadata = {
  title: { default: "Subakti", template: "%s · Subakti" },
  description: "Pengelolaan jaringan irigasi Subak dan drainase perkotaan Bali.",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="id" data-theme="kumo" data-mode="light" data-scroll-behavior="smooth">
      <body>
        <KumoProviders>
          <DemoSession>{children}</DemoSession>
        </KumoProviders>
      </body>
    </html>
  );
}
