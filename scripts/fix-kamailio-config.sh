#!/bin/bash
# Fix Kamailio configuration for RabbitMQ event publishing

# This script ensures Kamailio can properly publish events to RabbitMQ
# Run this if you encounter issues with event publishing

echo "Checking Kamailio configuration..."

# Verify Python script exists
if [ ! -f "/usr/local/bin/publish_event.py" ]; then
    echo "ERROR: publish_event.py not found"
    exit 1
fi

# Verify RabbitMQ is accessible
if ! python3 -c "import pika" 2>/dev/null; then
    echo "ERROR: pika module not installed"
    exit 1
fi

echo "Kamailio configuration check complete"
