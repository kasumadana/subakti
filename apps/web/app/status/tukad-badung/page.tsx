import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, Info } from "@phosphor-icons/react/ssr";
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
        <Link href="/command-center" className={styles.backLink}>
          <ArrowLeft size={15} aria-hidden="true" /> Pusat kendali
        </Link>
      </header>
      <main>
        <h1>
          Tukad Badung, <span>Denpasar</span>
        </h1>
        <p className={styles.notice}>
          <Info size={16} aria-hidden="true" />
          <span>
            Prototipe informasi publik. Ikuti informasi resmi BPBD dan BMKG untuk kondisi lapangan.
          </span>
        </p>
        <Preview slug="tukad-badung" />
      </main>
    </div>
  );
}
