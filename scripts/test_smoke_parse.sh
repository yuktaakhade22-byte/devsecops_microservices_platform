#!/usr/bin/env bash
# Self-test HTTP body/code splitting and JSON gating used by smoke-test.sh
set -euo pipefail

SMOKE_HTTP_BODY=""
SMOKE_HTTP_CODE=""

split_http_response() {
  local raw="$1"
  SMOKE_HTTP_BODY="${raw%$'\n__HTTP_CODE__'*}"
  SMOKE_HTTP_CODE="${raw##*$'\n__HTTP_CODE__'}"
}

assert_eq() {
  local got="$1" want="$2" label="$3"
  if [[ "$got" != "$want" ]]; then
    echo "FAIL ${label}: got=${got@Q} want=${want@Q}" >&2
    exit 1
  fi
}

raw='{"status":"ready"}'$'\n__HTTP_CODE__200'
split_http_response "$raw"
assert_eq "$SMOKE_HTTP_BODY" '{"status":"ready"}' "json body split"
assert_eq "$SMOKE_HTTP_CODE" "200" "json code split"

raw='Service Unavailable'$'\n__HTTP_CODE__503'
split_http_response "$raw"
assert_eq "$SMOKE_HTTP_BODY" "Service Unavailable" "text body split"
assert_eq "$SMOKE_HTTP_CODE" "503" "text code split"

if printf '%s' '{"access_token":"secret","token_type":"bearer"}' | jq -e . >/dev/null; then
  :
else
  echo "FAIL valid login JSON should parse" >&2
  exit 1
fi

if printf '%s' 'step: login
{"access_token":"x"}' | jq -e . >/dev/null 2>&1; then
  echo "FAIL polluted stdout must not be valid JSON document" >&2
  exit 1
fi

if printf '%s' 'not json at all' | jq -e . >/dev/null 2>&1; then
  echo "FAIL non-JSON should not parse" >&2
  exit 1
fi

echo "test_smoke_parse: ok"