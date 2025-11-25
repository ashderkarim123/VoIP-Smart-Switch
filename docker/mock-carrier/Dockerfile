FROM debian:bookworm-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends sipp ca-certificates && \
    rm -rf /var/lib/apt/lists/*

COPY scenarios /opt/sipp
COPY entrypoint.sh /entrypoint.sh

RUN chmod +x /entrypoint.sh

EXPOSE 5062/udp 5063/udp

ENTRYPOINT ["/entrypoint.sh"]
