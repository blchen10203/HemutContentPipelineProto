// Every call to the Python API goes through here. 401 means the phrase cookie is missing or stale.
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, init);
  if (r.status === 401) {
    location.href = "/login";
    throw new Error("Log in first.");
  }
  let body: any = null;
  try {
    body = await r.json();
  } catch {
    // a timeout or crash page from Vercel is not JSON
  }
  if (!r.ok || body === null) throw new Error(body?.error ?? body?.detail ?? `HTTP ${r.status}`);
  return body as T;
}

export type AdView = {
  title: string; body: string; cta_text: string; cta_url: string;
  needs_approval: boolean; image: string | null; caption: string | null;
};
export type Usage = {
  calls: number; input_tokens: number; output_tokens: number; cache_read_input_tokens: number;
  cache_creation_input_tokens: number; thinking_tokens: number | null; usd_estimate: number | null;
};
export type ResultView = { pain: string; status: string; ads: AdView[]; usage?: Usage };
export type PlanItemView = { index: number; pain: string; origin: string; format: string; hemut_feature: string; reason: string };
