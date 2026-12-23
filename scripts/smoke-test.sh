#!/usr/bin/env bash
# login -> create job -> wait for done. Uses DEMO_PASSWORD from env (never echoed).
set -euo pipefail
: "${DEMO_PASSWORD:?}"
AUTH_URL="${AUTH_URL:-http://127.0.0.1:8001}"
API_URL="${API_URL:-http://127.0.0.1:8000}"

for _ in $(seq 1 60); do
  curl -fsS "${AUTH_URL}/health/ready" >/dev/null && curl -fsS "${API_URL}/health/ready" >/dev/null && break
  sleep 2
done

BODY="$(jq -nc --arg u demo --arg p "$DEMO_PASSWORD" '{username:$u,password:$p}')"
TOKEN="$(curl -fsS -X POST "${AUTH_URL}/auth/login" -H 'Content-Type: application/json' --data-binary "$BODY" | jq -r .access_token)"
[[ -n "$TOKEN" && "$TOKEN" != null ]] || { echo "login failed" >&2; exit 1; }

JOB="$(curl -fsS -X POST "${API_URL}/api/jobs" \
  -H "Authorization: Bearer ${TOKEN}" -H 'Content-Type: application/json' \
  --data-binary '{"text":"hello"}')"
JOB_ID="$(printf '%s' "$JOB" | jq -r .id)"

for _ in $(seq 1 90); do
  STATUS="$(curl -fsS "${API_URL}/api/jobs/${JOB_ID}" -H "Authorization: Bearer ${TOKEN}")"
  if printf '%s' "$STATUS" | jq -e '.status == "done" and .result == "HELLO"' >/dev/null; then
    echo "smoke ok job_id=${JOB_ID}"
    exit 0
  fi
  sleep 1
done
echo "job did not reach done: ${STATUS:-}" >&2
exit 1
