FROM debian:bookworm-slim

# Install SIPp
RUN apt-get update && apt-get install -y \
    sipp \
    netcat-openbsd \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Create working directory
WORKDIR /sipp

# Copy scenario files
COPY scenarios /sipp/scenarios
COPY entrypoint.sh /sipp/entrypoint.sh

RUN chmod +x /sipp/entrypoint.sh

ENTRYPOINT ["/sipp/entrypoint.sh"]
