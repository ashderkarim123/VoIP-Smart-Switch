FROM sipwise/rtpengine:mr11.5.1

COPY rtpengine.conf /etc/rtpengine/rtpengine.conf

ENTRYPOINT ["/usr/sbin/rtpengine", "--config-file=/etc/rtpengine/rtpengine.conf"]
