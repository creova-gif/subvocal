import { NextResponse } from "next/server";

import { API, upstreamHeaders } from "@/lib/upstream";

/** GET proxy: registered command lexicons (decode needs lexicon_id). */
export async function GET(req: Request) {
  const res = await fetch(`${API}/v1/lexicons`, {
    cache: "no-store",
    headers: upstreamHeaders(req, "web:console"),
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
