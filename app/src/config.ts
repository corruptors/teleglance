/**
 * TeleGlance app config (phase 2b).
 *
 * The app fetches its digest from the TeleGlance backend
 * (backend/server.py in this repo). The default URL is the backend on
 * the same machine — right for the simulator, where the app and the
 * backend share a host. On a real phone the backend must be reachable
 * from the phone (LAN or public URL): rebuild with
 *   VITE_TELEGLANCE_BACKEND=https://your-host/digest npm run build
 * and whitelist that origin in app.json (the 127.0.0.1 origin is
 * whitelisted there now). If the fetch fails or times out, the app
 * falls back to the bundled snapshot in src/data.json.
 */
export const BACKEND_DIGEST_URL: string =
  (import.meta.env.VITE_TELEGLANCE_BACKEND as string | undefined) ??
  "http://127.0.0.1:8791/digest";

/** Give a cold backend (LLM gist step) a chance, then fall back. */
export const FETCH_TIMEOUT_MS = 20_000;
