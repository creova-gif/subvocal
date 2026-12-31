import { NextResponse } from "next/server";

import { API, upstreamHeaders } from "@/lib/upstream";

/** GET proxy: devices, optionally ?tenant= filtered for the form. */
export async function GET(req: Request) {
  const tenant = new URL(req.url).searchParams.get("tenant");
  const qs = tenant ? `?tenant=${encodeURIComponent(tenant)}` : "";
  const res = await fetch(`${API}/v1/devices${qs}`, {
    cache: "no-store",
    headers: upstreamHeaders(req, "web:console"),
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
