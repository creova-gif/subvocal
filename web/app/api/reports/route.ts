import { NextResponse } from "next/server";

import { API, upstreamHeaders } from "@/lib/upstream";

/** GET proxy: tenant-scoped decode reports (console restores share/report state). */
export async function GET(req: Request) {
  const res = await fetch(`${API}/v1/reports`, {
    cache: "no-store",
    headers: upstreamHeaders(req, "web:console"),
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
