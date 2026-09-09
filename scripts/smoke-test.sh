#!/usr/bin/env bash
# ─── MCP Server API smoke test ───────────────────────────────────────
# Usage:  bash scripts/smoke-test.sh [BASE_URL]
# Defaults to http://localhost:8000
set -euo pipefail

BASE="${1:-http://localhost:8000}/api/v1"
echo "▶ Smoke testing API at $BASE"

login() { # email, password
  curl -s -X POST "$BASE/auth/login" -H "Content-Type: application/json" \
    -d "{\"email\":\"$1\",\"password\":\"$2\"}"
}

echo "── Login (admin)"
ADMIN=$(login admin@mcp.local admin123)
TOKEN=$(echo "$ADMIN" | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
echo "   token OK"

echo "── Get current user"
curl -s "$BASE/auth/me" -H "Authorization: Bearer $TOKEN"
echo

echo "── List contexts"
curl -s "$BASE/contexts" -H "Authorization: Bearer $TOKEN" | python3 -m json.tool | head -20

echo "── Admin stats"
curl -s "$BASE/admin/stats" -H "Authorization: Bearer $TOKEN"
echo

echo "── Review queue (reviewer)"
REV=$(login reviewer@mcp.local reviewer123)
RTOKEN=$(echo "$REV" | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl -s "$BASE/reviews?status=pending_review" -H "Authorization: Bearer $RTOKEN" | python3 -c \
  "import sys,json; d=json.load(sys.stdin); print(f'   {len(d)} pending reviews')"

echo "── Health"
curl -s "${BASE%/api/v1}/health"
echo
echo "✓ Smoke test complete"
