#!/bin/bash
# Basic test: Send calls through Kamailio routing switch

set -e

# Configuration
KAMAILIO_IP=${KAMAILIO_IP:-"localhost"}
KAMAILIO_PORT=${KAMAILIO_PORT:-5060}
CALL_RATE=${CALL_RATE:-10}  # calls per second
CALL_DURATION=${CALL_DURATION:-60}  # seconds
CONCURRENT_CALLS=${CONCURRENT_CALLS:-50}
DESTINATION=${DESTINATION:-"18005551234"}

echo "=== Basic Call Routing Test ==="
echo "Target: $KAMAILIO_IP:$KAMAILIO_PORT"
echo "Call rate: $CALL_RATE cps"
echo "Duration: $CALL_DURATION seconds"
echo "Max concurrent: $CONCURRENT_CALLS"
echo "Destination: $DESTINATION"
echo ""

# Run SIPp UAC scenario
sipp \
  $KAMAILIO_IP:$KAMAILIO_PORT \
  -sf uac_basic.xml \
  -s $DESTINATION \
  -r $CALL_RATE \
  -l $CONCURRENT_CALLS \
  -d $CALL_DURATION \
  -m 1000 \
  -t un \
  -nr \
  -trace_msg \
  -trace_stat \
  -trace_err \
  -timeout 120s \
  -timeout_error

echo ""
echo "=== Test completed ==="
echo "Check Grafana dashboards for results:"
echo "http://localhost:3001/d/carrier-performance"
