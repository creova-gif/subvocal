import { NextResponse } from "next/server";

const API = process.env.SUBVOCAL_API_URL ?? "http://localhost:8321";

/** POST proxy: decode request → /v1/sessions/{id}/decode. */
export async function POST(
  req: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  const body = await req.text();
  const res = await fetch(
    `${API}/v1/sessions/${encodeURIComponent(id)}/decode`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Actor": req.headers.get("x-actor") ?? "web:console",
      },
      body,
    },
  );
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
