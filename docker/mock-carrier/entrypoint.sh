#!/bin/bash
set -euo pipefail

ALPHA_PORT=${MOCK_ALPHA_PORT:-5062}
BRAVO_PORT=${MOCK_BRAVO_PORT:-5063}

echo "[mock-carrier] Starting alpha (200 OK) responder on ${ALPHA_PORT}"
sipp -sn uas -t u1 -i 0.0.0.0 -p "${ALPHA_PORT}" -sf /opt/sipp/alpha_success.xml -bg

echo "[mock-carrier] Starting bravo (error) responder on ${BRAVO_PORT}"
sipp -sn uas -t u1 -i 0.0.0.0 -p "${BRAVO_PORT}" -sf /opt/sipp/bravo_fail.xml -bg

tail -f /dev/null
