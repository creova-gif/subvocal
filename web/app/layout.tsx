import type { Metadata } from "next";
import type { ReactNode } from "react";
import localFont from "next/font/local";
import "./globals.css";

// Self-hosted variable fonts (latin subset, woff2 in app/fonts/) — no
// build-time fetch, deterministic CI, no third-party request at runtime.
const display = localFont({
  src: "./fonts/archivo.woff2",
  weight: "100 900",
  variable: "--font-display",
});
const ui = localFont({
  src: "./fonts/inter.woff2",
  weight: "100 900",
  variable: "--font-ui",
});
const mono = localFont({
  src: "./fonts/jetbrains.woff2",
  weight: "100 800",
  variable: "--font-mono",
});
const hand = localFont({
  src: "./fonts/caveat.woff2",
  weight: "400 700",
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
