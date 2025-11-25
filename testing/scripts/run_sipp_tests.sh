#!/usr/bin/env bash
set -euo pipefail

if ! command -v sipp >/dev/null 2>&1; then
  echo "sipp binary not found. Install SIPp or run via docker: docker run --rm -v $(pwd)/testing/sipp:/sipp -w /sipp drachtio/sipp ..."
  exit 1
fi

TARGET=${1:-baseline}
KAMAILIO_HOST=${KAMAILIO_HOST:-127.0.0.1}
KAMAILIO_PORT=${KAMAILIO_PORT:-5060}

SCENARIO_FILE="testing/sipp/${TARGET}.xml"
if [[ ! -f "${SCENARIO_FILE}" ]]; then
  echo "Scenario ${TARGET} not found"
  exit 1
fi

case "${TARGET}" in
  baseline)
    CONCURRENCY=150
    RATE=50
    DURATION=120
    ;;
  stress)
    CONCURRENCY=500
    RATE=200
    DURATION=180
    ;;
  error)
    CONCURRENCY=50
    RATE=50
    DURATION=60
    ;;
  *)
    CONCURRENCY=100
    RATE=50
    DURATION=60
    ;;
esac

echo "[run_sipp] Launching scenario=${TARGET} concurrency=${CONCURRENCY} rate=${RATE}"
sipp "${KAMAILIO_HOST}:${KAMAILIO_PORT}" \
  -sf "${SCENARIO_FILE}" \
  -r "${RATE}" \
  -rp 1000 \
  -m $((RATE * (DURATION / 10))) \
  -l "${CONCURRENCY}" \
  -trace_err \
  -trace_msg \
  -recv_timeout 5000
