/**
 * Shared BFF upstream plumbing. `X-Actor` is forwarded so the audit
 * chain names the console operator; `Authorization` is injected from
 * SUBVOCAL_API_TOKEN when the deployment runs with caller auth
 * (SUBVOCAL_API_AUTH=required) so the credential never reaches the
 * browser.
 */
export const API = process.env.SUBVOCAL_API_URL ?? "http://localhost:8321";

export function upstreamHeaders(
  req: Request,
  fallbackActor: string,
): Record<string, string> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    "X-Actor": req.headers.get("x-actor") ?? fallbackActor,
  };
  const token = process.env.SUBVOCAL_API_TOKEN;
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
}
