## Redis Minute Bucket Schema

Key format uses epoch-minute resolution (UTC) to maintain rolling 24–48 hour windows.

| Key Pattern | Description | Value | TTL |
|-------------|-------------|-------|-----|
| `calls:{carrier_id}:{minute}` | Total outbound attempts per carrier in a minute | Integer counter (`INCRBY 1` per INVITE) | 3 days |
| `answered:{carrier_id}:{minute}` | Successful answers (200 OK) | Integer counter | 3 days |
| `duration:{carrier_id}:{minute}` | Sum of call durations in seconds | Integer counter (`INCRBY duration`) | 3 days |
| `errors:{carrier_id}:{minute}` | Count of fail SIP codes (>=400) | Integer counter | 3 days |
| `failover:{carrier_id}:{minute}` | Number of failover retries triggered | Integer counter | 3 days |

Helpers:
- Minute helper = `int(timestamp / 60)`.
- Use Redis pipeline or Lua to atomically update multiple buckets.
- Scoring worker slides short (5 min) and long (60 min) windows by iterating minute buckets, with TTL ensuring automatic expiration.

See `services/scoring_worker/app/redis_buckets.py` for implementation details.
