#!/bin/bash
# Protocol-level smoke test for redash-mcp-pilot (curl only).
# Usage: bash scripts/smoke.sh [base_url]    default http://localhost:8000/mcp
set +e

URL="${1:-http://localhost:8000/mcp}"
PASS=0
FAIL=0

echo "========================================="
echo "  redash-mcp-pilot smoke test"
echo "  URL: $URL"
echo "========================================="

# ---- 1. Initialize ----
echo "[1/4] Initialize..."
RESP=$(curl -sS -m 15 -i -X POST "$URL" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"smoke","version":"1.1"}}}')

SID=$(echo "$RESP" | grep -i 'mcp-session-id:' | head -1 | awk '{print $2}' | tr -d '\r\n')
BODY=$(echo "$RESP" | sed -n '/^data:/,$p' | sed 's/^data: //')

if echo "$BODY" | grep -q '"serverInfo"'; then
  echo "  OK | session=$SID"
  PASS=$((PASS+1))
else
  echo "  FAILED"; echo "$RESP" | head -20
  exit 1
fi

# ---- 2. notifications/initialized ----
echo "[2/4] notifications/initialized..."
curl -sS -m 10 -X POST "$URL" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "mcp-session-id: $SID" \
  -d '{"jsonrpc":"2.0","method":"notifications/initialized"}' > /dev/null
echo "  OK"; PASS=$((PASS+1))

# ---- 3. tools/list (expect 40) ----
echo "[3/4] tools/list..."
RESP=$(curl -sS -m 15 -X POST "$URL" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "mcp-session-id: $SID" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}')
BODY=$(echo "$RESP" | sed -n '/^data:/,$p' | sed 's/^data: //')
COUNT=$(echo "$BODY" | grep -oE '"name":"[a-z_]+","description"' | wc -l)
if [ "$COUNT" -eq 40 ]; then
  echo "  OK | tools: $COUNT"; PASS=$((PASS+1))
else
  echo "  FAILED | tools: $COUNT (expected 40)"; FAIL=$((FAIL+1))
fi

# ---- 4. redash_help ----
echo "[4/4] tools/call redash_help..."
RESP=$(curl -sS -m 15 -X POST "$URL" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "mcp-session-id: $SID" \
  -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"redash_help","arguments":{}}}')
BODY=$(echo "$RESP" | sed -n '/^data:/,$p' | sed 's/^data: //')
if echo "$BODY" | grep -qE 'total_tools\\?":\\? ?40'; then
  echo "  OK"; PASS=$((PASS+1))
else
  echo "  FAILED"; echo "$BODY" | head -c 400; FAIL=$((FAIL+1))
fi

echo "========================================="
echo "  PASS: $PASS  FAIL: $FAIL"
[ "$FAIL" -eq 0 ] && echo "  OVERALL: PASS" || echo "  OVERALL: FAIL"
echo "========================================="
exit $FAIL
