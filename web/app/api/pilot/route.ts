import { NextResponse } from "next/server";

import { API, upstreamHeaders } from "@/lib/upstream";

/** POST proxy: the public pilot-inquiry intake. Upstream POST
 * /v1/inquiries is the service's one unauthenticated write — no
 * caller identity is asserted beyond "public:web" server-side. */
export async function POST(req: Request) {
  const body = await req.json();
  const res = await fetch(`${API}/v1/inquiries`, {
    method: "POST",
    headers: upstreamHeaders(req, "public:web"),
    body: JSON.stringify(body),
  });
  const payload = await res.json();
  return NextResponse.json(payload, { status: res.status });
}
