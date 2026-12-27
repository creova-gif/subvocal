import { NextResponse } from "next/server";

import { API, upstreamHeaders } from "@/lib/upstream";

/**
 * Sessions list + open. The engine has no per-request API key — the
 * deployment's URL is the boundary; X-Actor is forwarded so the audit
 * chain attributes web writes to the console, not "api:anonymous".
 * When the deployment runs caller auth, SUBVOCAL_API_TOKEN is injected
 * server-side and the token becomes the audit actor.
 */
export async function GET(req: Request) {
  const res = await fetch(`${API}/v1/sessions`, {
    cache: "no-store",
    headers: upstreamHeaders(req, "web:console"),
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}

export async function POST(req: Request) {
  const body = await req.text();
  const res = await fetch(`${API}/v1/sessions`, {
    method: "POST",
    headers: upstreamHeaders(req, "web:console"),
    body,
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
