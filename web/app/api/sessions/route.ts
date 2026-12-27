import { NextResponse } from "next/server";

const API = process.env.SUBVOCAL_API_URL ?? "http://localhost:8321";

/**
 * Sessions list + open. The engine has no per-request API key — the
 * deployment's URL is the boundary; X-Actor is forwarded so the audit
 * chain attributes web writes to the console, not "api:anonymous".
 */
export async function GET() {
  const res = await fetch(`${API}/v1/sessions`, { cache: "no-store" });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}

export async function POST(req: Request) {
  const body = await req.text();
  const res = await fetch(`${API}/v1/sessions`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Actor": req.headers.get("x-actor") ?? "web:console",
    },
    body,
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
