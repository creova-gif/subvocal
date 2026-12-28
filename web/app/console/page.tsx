import type { Metadata } from "next";
import Console from "./Console";

export const metadata: Metadata = {
  title: "Field Console",
  description:
    "Open a capture session, close it with hashed signal windows, run a " +
    "decode, mint a proof link.",
};

export default function Page() {
  return (
    <main className="console">
      <Console />
    </main>
  );
}
