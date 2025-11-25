FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      ca-certificates \
      curl \
      iproute2 \
      openssl \
      kamailio \
      kamailio-mysql-modules \
      kamailio-extra-modules \
      kamailio-outbound-modules \
      kamailio-rabbitmq-modules \
      kamailio-tls-modules \
      kamailio-utils-modules && \
    rm -rf /var/lib/apt/lists/*

RUN mkdir -p /etc/kamailio/tls && \
    openssl req -x509 -newkey rsa:2048 -nodes \
      -keyout /etc/kamailio/tls/server.key \
      -out /etc/kamailio/tls/server.crt \
      -subj "/CN=kamailio.local" \
      -days 3650 && \
    cat /etc/kamailio/tls/server.key /etc/kamailio/tls/server.crt > /etc/kamailio/tls/server.pem && \
    cp /etc/kamailio/tls/server.crt /etc/kamailio/tls/ca.pem

COPY kamailio.cfg /etc/kamailio/kamailio.cfg
COPY tls/tls.cfg /etc/kamailio/tls/tls.cfg

EXPOSE 5060/udp 5061/tcp

ENTRYPOINT ["/usr/sbin/kamailio", "-DD", "-E", "-f", "/etc/kamailio/kamailio.cfg"]
