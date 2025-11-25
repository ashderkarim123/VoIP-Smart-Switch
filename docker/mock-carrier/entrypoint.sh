#!/bin/bash
set -e

# Default values
CARRIER_NAME=${CARRIER_NAME:-"MockCarrier"}
SIP_PORT=${SIP_PORT:-5070}
ASR_RATE=${ASR_RATE:-0.60}
ACD_SECONDS=${ACD_SECONDS:-60}
FAIL_RATE=${FAIL_RATE:-0.15}

echo "Starting mock carrier: $CARRIER_NAME on port $SIP_PORT"
echo "ASR: $ASR_RATE, ACD: ${ACD_SECONDS}s, Fail Rate: $FAIL_RATE"

# Calculate response probabilities for SIPp
# ASR_RATE = probability of answering (200 OK)
# FAIL_RATE = probability of various failures
# Remaining = probability of other responses

ANSWER_PROB=$(echo "$ASR_RATE * 100" | bc | cut -d. -f1)
FAIL_PROB=$(echo "$FAIL_RATE * 100" | bc | cut -d. -f1)

# Run SIPp in UAS (server) mode
# Respond to INVITEs with varying responses based on probabilities
exec sipp \
    -sf /sipp/scenarios/uas_answer.xml \
    -p $SIP_PORT \
    -mp 30000 \
    -t un \
    -nr \
    -trace_msg \
    -trace_err
