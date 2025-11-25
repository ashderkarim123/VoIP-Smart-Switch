FROM debian:bullseye-slim

# Install dependencies
RUN apt-get update && \
    apt-get install -y \
    iptables \
    libcurl4-openssl-dev \
    libglib2.0-dev \
    libhiredis-dev \
    libpcre3-dev \
    libssl-dev \
    libxmlrpc-core-c3-dev \
    markdown \
    nfs-common \
    curl \
    && apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Install RTPEngine from source (simplified - in production use pre-built packages)
# For PoC, we'll use a mock or minimal setup
RUN apt-get update && \
    apt-get install -y rtpengine || echo "RTPEngine not in default repos, using mock"

# Create RTPEngine config directory
RUN mkdir -p /etc/rtpengine

# Copy config
COPY rtpengine.conf /etc/rtpengine/rtpengine.conf

EXPOSE 10000-20000/udp

# For PoC, we'll run a simple UDP echo or use a mock
CMD ["sh", "-c", "echo 'RTPEngine mock - in production use actual rtpengine daemon' && sleep infinity"]
