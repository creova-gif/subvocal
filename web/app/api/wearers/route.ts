import { NextResponse } from "next/server";

const API = process.env.SUBVOCAL_API_URL ?? "http://localhost:8321";

/** GET proxy: wearers, optionally ?tenant= filtered for the form. */
export async function GET(req: Request) {
  const tenant = new URL(req.url).searchParams.get("tenant");
  const qs = tenant ? `?tenant=${encodeURIComponent(tenant)}` : "";
  const res = await fetch(`${API}/v1/wearers${qs}`, { cache: "no-store" });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
