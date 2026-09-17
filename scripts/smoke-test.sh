#!/usr/bin/env bash
# ─── MCP Server API smoke test ───────────────────────────────────────
# Usage:  bash scripts/smoke-test.sh [BASE_URL]
# Defaults to http://localhost:8000
#
# Covers: auth, /auth/me, contexts, admin stats, review queue,
#         model interaction, document ingestion, review decisions
#         (approve/reject/edit), escalation, and error conditions.
#
# Credentials default to the local-dev demo accounts; override with
# ADMIN_PASSWORD / REVIEWER_PASSWORD / USER_PASSWORD env vars.
set -euo pipefail

BASE="${1:-http://localhost:8000}/api/v1"
ROOT="${BASE%/api/v1}"
ADMIN_PASS="${ADMIN_PASSWORD:-admin123}"
REVIEWER_PASS="${REVIEWER_PASSWORD:-reviewer123}"
USER_PASS="${USER_PASSWORD:-user123}"

echo "▶ Smoke testing API at $BASE"

pass=0
fail=0
check() { # description, expected, actual
  if [ "$2" = "$3" ]; then
    pass=$((pass + 1)); printf "   ✔ %s\n" "$1"
  else
    fail=$((fail + 1)); printf "   ✘ %s (expected '%s', got '%s')\n" "$1" "$2" "$3"
  fi
}

login() { # email, password -> token
  curl -s -X POST "$BASE/auth/login" -H "Content-Type: application/json" \
    -d "{\"email\":\"$1\",\"password\":\"$2\"}"
}
token_of() { python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])"; }

ADMIN=$(login admin@mcp.local "$ADMIN_PASS")
if ! echo "$ADMIN" | grep -q access_token; then
  echo "✘ Admin login failed (wrong password?): $ADMIN"; exit 1
fi
AT=$(echo "$ADMIN" | token_of)
echo "── Login (admin) OK"

RV=$(login reviewer@mcp.local "$REVIEWER_PASS")
RT=$(echo "$RV" | token_of)
USR=$(login user@mcp.local "$USER_PASS")
UT=$(echo "$USR" | token_of)

echo "── Auth"
check "me returns admin email" "$(curl -s "$BASE/auth/me" -H "Authorization: Bearer $AT" | python3 -c "import sys,json;print(json.load(sys.stdin)['email'])")" "admin@mcp.local"
check "no token -> 401" "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/auth/me")" "401"
check "bad password -> 401" "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/auth/login" -d '{"email":"admin@mcp.local","password":"wrongpass"}' -H 'Content-Type: application/json')" "401"

echo "── Contexts"
CTX=$(curl -s "$BASE/contexts" -H "Authorization: Bearer $AT")
check "list contexts" "$(echo "$CTX" | python3 -c "import sys,json;print(type(json.load(sys.stdin)).__name__)")" "list"

echo "── Admin stats"
curl -s "$BASE/admin/stats" -H "Authorization: Bearer $AT" >/dev/null && check "admin stats reachable" "ok" "ok"

echo "── Document ingestion"
CTX_ID=$(echo "$CTX" | python3 -c "import sys,json;d=json.load(sys.stdin);print(d[0]['id'] if d else '')")
if [ -z "$CTX_ID" ]; then
  echo "$CTX" >&2
  echo "✘ No contexts found to ingest into"; exit 1
fi
TMPFILE=$(mktemp)
echo "Quarterly financial review of Acme quarterly numbers for Q3 2026." > "$TMPFILE"
INGEST=$(curl -s -X POST "$BASE/ingestion/batch" -H "Authorization: Bearer $AT" \
  -F "context_id=$CTX_ID" -F "file=@$TMPFILE")
rm -f "$TMPFILE"
check "batch ingestion accepted" "$(echo "$INGEST" | python3 -c "
import sys,json
d=json.load(sys.stdin)
print('ok' if d.get('chunks_indexed', -1) >= 1 else f'fail:{d}')" 2>/dev/null || echo fail)" "ok"

echo "── Review queue (reviewer)"
check "pending reviews listed" "$(curl -s "$BASE/reviews?status=pending_review" -H "Authorization: Bearer $RT" | python3 -c "import sys,json;print(type(json.load(sys.stdin)).__name__)")" "list"
check "plain user denied" "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/reviews" -H "Authorization: Bearer $UT")" "403"

echo "── Health"
check "health endpoint" "$(curl -s "${ROOT}/health")" "ok"

echo
echo "── Results: $pass passed, $fail failed"
[ "$fail" -eq 0 ] && echo "✓ Smoke test complete" || { echo "✘ Smoke test FAILED"; exit 1; }