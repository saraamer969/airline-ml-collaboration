#!/usr/bin/env bash
# End-to-end quality gate for the full Docker Compose stack.
# Exercises: UI serving, nginx -> PHP proxy, CORS, register/login, catalog,
# research inference (prediction + confidence + SHAP + what-if), record
# submission, listing, details, deletion and logout.
#
# Usage: FRONTEND_URL=http://localhost:4200 BACKEND_URL=http://localhost:8080 ./run_e2e.sh
set -uo pipefail

FRONTEND_URL="${FRONTEND_URL:-http://localhost:4200}"
BACKEND_URL="${BACKEND_URL:-http://localhost:8080}"
ORIGIN="${E2E_ORIGIN:-http://localhost:4200}"
API="$BACKEND_URL/api"
PASS=0
FAIL=0
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

ok()   { PASS=$((PASS + 1)); printf '  \033[32mPASS\033[0m %s\n' "$1"; }
bad()  { FAIL=$((FAIL + 1)); printf '  \033[31mFAIL\033[0m %s\n' "$1"; [ -n "${2:-}" ] && printf '       %s\n' "$2"; }
check() { if eval "$2"; then ok "$1"; else bad "$1" "${3:-}"; fi; }

# req METHOD URL [JSON] [TOKEN] -> sets $STATUS and $BODY
req() {
  local method="$1" url="$2" data="${3:-}" token="${4:-}"
  local args=(-s -o "$TMP/body" -w '%{http_code}' -X "$method" -H 'Content-Type: application/json')
  [ -n "$token" ] && args+=(-H "Authorization: Bearer $token")
  [ -n "$data" ] && args+=(--data "$data")
  STATUS="$(curl "${args[@]}" "$url")"
  BODY="$(cat "$TMP/body")"
}
jqb() { echo "$BODY" | jq -r "$1"; }

wait_for() {
  local url="$1" name="$2"
  for _ in $(seq 1 60); do
    curl -sf "$url" >/dev/null 2>&1 && { echo "  $name is up"; return 0; }
    sleep 3
  done
  echo "  $name did not become ready: $url"; exit 1
}

passenger() { # $1 = rating for service features, $2 = class, $3 = travel type
  jq -n --argjson r "$1" --arg c "$2" --arg t "$3" '{
    "Gender":"Female","Customer Type":"Loyal Customer","Age":38,"Type of Travel":$t,
    "Class":$c,"Flight Distance":1800,
    "Inflight wifi service":$r,"Departure/Arrival time convenient":$r,"Ease of Online booking":$r,
    "Gate location":3,"Food and drink":$r,"Online boarding":$r,"Seat comfort":$r,
    "Inflight entertainment":$r,"On-board service":$r,"Leg room service":$r,"Baggage handling":$r,
    "Checkin service":$r,"Inflight service":$r,"Cleanliness":$r,
    "Departure Delay in Minutes":0,"Arrival Delay in Minutes":0}'
}

echo "== Waiting for services"
wait_for "$API/health" "backend-php"
wait_for "$FRONTEND_URL/" "frontend"

echo "== 1. Frontend & proxy"
html="$(curl -s "$FRONTEND_URL/")"
check "Angular UI is served" '[[ "$html" == *"<app-root"* ]]'
check "runtime env.js is served" '[[ "$(curl -s "$FRONTEND_URL/env.js")" == *"__env"* ]]'
req GET "$FRONTEND_URL/api/health"
check "nginx proxies /api to PHP backend" '[ "$STATUS" = 200 ] && [ "$(jqb .service)" = backend-php ]' "$STATUS $BODY"

echo "== 2. Health, CORS, catalog"
req GET "$API/health"
check "PHP API healthy" '[ "$(jqb .status)" = ok ]' "$BODY"
check "PHP reaches ML service over Docker network" '[ "$(jqb .ml_service)" = ok ]' "$BODY"
cors="$(curl -s -i -X OPTIONS "$API/predictions" -H "Origin: $ORIGIN" -H 'Access-Control-Request-Method: POST' | tr -d '\r')"
check "CORS preflight allows the UI origin" 'grep -qi "^access-control-allow-origin: $ORIGIN" <<<"$cors"' "$cors"
check "CORS allows Authorization header" 'grep -qi "^access-control-allow-headers:.*authorization" <<<"$cors"'
req GET "$API/catalog/features"
check "feature catalog lists 22 model inputs" '[ "$(jqb ".fields | length")" = 22 ]' "$BODY"
req GET "$API/model"
check "model info exposes validation-selected threshold" '[ "$(jqb ".confidence_threshold > 0.5")" = true ]' "$BODY"

echo "== 3. Registration & login"
EMAIL="e2e-$(date +%s)-$RANDOM@example.com"
req POST "$API/auth/register" "{\"name\":\"E2E User\",\"email\":\"$EMAIL\",\"password\":\"Passw0rd!\"}"
check "register returns 201 + token" '[ "$STATUS" = 201 ] && [ -n "$(jqb .token)" ]' "$STATUS $BODY"
req POST "$API/auth/register" "{\"name\":\"E2E User\",\"email\":\"$EMAIL\",\"password\":\"Passw0rd!\"}"
check "duplicate email rejected (409)" '[ "$STATUS" = 409 ]' "$STATUS"
req POST "$API/auth/login" "{\"email\":\"$EMAIL\",\"password\":\"wrong-password\"}"
check "wrong password rejected (401)" '[ "$STATUS" = 401 ]' "$STATUS"
req POST "$API/auth/login" "{\"email\":\"$EMAIL\",\"password\":\"Passw0rd!\"}"
TOKEN="$(jqb .token)"
check "login returns token" '[ "$STATUS" = 200 ] && [ ${#TOKEN} -eq 64 ]' "$STATUS $BODY"
req GET "$API/auth/me" "" "$TOKEN"
check "session resolves to the user" '[ "$(jqb .user.email)" = "$EMAIL" ]' "$BODY"

echo "== 4. Research inference flow (prediction + confidence + SHAP + what-if)"
HAPPY="$(passenger 5 Business 'Business travel')"
UNHAPPY="$(passenger 2 Eco 'Personal Travel')"
req POST "$API/predictions" "{\"passenger\":$HAPPY}"
check "predictions require login (401)" '[ "$STATUS" = 401 ]' "$STATUS"

req POST "$API/predictions" "{\"label\":\"E2E happy\",\"passenger\":$HAPPY}" "$TOKEN"
HAPPY_ID="$(jqb .id)"
check "record submitted (201)" '[ "$STATUS" = 201 ] && [ "$HAPPY_ID" -gt 0 ]' "$STATUS $BODY"
check "high ratings -> Satisfied" '[ "$(jqb .result.satisfaction)" = Satisfied ]' "$(jqb .result.probabilities)"
check "probabilities sum to 1" '[ "$(jqb "(.result.probabilities.satisfied + .result.probabilities.neutral_or_dissatisfied - 1) | fabs < 1e-6")" = true ]'
check "confidence flag present" '[ "$(jqb ".result.confidence.needs_review | type")" = boolean ]'
check "SHAP explanation returned" '[ "$(jqb ".result.explanation.supporting | length")" -gt 0 ]' "$(jqb .result.explanation)"
check "SHAP values are additive" '[ "$(jqb "(.result.explanation.predicted_value - .result.probabilities.satisfied) | fabs < 1e-4")" = true ]'

req POST "$API/predictions" "{\"label\":\"E2E unhappy\",\"passenger\":$UNHAPPY}" "$TOKEN"
UNHAPPY_ID="$(jqb .id)"
check "low ratings -> Neutral or dissatisfied" '[ "$(jqb .result.satisfaction)" = "Neutral or dissatisfied" ]' "$(jqb .result.probabilities)"
check "service improvements recommended" '[ "$(jqb ".result.recommendations.single_changes | length")" -gt 0 ]'
check "recommendations respect +2 limit" '[ "$(jqb "[.result.recommendations.single_changes[] | (.to - .from) <= 2 and .to <= 5] | all")" = true ]'

req POST "$API/whatif" "{\"passenger\":$UNHAPPY,\"changes\":{\"Online boarding\":5,\"Inflight wifi service\":5}}" "$TOKEN"
check "what-if simulation returns before/after" '[ "$STATUS" = 200 ] && [ "$(jqb ".probability_change | type")" = number ]' "$STATUS $BODY"
check "what-if carries non-causal disclaimer" '[[ "$(jqb .disclaimer)" == *"not a proven causal effect"* ]]'
req POST "$API/whatif" "{\"passenger\":$UNHAPPY,\"changes\":{\"Age\":20}}" "$TOKEN"
check "what-if rejects non-service features (422)" '[ "$STATUS" = 422 ]' "$STATUS"
req POST "$API/recommendations" "{\"passenger\":$UNHAPPY,\"max_step\":1,\"max_changes\":1}" "$TOKEN"
check "recommendation endpoint honours max_step=1" '[ "$(jqb "[.single_changes[] | (.to - .from) == 1] | all")" = true ]' "$BODY"

BADP="$(echo "$HAPPY" | jq '."Seat comfort" = 9')"
req POST "$API/predictions" "{\"passenger\":$BADP}" "$TOKEN"
check "invalid rating rejected by PHP (422)" '[ "$STATUS" = 422 ] && [ "$(jqb ".details[\"Seat comfort\"] != null")" = true ]' "$STATUS $BODY"

echo "== 5. Record listing, details, deletion"
req GET "$API/predictions" "" "$TOKEN"
check "listing shows both records" '[ "$(jqb ".items | length")" = 2 ]' "$BODY"
check "stats count records" '[ "$(jqb .stats.total)" = 2 ]'
req GET "$API/predictions/$UNHAPPY_ID" "" "$TOKEN"
check "record details stored" '[ "$(jqb .label)" = "E2E unhappy" ] && [ "$(jqb .passenger.Class)" = Eco ]' "$BODY"
req DELETE "$API/predictions/$HAPPY_ID" "" "$TOKEN"
check "record deleted (204)" '[ "$STATUS" = 204 ]' "$STATUS"
req GET "$API/predictions/$HAPPY_ID" "" "$TOKEN"
check "deleted record is gone (404)" '[ "$STATUS" = 404 ]' "$STATUS"

echo "== 6. Logout"
req POST "$API/auth/logout" "{}" "$TOKEN"
check "logout (204)" '[ "$STATUS" = 204 ]' "$STATUS"
req GET "$API/auth/me" "" "$TOKEN"
check "token revoked after logout (401)" '[ "$STATUS" = 401 ]' "$STATUS"

echo
echo "E2E result: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
