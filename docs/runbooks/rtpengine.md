## RTPEngine Configuration & Integration Guidance

### Media Policy
- `listen-ng` on UDP `22222` (adjust per AZ); Kamailio communicates via `rtpengine` module.
- `port-min/max` reserved for RTP range (`49000-59000` in PoC). Ensure firewall + security groups allow symmetric RTP/RTCP.
- `rtcp-mux` enabled and `ICE=remove` at Kamailio to simplify NAT for Vicidial endpoints.
- `tos=184` marks EF for voice; configure ToS trust on TOR/NIC queues.

### NAT & SRTP
- `sym-addr` and `rewrite-timestamps` guard against symmetric NAT issues common in offshore BPO seats.
- For SRTP, enable `srtp-tag = force` and ensure Kamailio advertises SRTP profiles; update tls cert + key accordingly.

### Kernel / Host Tuning
- Enable `net.core.rmem_max = 26214400`, `net.core.wmem_max = 26214400`.
- `net.ipv4.udp_mem = 3145728 4194304 8388608`.
- Increase conntrack: `sysctl -w net.netfilter.nf_conntrack_max=1048576`.
- Use multiqueue NICs + RPS (set `/sys/class/net/ethX/queues/rx-*/rps_cpus`).
- Pin RTPEngine workers with `taskset` or `systemd` `CPUAffinity` for cache locality.

### Monitoring
- Exporter options: `--prometheus 0.0.0.0:9904` for Prom scraping.
- Track `rtpengine_active_sessions`, `rtpengine_packet_loss_percent`, `rtpengine_jitter_ms`.

### Scaling
- Start with 3 nodes (8 vCPU, 16–32 GB RAM) for 1,000 concurrent legs.
- Horizontal scale by sharding `listen-ng` addresses (per AZ) and have Kamailio maintain `rtpengine` socket list.

### Troubleshooting
- Use `rtpengine --list` to view active sessions.
- Enable PCAP recording per-call for reproducing carrier issues (`recording-dir`).
- If jitter/packet loss spikes: verify upstream ISP, NIC counters, and consider DSCP remarking at firewall.
