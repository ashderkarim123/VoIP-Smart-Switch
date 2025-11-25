#!/bin/bash
set -e

echo "Starting RTPEngine initialization..."

# Get the primary network interface
INTERFACE=${INTERFACE:-eth0}
IP_ADDRESS=$(ip addr show $INTERFACE | grep -oP '(?<=inet\s)\d+(\.\d+){3}')

echo "Using interface: $INTERFACE with IP: $IP_ADDRESS"

# Update configuration with actual IP
sed -i "s/INTERFACE_IP/$IP_ADDRESS/g" /etc/rtpengine/rtpengine.conf

# Load kernel module if available (might fail in container)
modprobe xt_RTPENGINE || echo "Kernel module not loaded (expected in container)"

# Configure iptables for RTP (if permitted)
if [ -x /usr/sbin/iptables ]; then
    echo "Configuring iptables for RTP..."
    iptables -I INPUT -p udp --dport 30000:40000 -j ACCEPT || true
fi

# Start RTPEngine
echo "Starting RTPEngine..."
exec "$@"