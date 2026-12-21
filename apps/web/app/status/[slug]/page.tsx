import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Info } from "lucide-react";
import "@fontsource-variable/newsreader/standard.css";
import { Wordmark } from "@/components/Wordmark";
import { Preview } from "../tukad-badung/Preview";
import styles from "../tukad-badung/public.module.css";

export const metadata: Metadata = { title: "Status publik koridor" };

export default async function CorridorStatusPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  return (
    <div className={styles.page}>
      <header>
        <Link href="/" aria-label="Beranda Subakti">
          <Wordmark />
        </Link>
        <Link href="/command-center">
          <ArrowLeft size={16} /> Pusat kendali
        </Link>
      </header>
      <main>
        <h1>Status publik koridor</h1>
        <p className={styles.notice}>
          <Info size={18} />
          <span>
            <strong>Prototipe · Informasi publik.</strong> Jangan gunakan informasi ini sebagai
            peringatan resmi atau panduan pengoperasian pintu air. Ikuti informasi BPBD dan BMKG
            untuk kondisi nyata.
          </span>
        </p>
        <Preview slug={slug} />
      </main>
    </div>
  );
}
