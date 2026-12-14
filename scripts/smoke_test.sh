#!/usr/bin/env bash
# Is the app at this URL really working, and is it the version we expect?
# Usage: scripts/smoke_test.sh <url> [expected-version] [seconds-to-wait]
set -euo pipefail
url="${1%/}"; expected="${2:-}"; wait_for="${3:-60}"
deadline=$((SECONDS + wait_for))

until health=$(curl -fsS --max-time 10 "$url/health" 2>/dev/null) \
  && [[ -z "$expected" || "$health" == *"\"$expected\""* ]]; do
  if (( SECONDS >= deadline )); then
    echo "FAILED: $url did not serve version '${expected:-any}' within ${wait_for}s. Last reply: ${health:-none}"
    exit 1
  fi
  sleep 3
done
echo "Healthy: $health"

reply=$(curl -fsS --max-time 10 "$url/predict" -H 'Content-Type: application/json' \
  -d '{"area_sqft":1800,"bedrooms":3,"bathrooms":2,"age_years":20,"distance_km":8}')
[[ "$reply" == *'"price":'* ]] || { echo "FAILED: unexpected prediction: $reply"; exit 1; }
echo "Prediction works: $reply"
