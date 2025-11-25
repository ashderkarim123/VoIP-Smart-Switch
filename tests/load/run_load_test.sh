#!/bin/bash
# Load test: Simulate 300 agents with varying dialing ratios

set -e

# Parse arguments
AGENTS=${AGENTS:-300}
RATIO=${RATIO:-2.0}
DURATION=${DURATION:-300}  # 5 minutes
KAMAILIO_IP=${KAMAILIO_IP:-"localhost"}
KAMAILIO_PORT=${KAMAILIO_PORT:-5060}

# Calculate concurrent calls
OCCUPANCY=0.85
ACTIVE_AGENTS=$(echo "$AGENTS * $OCCUPANCY" | bc | cut -d. -f1)
CONCURRENT_CALLS=$(echo "$ACTIVE_AGENTS * $RATIO" | bc | cut -d. -f1)
CALL_RATE=$(echo "$CONCURRENT_CALLS / 20" | bc)  # Ramp up over 20 seconds

echo "======================================"
echo "  Call Routing Load Test"
echo "======================================"
echo "Agents: $AGENTS"
echo "Occupancy: 85%"
echo "Active agents: $ACTIVE_AGENTS"
echo "Dialing ratio: $RATIO"
echo "Target concurrent calls: $CONCURRENT_CALLS"
echo "Call rate: $CALL_RATE cps"
echo "Test duration: $DURATION seconds"
echo "Target: $KAMAILIO_IP:$KAMAILIO_PORT"
echo "======================================"
echo ""

# Create results directory
RESULTS_DIR="results/$(date +%Y%m%d_%H%M%S)"
mkdir -p $RESULTS_DIR

echo "Results will be saved to: $RESULTS_DIR"
echo ""

# Run SIPp load test
echo "Starting load test..."
sipp \
  $KAMAILIO_IP:$KAMAILIO_PORT \
  -sf ../sipp/uac_basic.xml \
  -s 18005551234 \
  -r $CALL_RATE \
  -l $CONCURRENT_CALLS \
  -d $DURATION \
  -t un \
  -nr \
  -trace_msg \
  -trace_stat \
  -trace_err \
  -trace_screen \
  -trace_rtt \
  -timeout 180s \
  -fd 10 \
  -rtp_echo \
  -stf $RESULTS_DIR/stats.csv \
  -max_retrans 2 \
  2>&1 | tee $RESULTS_DIR/sipp.log

echo ""
echo "======================================"
echo "  Load Test Completed"
echo "======================================"
echo ""
echo "Results location: $RESULTS_DIR"
echo ""
echo "Check the following:"
echo "1. SIPp statistics: $RESULTS_DIR/stats.csv"
echo "2. SIPp logs: $RESULTS_DIR/sipp.log"
echo "3. Grafana dashboards: http://localhost:3001"
echo "4. Admin API metrics: http://localhost:8000/api/v1/stats/system"
echo "5. Scoring worker metrics: http://localhost:8001/metrics/carriers"
echo ""

# Parse results
if [ -f "$RESULTS_DIR/stats.csv" ]; then
    echo "Summary statistics:"
    tail -n 1 $RESULTS_DIR/stats.csv
    echo ""
fi

# Check acceptance criteria
echo "Acceptance criteria checks:"
echo "- Routing decision latency: <50ms (check Grafana)"
echo "- Call setup latency: <600ms (check RTT logs)"
echo "- System CPU: <70% per node (check host metrics)"
echo "- Failover retries: ≤2 per call (check logs)"
echo ""
