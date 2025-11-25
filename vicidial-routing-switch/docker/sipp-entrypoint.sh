#!/bin/bash

# SIPp entrypoint for mock carriers

# Set default values from environment
CARRIER_ID=${CARRIER_ID:-"carrier1"}
ASR_RATE=${ASR_RATE:-"50"}
ACD_SECONDS=${ACD_SECONDS:-"120"}
RESPONSE_DELAY=${RESPONSE_DELAY:-"1000"}

echo "Starting SIPp mock carrier: $CARRIER_ID"
echo "ASR Rate: $ASR_RATE%"
echo "ACD: $ACD_SECONDS seconds"

# If running as UAS (carrier), create dynamic scenario based on ASR
if [[ "$1" == *"uas"* ]] || [[ "$2" == *"uas"* ]]; then
    # Generate response based on ASR rate
    RANDOM_PERCENT=$((RANDOM % 100))
    
    if [ $RANDOM_PERCENT -lt $ASR_RATE ]; then
        # Answer the call
        echo "Carrier $CARRIER_ID will answer calls (ASR: $ASR_RATE%)"
    else
        # Reject the call
        echo "Carrier $CARRIER_ID will reject calls"
    fi
fi

# Execute SIPp with provided arguments
exec sipp "$@"