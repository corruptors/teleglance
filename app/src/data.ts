/**
 * Digest loading (phase 2b): fetch from the TeleGlance backend, fall
 * back to the bundled snapshot.
 *
 * The backend payload has the same shape as the bundled data.json
 * (counts + queue), plus per-item gist_source / draft fields. Anything
 * that does not match the shape, a network error, or a timeout lands
 * on the bundled snapshot so the glasses never show an empty queue.
 */
import { BACKEND_DIGEST_URL, FETCH_TIMEOUT_MS } from "./config";
import { bundledDigest, type DigestData } from "./pages";

export interface LoadedDigest {
  data: DigestData;
  /** Human-readable origin, for the status log. */
  origin: string;
}

function isDigestData(value: unknown): value is DigestData {
  if (typeof value !== "object" || value === null) return false;
  const v = value as { counts?: unknown; queue?: unknown };
  return (
    typeof v.counts === "object" &&
    v.counts !== null &&
    Array.isArray(v.queue)
  );
}

export async function loadDigest(
  log: (line: string) => void,
): Promise<LoadedDigest> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), FETCH_TIMEOUT_MS);
  try {
    const resp = await fetch(BACKEND_DIGEST_URL, {
      signal: controller.signal,
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const json: unknown = await resp.json();
    if (!isDigestData(json)) throw new Error("unexpected payload shape");
    log(`digest fetched from backend: ${BACKEND_DIGEST_URL}`);
    return { data: json, origin: "backend" };
  } catch (err) {
    log(
      `backend fetch failed (${String(err)}) — ` +
        `using the bundled snapshot instead.`,
    );
    return { data: bundledDigest, origin: "bundled snapshot" };
  } finally {
    clearTimeout(timer);
  }
}
