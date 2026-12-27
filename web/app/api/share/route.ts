import { NextResponse } from "next/server";

const API = process.env.SUBVOCAL_API_URL ?? "http://localhost:8321";

/**
 * POST proxy: {report_id} → /v1/reports/{id}/share.
 * Injects the deployment's license token server-side so it never ships
 * to the client. The console only ever sees the resulting share path.
 */
export async function POST(req: Request) {
  const license = process.env.SUBVOCAL_DEMO_LICENSE;
  if (!license) {
    return NextResponse.json(
      { error: "no license configured (set SUBVOCAL_DEMO_LICENSE)" },
      { status: 403 },
    );
  }
  const body = (await req.json()) as { report_id?: string };
  if (!body.report_id) {
    return NextResponse.json({ error: "missing report_id" }, { status: 400 });
  }
  const res = await fetch(
    `${API}/v1/reports/${encodeURIComponent(body.report_id)}/share`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Actor": req.headers.get("x-actor") ?? "web:ops",
      },
      body: JSON.stringify({ license }),
    },
  );
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
