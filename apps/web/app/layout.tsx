import { DemoSession } from "@/features/approval/DemoSession";
import type { Metadata } from "next";
import "@fontsource-variable/atkinson-hyperlegible-next/index.css";
import "@/styles/tokens.css";
import "@/styles/globals.css";

export const metadata: Metadata = {
  title: { default: "Pusat kendali · Subakti", template: "%s · Subakti" },
  description: "Prototipe tata air Subak dan pemantauan beban saluran Tukad Badung.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="id">
      <body>
        <DemoSession>{children}</DemoSession>
      </body>
    </html>
  );
}
