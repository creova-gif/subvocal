import { NextResponse } from "next/server";

const API = process.env.SUBVOCAL_API_URL ?? "http://localhost:8321";

/** GET proxy: registered command lexicons (decode needs lexicon_id). */
export async function GET() {
  const res = await fetch(`${API}/v1/lexicons`, { cache: "no-store" });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
