import { NextResponse } from "next/server";

const API = process.env.SUBVOCAL_API_URL ?? "http://localhost:8321";

/** GET proxy: provisioned tenants for the console's session form. */
export async function GET() {
  const res = await fetch(`${API}/v1/tenants`, { cache: "no-store" });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
