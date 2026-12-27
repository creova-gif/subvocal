import { NextResponse } from "next/server";

import { API, upstreamHeaders } from "@/lib/upstream";

/** POST proxy: SignalRef[] close body → /v1/sessions/{id}/close. */
export async function POST(
  req: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  const body = await req.text();
  const res = await fetch(
    `${API}/v1/sessions/${encodeURIComponent(id)}/close`,
    {
      method: "POST",
      headers: upstreamHeaders(req, "web:console"),
      body,
    },
  );
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
