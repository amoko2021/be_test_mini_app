# Kiến Trúc Hệ Thống Sau Tối Ưu

## Luồng Request

```
┌─────────────┐
│   Client    │
│  (Browser)  │
└──────┬──────┘
       │ HTTP Request
       ▼
┌──────────────────────────────────────────┐
│         AIOHTTP Web Server               │
│  ┌────────────────────────────────────┐  │
│  │    Middleware Stack                │  │
│  │  1. Compress Middleware (Gzip)    │  │
│  │  2. Rate Limit Middleware         │  │
│  │  3. CORS Middleware               │  │
│  └────────────────────────────────────┘  │
│              │                           │
│              ▼                           │
│  ┌────────────────────────────────────┐  │
│  │    Route Handlers                  │  │
│  │  - /health                         │  │
│  │  - /userInfo/{userId}              │  │
│  │  - /prediction                     │  │
│  │  - /withdraw-request               │  │
│  └────────────────────────────────────┘  │
└──────────────┬───────────────────────────┘
               │
               ▼
    ┌──────────────────────┐
    │  Database Layer      │
    │  (database.py)       │
    └──────┬───────────────┘
           │
    ┌──────┴──────┐
    │             │
    ▼             ▼
┌─────────┐  ┌─────────────┐
│  Cache  │  │ PostgreSQL  │
│  Redis  │  │  Database   │
│         │  │             │
│ TTL:    │  │ Pool:       │
│ 2-5 min │  │ 10-50 conn  │
└─────────┘  └─────────────┘
```

## Cache Strategy

```
User Request → Check Cache → Cache Hit?
                               │
                    ┌──────────┴──────────┐
                    │                     │
                   YES                   NO
                    │                     │
                    ▼                     ▼
            Return Cached           Query Database
                Data                     │
                                        │
                                        ▼
                                  Store in Cache
                                  (TTL: 2-5 min)
                                        │
                                        ▼
                                   Return Data
```

## Rate Limiting Flow

```
Request → Extract IP → Check Rate Limit
                              │
                   ┌──────────┴──────────┐
                   │                     │
               Allowed               Exceeded
                   │                     │
                   ▼                     ▼
           Process Request      Return 429 Error
                   │            (Retry-After: 60s)
                   ▼
           Add Headers:
           - X-RateLimit-Limit
           - X-RateLimit-Remaining
```

## Database Connection Pool

```
┌─────────────────────────────────────────┐
│     Connection Pool (asyncpg)          │
│                                         │
│  ┌─────┐ ┌─────┐ ┌─────┐     ┌─────┐  │
│  │Conn1│ │Conn2│ │Conn3│ ... │Conn50│ │
│  └─────┘ └─────┘ └─────┘     └─────┘  │
│                                         │
│  Min: 10 connections (always ready)    │
│  Max: 50 connections (peak load)       │
│  Timeout: 30s per query                │
│  Recycle: After 50k queries            │
└─────────────────────────────────────────┘
                   │
                   ▼
         ┌─────────────────┐
         │   PostgreSQL    │
         │    Database     │
         └─────────────────┘
```

## Scaling Architecture (Future)

### Phase 1: Single Server (Current)

```
┌──────────────┐
│  App Server  │
│  - aiohttp   │──┬──→ PostgreSQL
│  - Redis     │  │
└──────────────┘  └──→ Redis
Capacity: ~1000 concurrent users
```

### Phase 2: Vertical Scaling

```
┌──────────────────┐
│  Bigger Server   │
│  - 8GB RAM       │──┬──→ PostgreSQL
│  - 4 CPU cores   │  │    (Larger instance)
│  - 100 DB conns  │  │
└──────────────────┘  └──→ Redis Cluster
Capacity: ~5000 concurrent users
```

### Phase 3: Horizontal Scaling

```
              ┌────────────────┐
              │ Load Balancer  │
              │  (Nginx/HAProxy)│
              └────────┬───────┘
                       │
        ┌──────────────┼──────────────┐
        │              │              │
   ┌────▼────┐    ┌────▼────┐    ┌───▼─────┐
   │ App #1  │    │ App #2  │    │ App #3  │
   └────┬────┘    └────┬────┘    └────┬────┘
        │              │              │
        └──────────────┼──────────────┘
                       │
            ┌──────────┴──────────┐
            │                     │
       ┌────▼─────┐        ┌─────▼────┐
       │  Redis   │        │ Primary  │
       │ Cluster  │        │    DB    │
       │ (Shared) │        └─────┬────┘
       └──────────┘               │
                           ┌──────┴──────┐
                           │             │
                      ┌────▼────┐   ┌────▼────┐
                      │Replica 1│   │Replica 2│
                      │ (Read)  │   │ (Read)  │
                      └─────────┘   └─────────┘

Capacity: 10,000+ concurrent users
```

## Performance Metrics

### Before Optimization

```
┌─────────────────────────────────────────┐
│ Response Time Distribution              │
├─────────────────────────────────────────┤
│ Min:    100ms  ████                     │
│ Avg:    300ms  ██████████              │
│ P95:    500ms  ████████████████        │
│ Max:   1000ms  ████████████████████    │
└─────────────────────────────────────────┘

Database Queries: ████████████████ 1000/s
Cache Hit Rate:   ░░░░░░░░░░░░░░░░   0%
```

### After Optimization

```
┌─────────────────────────────────────────┐
│ Response Time Distribution              │
├─────────────────────────────────────────┤
│ Min:     10ms  ██                       │
│ Avg:     35ms  ███                      │
│ P95:     50ms  ████                     │
│ Max:    100ms  ████████                 │
└─────────────────────────────────────────┘

Database Queries: █████░░░░░░░░░░░  300/s (-70%)
Cache Hit Rate:   ████████████████   70%
```

## Data Flow Examples

### Example 1: Get User Info (Cache Hit)

```
1. Client → GET /userInfo/123
2. Rate Limiter → ✓ Allowed
3. Handler → Check cache
4. Redis → ✓ Cache hit (user:123)
5. Handler → Return cached data (20ms total)
6. Compress → Gzip response (-80% size)
7. Client ← 200 OK (compressed)
```

### Example 2: Get User Info (Cache Miss)

```
1. Client → GET /userInfo/123
2. Rate Limiter → ✓ Allowed
3. Handler → Check cache
4. Redis → ✗ Cache miss
5. Handler → Query database
6. PostgreSQL → Return user data (40ms)
7. Handler → Store in cache (TTL: 120s)
8. Handler → Return data (50ms total)
9. Compress → Gzip response
10. Client ← 200 OK
```

### Example 3: Update Balance (Cache Invalidation)

```
1. Client → PUT /balance/123 {amount: 1000}
2. Rate Limiter → ✓ Allowed
3. Handler → Validate request
4. Database → UPDATE users SET balance += 1000
5. Cache → Delete user:123 (invalidate)
6. Database → Return new balance
7. Client ← 200 OK
```

### Example 4: Rate Limit Exceeded

```
1. Client → GET /userInfo/123 (21st request in 1 second)
2. Rate Limiter → ✗ Exceeded (max 20/s)
3. Client ← 429 Too Many Requests
             Headers:
             - Retry-After: 60
             - X-RateLimit-Limit: 120
```

## Monitoring Points

```
┌─────────────────────────────────────────┐
│          Monitoring Dashboard           │
├─────────────────────────────────────────┤
│                                         │
│  📊 Request Rate:     150 req/s        │
│  ⚡ Avg Response:      35 ms           │
│  💾 Cache Hit Rate:    72%             │
│  🔌 DB Connections:    25/50 (50%)     │
│  🚫 Rate Limited:       5 req/min      │
│  💿 DB Query Time:     15 ms           │
│  🗜️  Compression:       85% saved      │
│  👥 Active Users:      850             │
│                                         │
└─────────────────────────────────────────┘
```

## Component Responsibilities

### cache.py

- ✅ Redis connection management
- ✅ Get/Set/Delete operations
- ✅ TTL management
- ✅ Automatic failover (disable if unavailable)

### rate_limiter.py

- ✅ IP-based rate limiting
- ✅ Per-second and per-minute limits
- ✅ Automatic cleanup
- ✅ Response headers

### database.py

- ✅ Connection pooling
- ✅ Cache integration
- ✅ Query optimization
- ✅ Index management

### main.py

- ✅ Request routing
- ✅ Middleware orchestration
- ✅ Response handling
- ✅ Error management

---

**Architecture designed for:**

- High throughput (1000+ concurrent users)
- Low latency (sub-50ms responses)
- Horizontal scalability
- Fault tolerance
- Easy monitoring
