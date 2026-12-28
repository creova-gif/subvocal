import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Caveat, IBM_Plex_Mono, Inter, Zilla_Slab } from "next/font/google";
import "./globals.css";

const display = Zilla_Slab({
  subsets: ["latin"],
  weight: ["600", "700"],
  variable: "--font-display",
});
const ui = Inter({
  subsets: ["latin"],
  variable: "--font-ui",
});
const mono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "600"],
  variable: "--font-mono",
});
const hand = Caveat({
  subsets: ["latin"],
  weight: ["500"],
  variable: "--font-hand",
});

export const metadata: Metadata = {
  title: {
    default: "Subvocal — the voice you don't have to speak",
    template: "%s — Subvocal",
  },
  description:
    "Silent-speech EMG decode with verifiable proof. Zero audio, " +
    "hash-chained audit, honest rejection. Field console and " +
    "partner-verifiable proof-of-decode pages.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html
      lang="en"
      className={`${display.variable} ${ui.variable} ${mono.variable} ${hand.variable}`}
    >
      <body>{children}</body>
    </html>
  );
}
