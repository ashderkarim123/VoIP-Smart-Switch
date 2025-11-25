FROM debian:bookworm-slim

# Install Kamailio and required modules
RUN apt-get update && apt-get install -y \
    gnupg2 \
    wget \
    curl \
    && wget -O- https://deb.kamailio.org/kamailiodebkey.gpg | apt-key add - \
    && echo "deb http://deb.kamailio.org/kamailio57 bookworm main" > /etc/apt/sources.list.d/kamailio.list \
    && apt-get update && apt-get install -y \
    kamailio \
    kamailio-mysql-modules \
    kamailio-tls-modules \
    kamailio-json-modules \
    kamailio-rabbitmq-modules \
    kamailio-extra-modules \
    kamailio-utils-modules \
    mariadb-client \
    netcat-openbsd \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Create necessary directories
RUN mkdir -p /var/run/kamailio /var/log/kamailio \
    && chown kamailio:kamailio /var/run/kamailio /var/log/kamailio

# Copy configuration
COPY kamailio.cfg /etc/kamailio/kamailio.cfg
COPY kamctlrc /etc/kamailio/kamctlrc

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD kamctl moni | grep -q "Up" || exit 1

# Expose SIP ports
EXPOSE 5060/udp 5060/tcp 5061/tcp

# Run as kamailio user
USER kamailio

CMD ["kamailio", "-DD", "-E", "-f", "/etc/kamailio/kamailio.cfg"]
