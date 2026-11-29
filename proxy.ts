import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

// Same token as server/auth.py gate_token: hex HMAC-SHA256 keyed by the phrase over "hemut-content-gate".
async function gateToken(phrase: string): Promise<string> {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey("raw", enc.encode(phrase), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign("HMAC", key, enc.encode("hemut-content-gate"));
  return Array.from(new Uint8Array(sig), (b) => b.toString(16).padStart(2, "0")).join("");
}

export async function proxy(request: NextRequest) {
  const phrase = process.env.APP_PASSWORD;
  // Same set as server/auth.py HOSTED: one missing variable must not open the site.
  const hosted = ["VERCEL", "VERCEL_ENV", "VERCEL_URL", "VERCEL_REGION", "AWS_LAMBDA_FUNCTION_NAME"].some((k) => process.env[k]);
  if (!phrase && !hosted) return NextResponse.next(); // local runs without a phrase: gate off
  // On Vercel without a phrase, no cookie can match, so every page goes to /login (and the API answers 503).
  const cookie = request.cookies.get("hemut_gate")?.value;
  if (phrase && cookie === (await gateToken(phrase))) return NextResponse.next();
  return NextResponse.redirect(new URL("/login", request.url));
}

// Pages only: /login itself, the API (it checks the cookie itself) and Next's static files are left alone.
export const config = { matcher: ["/((?!login|api/|_next/|favicon.ico).*)"] };
