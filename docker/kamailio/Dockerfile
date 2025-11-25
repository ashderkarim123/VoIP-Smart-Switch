FROM kamailio/kamailio:5.7.0

# Install required modules
RUN kamailio -V || true

# Copy custom configuration
COPY kamailio.cfg /etc/kamailio/kamailio.cfg
COPY kamailio-local.cfg /etc/kamailio/kamailio-local.cfg

# Install Python and required tools for RabbitMQ publishing
RUN apt-get update && \
    apt-get install -y python3 python3-pip curl && \
    pip3 install pika && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Copy RabbitMQ event publisher script
COPY publish_event.py /usr/local/bin/publish_event.py
RUN chmod +x /usr/local/bin/publish_event.py

EXPOSE 5060/udp 5060/tcp 5061/tcp 5061/udp

CMD ["kamailio", "-f", "/etc/kamailio/kamailio.cfg", "-M", "32", "-m", "64", "-DD", "-E"]
