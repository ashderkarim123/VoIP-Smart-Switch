# Intelligent Call-Routing Switch for Vicidial - Architecture

## Overview

This system provides an intelligent SIP routing layer between Vicidial (Asterisk) and multiple SIP carriers, automatically selecting the best carrier per outbound call based on real-time metrics including ASR (Answer Seizure Ratio), ACD (Average Call Duration), fail rates, and SIP error codes.

## Architecture Diagram

```
┌─────────────┐
│  Vicidial   │
│  (Asterisk) │
└──────┬──────┘
       │ SIP INVITE
       │
┌──────▼──────────────────────────────────────────────┐
│         Kamailio Cluster (SIP Proxy)               │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐         │
│  │ Kamailio │  │ Kamailio │  │ Kamailio │         │
│  │  Node 1  │  │  Node 2  │  │  Node 3  │         │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘         │
│       │             │             │                │
│       └─────────────┼─────────────┘                │
│                     │                               │
│  ┌──────────────────▼──────────────────┐           │
│  │   Dispatcher Module (DB-backed)     │           │
│  │   - Carrier selection by flags      │           │
│  │   - Per-call failover logic         │           │
│  └──────────────────┬──────────────────┘           │
└─────────────────────┼───────────────────────────────┘
                      │
        ┌─────────────┼─────────────┐
        │             │             │
┌───────▼──────┐ ┌───▼────┐ ┌──────▼──────┐
│   Carrier A  │ │Carrier │ │  Carrier C │
│  (SIP Trunk) │ │   B    │ │ (SIP Trunk)│
└──────────────┘ └────────┘ └─────────────┘

┌─────────────────────────────────────────────────────┐
│              Media Layer (RTPEngine)                │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐          │
│  │RTPEngine │  │RTPEngine │  │RTPEngine │          │
│  │  Node 1  │  │  Node 2  │  │  Node 3  │          │
│  └──────────┘  └──────────┘  └──────────┘          │
└─────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────┐
│              Event & Metrics Pipeline               │
│                                                     │
│  Kamailio → RabbitMQ → Scoring Worker              │
│     │          │            │                       │
│     │          │            ▼                       │
│     │          │      ┌──────────┐                 │
│     │          │      │  Redis   │                 │
│     │          │      │ (Metrics)│                 │
│     │          │      └────┬─────┘                 │
│     │          │           │                       │
│     │          │           ▼                       │
│     │          │      ┌──────────┐                 │
│     │          └─────►│  MySQL   │                 │
│     │                 │ (Events) │                 │
│     └─────────────────┴──────────┘                 │
└─────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────┐
│            Control & Observability Layer             │
│                                                     │
│  ┌──────────────┐  ┌──────────────┐               │
│  │  Admin API   │  │  Admin UI    │               │
│  │  (FastAPI)   │  │  (React)     │               │
│  └──────┬───────┘  └──────┬───────┘               │
│         │                  │                        │
│         └──────────┬───────┘                        │
│                    │                                 │
│         ┌──────────▼──────────┐                    │
│         │   MySQL (Config DB)  │                    │
│         └──────────────────────┘                    │
│                                                     │
│  ┌──────────────┐  ┌──────────────┐               │
│  │  Prometheus  │  │   Grafana    │               │
│  └──────────────┘  └──────────────┘               │
│                                                     │
│  ┌──────────────┐                                  │
│  │  ELK/EFK     │                                  │
│  │  (Logging)   │                                  │
│  └──────────────┘                                  │
└─────────────────────────────────────────────────────┘
```

## Component Details

### 1. Kamailio Cluster
- **Role**: SIP proxy/router, makes routing decisions
- **Key Features**:
  - Dispatcher module for carrier selection
  - Per-call failover on SIP errors
  - Event publishing to RabbitMQ
  - TLS support for secure SIP trunks
- **Scaling**: 3+ nodes for N+1 redundancy

### 2. RTPEngine Cluster
- **Role**: Media proxy, handles RTP streams
- **Key Features**:
  - NAT traversal
  - Jitter buffer management
  - DSCP marking
  - Packet loss monitoring
- **Scaling**: 3+ nodes, distributed load

### 3. Redis Cluster
- **Role**: Fast metric storage (minute-level buckets)
- **Data**: Calls, answered, duration, errors per carrier per minute
- **Retention**: 24-48 hours, then rolled to MySQL

### 4. MySQL (Primary + Replica)
- **Role**: Persistent storage for config, events, metrics
- **Tables**: carriers, dispatcher, call_events, carrier_metrics
- **Replication**: Primary for writes, replica for reads

### 5. RabbitMQ
- **Role**: Event pipeline from Kamailio to scoring worker
- **Messages**: Call events (INVITE, response codes, duration)

### 6. Python Scoring Worker
- **Role**: Compute carrier scores from metrics
- **Functions**:
  - Consume events from RabbitMQ
  - Update Redis minute buckets
  - Compute ASR, ACD, fail rates
  - Calculate scores using configurable weights
  - Update dispatcher.flags in MySQL

### 7. Admin API (FastAPI)
- **Role**: Management interface for carriers and configuration
- **Endpoints**: CRUD carriers, view metrics, force enable/disable, adjust weights

### 8. Admin UI (React)
- **Role**: Web interface for operations team
- **Features**: Carrier management, metrics visualization, alerts

### 9. Monitoring Stack
- **Prometheus**: Metrics collection
- **Grafana**: Dashboards and visualization
- **ELK/EFK**: Centralized logging

## Data Flow

### Call Routing Flow
1. Vicidial sends INVITE to Kamailio
2. Kamailio queries dispatcher table (sorted by flags DESC)
3. Selects top carrier, forwards INVITE
4. On SIP error (403/503/603), immediately retry next carrier (max 1-2 retries)
5. On 180/200 OK, route is locked, no retries

### Metrics Collection Flow
1. Kamailio receives SIP response
2. t_on_reply hook publishes JSON event to RabbitMQ
3. Scoring worker consumes event
4. Updates Redis minute buckets (INCR operations)
5. Every 15-60s, worker computes scores from Redis buckets
6. Updates carrier_metrics table and dispatcher.flags

### Scoring Algorithm
```
norm_asr = ASR (0..1)
norm_acd = min(ACD_seconds / 120, 1.0)
norm_fail = min(fail_rate, 1.0)
norm_priority = priority / 100

score = w_asr * norm_asr + w_acd * norm_acd - w_fail * norm_fail + w_priority * norm_priority

Default weights:
- w_asr = 50
- w_acd = 30
- w_fail = 40
- w_priority = 10
```

## Performance Targets

- **Routing Decision Latency**: <50ms
- **Call Setup Time**: <400-600ms (where carrier allows)
- **Concurrent Capacity**: 1,000 outbound SIP legs (headroom for 300 agents)
- **Availability**: N+1 redundancy, automatic failover
- **Score Update Frequency**: Every 15-60 seconds

## Security

- TLS for SIP trunks where supported
- SRTP for media encryption
- Secrets management via Vault/Kubernetes secrets
- RBAC for Admin UI
- Rate limiting and per-carrier caps
