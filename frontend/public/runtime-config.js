/**
 * Runtime API base override — FRAG-5 fix.
 *
 * NEXT_PUBLIC_API_URL is baked into the JS bundle at build time. To change
 * where the browser calls the backend WITHOUT rebuilding the image, drop a
 * modified copy of this file over /app/public/runtime-config.js in the running
 * container (e.g. docker compose volume mount or a k8s ConfigMap) and hard-refresh.
 *
 * Example override:
 *   window.__MCP_API_URL__ = "https://api.example.com/api/v1";
 *
 * When __MCP_API_URL__ is null/empty, lib/api.ts falls back to the build-time
 * NEXT_PUBLIC_API_URL, then to the same-origin /api/v1 (nginx proxy).
 */
window.__MCP_API_URL__ = null;