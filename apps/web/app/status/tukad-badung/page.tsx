import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Info } from "lucide-react";
import "@fontsource-variable/newsreader/standard.css";
import { Wordmark } from "@/components/Wordmark";
import { Preview } from "./Preview";
import styles from "./public.module.css";

export const metadata: Metadata = { title: "Status koridor Tukad Badung" };

export default function PublicPreview() {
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
        <h1>
          Tukad Badung, <span>Denpasar</span>
        </h1>
        <p className={styles.notice}>
          <Info size={18} />
          <span>
            <strong>Prototipe · Informasi publik.</strong> Jangan gunakan informasi ini sebagai
            peringatan resmi atau panduan pengoperasian pintu air. Ikuti informasi BPBD dan BMKG
            untuk kondisi nyata.
          </span>
        </p>
        <Preview slug="tukad-badung" />
      </main>
    </div>
  );
}
