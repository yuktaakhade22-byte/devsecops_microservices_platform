#!/usr/bin/env bash
# login -> create job -> wait for done. Uses DEMO_PASSWORD from env (never echoed).
set -euo pipefail
: "${DEMO_PASSWORD:?}"
AUTH_URL="${AUTH_URL:-http://127.0.0.1:8001}"
API_URL="${API_URL:-http://127.0.0.1:8000}"
WORKER_URL="${WORKER_URL:-http://127.0.0.1:8002}"

smoke_service_logs() {
  for c in platform-auth platform-api platform-worker; do
    echo "========== logs ${c} (last 30) ==========" >&2
    docker logs --tail=30 "$c" 2>&1 || true
  done
}

safe_response_body() {
  local body="$1"
  if printf '%s' "$body" | jq -e . >/dev/null 2>&1; then
    printf '%s' "$body" | jq -c 'if type == "object" and has("access_token") then .access_token = "<redacted>" else . end'
  else
    printf '%s' "$body"
  fi
}

smoke_http_fail() {
  local step="$1" url="$2" code="$3" body="$4"
  echo "step failed: ${step}" >&2
  echo "URL: ${url}" >&2
  echo "HTTP status: ${code}" >&2
  echo "response body: $(safe_response_body "$body")" >&2
  smoke_service_logs
  exit 22
}

# Sets SMOKE_HTTP_BODY and SMOKE_HTTP_CODE from a curl raw response.
split_http_response() {
  local raw="$1"
  SMOKE_HTTP_BODY="${raw%$'\n__HTTP_CODE__'*}"
  SMOKE_HTTP_CODE="${raw##*$'\n__HTTP_CODE__'}"
}

# Requires 2xx; prints body only to stdout (step name goes to stderr).
http_json() {
  local method="$1" url="$2" step="$3"
  shift 3
  echo "step: ${step}" >&2
  local raw
  if ! raw="$(curl -sS -w $'\n__HTTP_CODE__%{http_code}' -X "$method" "$url" "$@")"; then
    echo "step failed: ${step}" >&2
    echo "URL: ${url}" >&2
    echo "curl error (no HTTP response)" >&2
    smoke_service_logs
    exit 22
  fi
  split_http_response "$raw"
  if [[ "$SMOKE_HTTP_CODE" =~ ^2 ]]; then
    printf '%s' "$SMOKE_HTTP_BODY"
    return 0
  fi
  smoke_http_fail "$step" "$url" "$SMOKE_HTTP_CODE" "$SMOKE_HTTP_BODY"
}

parse_json_field() {
  local step="$1" body="$2" jq_filter="$3"
  if ! printf '%s' "$body" | jq -e . >/dev/null 2>&1; then
    echo "step failed: ${step} (response body is not JSON)" >&2
    echo "response body: $(safe_response_body "$body")" >&2
    smoke_service_logs
    exit 22
  fi
  printf '%s' "$body" | jq -r "$jq_filter"
}

wait_ready() {
  local url="$1" name="$2"
  echo "step: readiness (${name})" >&2
  local attempt=1
  while [ "$attempt" -le 90 ]; do
    local raw
    if raw="$(curl -sS -w $'\n__HTTP_CODE__%{http_code}' "$url")"; then
      split_http_response "$raw"
      if [[ "$SMOKE_HTTP_CODE" == "200" ]]; then
        return 0
      fi
      if [ "$attempt" -eq 90 ]; then
        smoke_http_fail "readiness (${name})" "$url" "$SMOKE_HTTP_CODE" "$SMOKE_HTTP_BODY"
      fi
    elif [ "$attempt" -eq 90 ]; then
      echo "step failed: readiness (${name})" >&2
      echo "URL: ${url}" >&2
      echo "curl error (no HTTP response)" >&2
      smoke_service_logs
      exit 22
    fi
    sleep 2
    attempt=$((attempt + 1))
  done
}

wait_ready "${AUTH_URL}/health/ready" "auth"
wait_ready "${API_URL}/health/ready" "api"
wait_ready "${WORKER_URL}/health/ready" "worker"

BODY="$(jq -nc --arg u demo --arg p "$DEMO_PASSWORD" '{username:$u,password:$p}')"
LOGIN_JSON="$(http_json POST "${AUTH_URL}/auth/login" "login" \
  -H 'Content-Type: application/json' --data-binary "$BODY")"
TOKEN="$(parse_json_field "login" "$LOGIN_JSON" .access_token)"
[[ -n "$TOKEN" && "$TOKEN" != null ]] || {
  echo "step failed: login (no access_token in response)" >&2
  smoke_service_logs
  exit 1
}

JOB="$(http_json POST "${API_URL}/api/jobs" "create job" \
  -H "Authorization: Bearer ${TOKEN}" -H 'Content-Type: application/json' \
  --data-binary '{"text":"hello"}')"
JOB_ID="$(parse_json_field "create job" "$JOB" .id)"

for _ in $(seq 1 90); do
  STATUS="$(http_json GET "${API_URL}/api/jobs/${JOB_ID}" "get job" \
    -H "Authorization: Bearer ${TOKEN}")"
  if printf '%s' "$STATUS" | jq -e '.status == "done" and .result == "HELLO"' >/dev/null 2>&1; then
    echo "smoke ok job_id=${JOB_ID}"
    exit 0
  fi
  sleep 1
done

echo "step failed: get job (timeout waiting for done)" >&2
echo "URL: ${API_URL}/api/jobs/${JOB_ID}" >&2
if printf '%s' "$STATUS" | jq -e . >/dev/null 2>&1; then
  echo "last job status: $(printf '%s' "$STATUS" | jq -c '{status,result}')" >&2
else
  echo "last job status (non-JSON): $(safe_response_body "$STATUS")" >&2
fi
smoke_service_logs
exit 1