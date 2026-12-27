import { NextResponse } from "next/server";

import { API, upstreamHeaders } from "@/lib/upstream";

/** GET proxy: provisioned tenants for the console's session form. */
export async function GET(req: Request) {
  const res = await fetch(`${API}/v1/tenants`, {
    cache: "no-store",
    headers: upstreamHeaders(req, "web:console"),
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
