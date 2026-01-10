# 🚀 Deployment Checklist

## Pre-Deployment

### 1. Dependencies

- [ ] Cài đặt tất cả packages: `pip install -r requirements.txt`
- [ ] Kiểm tra Python version ≥ 3.11
- [ ] Test imports: `python -c "import aiohttp, asyncpg, redis"`

### 2. Database Setup

- [ ] PostgreSQL instance đang chạy
- [ ] Database đã được tạo
- [ ] `DATABASE_URL` environment variable được set
- [ ] Test connection: Chạy app và kiểm tra "Connected to PostgreSQL!"

### 3. Redis Setup (Optional nhưng recommended)

- [ ] Redis instance đang chạy
- [ ] `REDIS_URL` environment variable được set
- [ ] Test connection: Kiểm tra log "✅ Connected to Redis cache"
- [ ] Nếu không có Redis: App sẽ chạy với thông báo "⚠️ Redis connection failed. Caching disabled."

### 4. Environment Variables

```bash
# Required
DATABASE_URL=postgresql://...
BOT_TOKEN=...

# Optional
REDIS_URL=redis://...
SUB_CHANNEL_ID=...
```

- [ ] Tất cả required variables đã set
- [ ] Không có secrets trong code
- [ ] `.env` file không commit vào git (check `.gitignore`)

---

## Deployment Steps

### Option 1: Local/VM Deployment

#### Step 1: Clone/Upload Code

```bash
cd /path/to/deployment
git clone <your-repo> .
# hoặc upload files
```

#### Step 2: Setup Environment

```bash
# Create virtual environment (optional)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# hoặc
venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

#### Step 3: Configure Environment

```bash
cp .env.example .env
nano .env  # Chỉnh sửa các giá trị
```

#### Step 4: Test Run

```bash
python main.py
```

Kiểm tra output:

```
Database Connection
Attempting to connect to the database...
Connected to PostgreSQL!
Tables checked & created successfully!
✅ Connected to Redis cache
======== Running on http://0.0.0.0:8000 ========
```

#### Step 5: Production Run (với systemd)

Tạo file `/etc/systemd/system/miniapp.service`:

```ini
[Unit]
Description=Mini App Backend
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/path/to/app
Environment="DATABASE_URL=postgresql://..."
Environment="REDIS_URL=redis://..."
Environment="BOT_TOKEN=..."
ExecStart=/path/to/venv/bin/python main.py
Restart=always

[Install]
WantedBy=multi-user.target
```

Khởi động service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable miniapp
sudo systemctl start miniapp
sudo systemctl status miniapp
```

---

### Option 2: Docker Deployment

#### Step 1: Build Image

```bash
docker build -t miniapp-backend:latest .
```

#### Step 2: Run Container

```bash
docker run -d \
  --name miniapp \
  -p 8000:8000 \
  -e DATABASE_URL="postgresql://..." \
  -e REDIS_URL="redis://..." \
  -e BOT_TOKEN="..." \
  --restart unless-stopped \
  miniapp-backend:latest
```

#### Step 3: Check Logs

```bash
docker logs -f miniapp
```

---

### Option 3: Docker Compose (Development)

#### Step 1: Create .env

```bash
cp .env.example .env
# Edit BOT_TOKEN and SUB_CHANNEL_ID
```

#### Step 2: Start Services

```bash
docker-compose up -d
```

#### Step 3: Check Services

```bash
docker-compose ps
docker-compose logs -f app
```

---

### Option 4: Railway/Heroku Deployment

#### Railway:

1. Connect GitHub repo
2. Add environment variables:
   - `DATABASE_URL` (auto-provided by Railway PostgreSQL)
   - `REDIS_URL` (add Redis plugin)
   - `BOT_TOKEN`
3. Deploy triggers automatically

#### Heroku:

```bash
heroku create miniapp-backend
heroku addons:create heroku-postgresql:mini
heroku addons:create heroku-redis:mini
heroku config:set BOT_TOKEN=...
git push heroku main
```

---

## Post-Deployment Verification

### 1. Health Check

```bash
curl https://your-domain.com/health
```

Expected response:

```json
{
  "status": "healthy",
  "database": "ok",
  "cache": "ok",
  "timestamp": "2026-01-10T..."
}
```

- [ ] Status = "healthy"
- [ ] Database = "ok"
- [ ] Cache = "ok" hoặc "disabled"

### 2. API Endpoints Test

#### Test user info (requires valid auth)

```bash
curl -X GET https://your-domain.com/userInfo/123 \
  -H "Authorization: tma <initData>"
```

- [ ] Response status 200 hoặc 401 (nếu auth invalid - đúng)
- [ ] Response time < 100ms

#### Test rate limiting

```bash
# Gửi nhiều requests
for i in {1..25}; do
  curl https://your-domain.com/health
done
```

- [ ] Một số requests bị 429 (Too Many Requests)
- [ ] Headers có X-RateLimit-\*

### 3. Performance Monitoring

#### Response Time

```bash
curl -w "\nTime: %{time_total}s\n" https://your-domain.com/health
```

- [ ] Time < 0.1s (100ms)

#### Compression

```bash
curl -H "Accept-Encoding: gzip" https://your-domain.com/health -v 2>&1 | grep "Content-Encoding"
```

- [ ] Response có `Content-Encoding: gzip`

#### Cache Verification

```bash
# Check Redis
redis-cli
> KEYS user:*
> TTL user:123
```

- [ ] Cache keys exist
- [ ] TTL > 0

### 4. Database Indexes

```bash
# Connect to PostgreSQL
psql $DATABASE_URL
```

```sql
-- Check indexes
SELECT schemaname, tablename, indexname
FROM pg_indexes
WHERE schemaname = 'public'
ORDER BY tablename, indexname;
```

- [ ] idx_users_balance exists
- [ ] idx_withdraw_user_status exists
- [ ] idx_minigame_user_time exists
- [ ] idx_invites_inviter exists
- [ ] idx_transactions_user_status exists

---

## Monitoring Setup

### 1. Logs

```bash
# Local
tail -f /var/log/miniapp.log

# Docker
docker logs -f miniapp

# Systemd
journalctl -u miniapp -f
```

- [ ] No error messages
- [ ] "Connected to PostgreSQL!" visible
- [ ] "Connected to Redis cache" visible (if Redis enabled)

### 2. Resource Usage

#### CPU & Memory

```bash
# Local
top
htop

# Docker
docker stats miniapp
```

- [ ] CPU < 50% (idle state)
- [ ] Memory < 500MB (idle state)

#### Database Connections

```sql
SELECT count(*)
FROM pg_stat_activity
WHERE datname = 'your_database';
```

- [ ] Connections between 10-50
- [ ] No idle connections > 5 minutes

### 3. Error Tracking

Setup monitoring tool (optional):

- Sentry.io for error tracking
- New Relic for APM
- DataDog for infrastructure monitoring

---

## Load Testing (Optional)

### Tool: k6

```javascript
// test.js
import http from 'k6/http'
import { check } from 'k6'

export const options = {
  stages: [
    { duration: '1m', target: 100 }, // Ramp up to 100 users
    { duration: '3m', target: 100 }, // Stay at 100 users
    { duration: '1m', target: 0 }, // Ramp down
  ],
}

export default function () {
  const res = http.get('https://your-domain.com/health')
  check(res, {
    'status is 200': (r) => r.status === 200,
    'response time < 100ms': (r) => r.timings.duration < 100,
  })
}
```

Run test:

```bash
k6 run test.js
```

Expected results:

- [ ] ✓ 95% requests < 100ms
- [ ] ✓ 0% failed requests
- [ ] ✓ No server errors

---

## Rollback Plan

### If Issues Occur:

#### 1. Quick Rollback (disable optimizations)

Edit `main.py`:

```python
# Comment out new middlewares
app = web.Application(
    middlewares=[
        # compress_middleware,  # DISABLED
        # rate_limit_middleware,  # DISABLED
        cors_middleware
    ]
)
```

Restart app:

```bash
sudo systemctl restart miniapp
# or
docker restart miniapp
```

#### 2. Full Rollback

```bash
git checkout <previous-commit>
# or restore backup
sudo systemctl restart miniapp
```

---

## Scaling Checklist (When Needed)

### Signs You Need to Scale:

- [ ] Response time > 200ms consistently
- [ ] CPU usage > 80%
- [ ] Database connections maxed out (50/50)
- [ ] Error rate > 1%

### Vertical Scaling Steps:

1. [ ] Increase server RAM (2GB → 4GB → 8GB)
2. [ ] Increase CPU cores (2 → 4)
3. [ ] Increase database pool size (50 → 100)
4. [ ] Upgrade database instance

### Horizontal Scaling Steps:

1. [ ] Setup load balancer
2. [ ] Deploy multiple app instances
3. [ ] Shared Redis cluster
4. [ ] Database read replicas
5. [ ] CDN for static assets (if any)

---

## Security Checklist

- [ ] HTTPS enabled (SSL certificate)
- [ ] Environment variables not in code
- [ ] Database has strong password
- [ ] Redis has password (if exposed)
- [ ] Rate limiting enabled
- [ ] CORS configured properly
- [ ] No debug mode in production
- [ ] Firewall rules configured
- [ ] Regular backups enabled

---

## Backup Strategy

### Database Backup

```bash
# Manual backup
pg_dump $DATABASE_URL > backup_$(date +%Y%m%d).sql

# Restore
psql $DATABASE_URL < backup_20260110.sql
```

### Automated Backup (crontab)

```bash
# Daily at 2 AM
0 2 * * * pg_dump $DATABASE_URL > /backups/db_$(date +\%Y\%m\%d).sql
```

- [ ] Automated backups configured
- [ ] Backup retention policy defined (7-30 days)
- [ ] Restore process tested

---

## Success Criteria

### ✅ Deployment Successful When:

1. **Health Check**: `/health` returns healthy status
2. **Performance**: Response time < 100ms for 95% requests
3. **Stability**: No crashes for 24 hours
4. **Cache**: Cache hit rate > 50%
5. **Database**: All indexes created
6. **Monitoring**: Logs show no errors
7. **Security**: Rate limiting working
8. **Compression**: Gzip enabled

---

## Support & Troubleshooting

### Common Issues:

#### Issue: Redis connection failed

**Solution**: App will work without cache. To fix:

```bash
# Check Redis running
redis-cli ping
# Start Redis
docker run -d -p 6379:6379 redis:7-alpine
```

#### Issue: Database pool exhausted

**Solution**: Increase pool size in `database.py`:

```python
max_size=100  # from 50
```

#### Issue: High memory usage

**Solution**:

- Reduce database pool size
- Reduce cache TTL
- Implement cache eviction policy

#### Issue: Slow responses

**Check**:

1. Database query performance
2. Cache hit rate
3. Network latency
4. Server resources

---

## Contact & Support

- Documentation: [README.md](README.md)
- Architecture: [ARCHITECTURE.md](ARCHITECTURE.md)
- Optimization Guide: [OPTIMIZATION_GUIDE.md](OPTIMIZATION_GUIDE.md)

---

**Last Updated**: January 10, 2026
**Version**: 2.0 (Optimized)
