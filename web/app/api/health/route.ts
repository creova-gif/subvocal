import { NextResponse } from "next/server";

import { API, upstreamHeaders } from "@/lib/upstream";

/** GET proxy: engine healthz — console status bar reads audit_head. */
export async function GET(req: Request) {
  const res = await fetch(`${API}/healthz`, {
    cache: "no-store",
    headers: upstreamHeaders(req, "web:console"),
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
