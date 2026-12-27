import { NextResponse } from "next/server";

import { API, upstreamHeaders } from "@/lib/upstream";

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
      headers: upstreamHeaders(req, "web:console"),
      body,
    },
  );
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
