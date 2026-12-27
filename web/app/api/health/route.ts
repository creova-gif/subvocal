import { NextResponse } from "next/server";

const API = process.env.SUBVOCAL_API_URL ?? "http://localhost:8321";

/** GET proxy: engine healthz — console status bar reads audit_head. */
export async function GET() {
  const res = await fetch(`${API}/healthz`, { cache: "no-store" });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
