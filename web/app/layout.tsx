import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Archivo, Caveat, Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const display = Archivo({
  subsets: ["latin"],
  weight: ["600", "700", "800"],
  variable: "--font-display",
});
const ui = Inter({
  subsets: ["latin"],
  variable: "--font-ui",
});
const mono = JetBrains_Mono({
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
