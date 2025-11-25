FROM debian:bookworm-slim

# Install RTPEngine
RUN apt-get update && apt-get install -y \
    gnupg2 \
    wget \
    && wget -O- https://dfx.at/rtpengine/ng-rtpengine-keyring.gpg | apt-key add - \
    && echo "deb https://dfx.at/rtpengine/debian bookworm main" > /etc/apt/sources.list.d/rtpengine.list \
    && apt-get update && apt-get install -y \
    ngcp-rtpengine-daemon \
    ngcp-rtpengine-kernel-dkms \
    iptables \
    netcat-openbsd \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Create config directory
RUN mkdir -p /etc/rtpengine

# Copy configuration
COPY rtpengine.conf /etc/rtpengine/rtpengine.conf

# Expose ports
EXPOSE 22222/udp
EXPOSE 30000-30100/udp

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD nc -z -u 127.0.0.1 22222 || exit 1

CMD ["rtpengine", "--config-file=/etc/rtpengine/rtpengine.conf", "--foreground"]
