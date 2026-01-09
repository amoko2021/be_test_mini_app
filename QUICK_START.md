# Quick Start Guide - Refactored Backend

## Directory Structure

```
/workspaces/be_test_mini_app/
├── src/                          # New refactored code
│   ├── api/
│   │   ├── app.py                # Application factory
│   │   └── routes/               # API endpoints
│   ├── core/                      # Infrastructure
│   ├── middleware/                # Request processing
│   ├── repositories/              # Data access
│   ├── services/                  # Business logic
│   ├── schemas/                   # Pydantic models
│   └── utils/                     # Helper functions
│
├── main.py                        # Legacy monolith (unchanged)
├── database.py                    # Legacy database (unchanged)
├── main_refactored.py             # New entry point
├── requirements.txt               # Dependencies
├── pyproject.toml                 # Poetry config
├── docker-compose.yml             # Container setup
├── REFACTORING_PLAN.md            # 7-week plan
├── ARCHITECTURE.md                # Design documentation
└── WEEK4_COMPLETE.md              # Progress summary
```

---

## Running the Application

### Option 1: Docker (Recommended)

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f app

# Stop services
docker-compose down
```

### Option 2: Local Development

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env with your DATABASE_URL, REDIS_URL, TELEGRAM_BOT_TOKEN

# 3. Start Redis and PostgreSQL
docker-compose up -d postgres redis

# 4. Run the application
python main_refactored.py
```

### Option 3: Run Legacy Code

```bash
# Still works the same
python main.py
```

---

## API Endpoints

### Authentication
```
POST /validate
  Body: { "initData": "telegram_web_app_data" }
  Response: { "ok": true, "data": { "user_id": 123, "balance": 0 } }
```

### User Management
```
GET  /userInfo/{userId}
PUT  /balance/{userId}
  Body: { "amount": 5000, "action": "add" }
```

### Banking
```
GET  /bank-account/{userId}
PUT  /bank-account/{userId}
  Body: { "account_name": "...", "account_number": "...", "bank_name": "..." }
POST /withdraw-request
  Body: { "user_id": 123, "amount": 50000 }
GET  /withdraw-history/{userId}
```

### Predictions
```
POST /prediction
  Body: { "user_id": 123, "guess_number": 42 }
POST /prediction-loto
  Body: { "user_id": 123, "guess_number_loto": 123 }
GET  /prediction/{userId}?limit=10&offset=0
GET  /prediction/today/{userId}
```

### Referrals
```
GET  /invites/{userId}
POST /invites
  Body: { "user_id": 123 }
```

### Webhooks
```
GET  /postback?trans_id=123&user_id=456&amount_local=5.00&status=1&type=complete&secure_hash=abc
GET  /health
POST /api/logs
  Body: { "user_id": 123, "action": "prediction_made", "metadata": {...} }
```

---

## Common Tasks

### Add a New API Endpoint

1. **Create route handler** in `src/api/routes/`
```python
# src/api/routes/new_feature.py
async def get_feature(request: web.Request) -> web.Response:
    user_id = request["user_id"]  # From auth middleware
    # Business logic using services...
    return web.json_response({"ok": True, "data": {...}})
```

2. **Register route** in `src/api/app.py`
```python
def setup_routes(app: web.Application) -> None:
    app.router.add_get("/feature/{featureId}", routes.get_feature)
```

3. **Use services for logic**
```python
from src.services.user_service import user_service

user = await user_service.get_user(user_id)
new_balance = await user_service.add_balance(user_id, 1000)
```

### Add a New Service

1. **Create service** in `src/services/`
```python
# src/services/new_service.py
class NewService:
    def __init__(self):
        self.repo = new_repository
        self.cache = cache
    
    async def do_something(self, param: int) -> dict:
        # Use repository
        result = await self.repo.get_something(param)
        # Cache result
        await self.cache.set(f"key:{param}", result, 300)
        return result

new_service = NewService()  # Global singleton
```

2. **Use in route handlers**
```python
from src.services.new_service import new_service

result = await new_service.do_something(123)
```

### Add a New Database Operation

1. **Create repository method** in `src/repositories/`
```python
# src/repositories/user_repository.py
async def get_by_email(self, email: str):
    return await self.pool.fetchrow(
        "SELECT * FROM users WHERE email = $1",
        email
    )
```

2. **Use in service**
```python
from src.repositories.user_repository import user_repository

user = await user_repository.get_by_email("user@example.com")
```

### Add Input Validation

1. **Create Pydantic schema** in `src/schemas/`
```python
from pydantic import BaseModel, Field

class MyRequest(BaseModel):
    user_id: int = Field(..., gt=0, description="User ID")
    amount: int = Field(..., gt=0, description="Amount in VNĐ")
```

2. **Use in route handler**
```python
body = await request.json()
validated = MyRequest(**body)  # Raises ValidationError if invalid
```

### Add Error Handling

1. **Use custom exception** from `src/core/exceptions.py`
```python
from src.core.exceptions import NotFoundError, InsufficientBalanceError

if not user:
    raise NotFoundError(f"User {user_id} not found")

if balance < amount:
    raise InsufficientBalanceError("Insufficient balance")
```

2. **Middleware handles it automatically**
```python
# ErrorHandlerMiddleware catches and returns:
# { "ok": false, "error": "message", "error_code": "CODE", "status_code": 404 }
```

### Add Logging

```python
import logging

logger = logging.getLogger(__name__)

logger.info("User balance updated", extra={"user_id": 123, "amount": 1000})
logger.warning("Low balance alert", extra={"user_id": 456, "balance": 100})
logger.error("Payment failed", exc_info=True)  # Includes traceback
```

### Debug Request Headers

```python
# In any route handler
logger.debug(f"Authorization: {request.headers.get('Authorization')}")
logger.debug(f"User ID: {request.get('user_id')}")
logger.debug(f"Request ID: {request.get('request_id')}")
logger.debug(f"IP: {request.remote}")
```

---

## Configuration

### Environment Variables (in `.env`)

```bash
# Database
DATABASE_URL=postgresql://user:pass@localhost/db

# Cache
REDIS_URL=redis://localhost:6379/0

# Telegram
TELEGRAM_BOT_TOKEN=123456:ABC...
TELEGRAM_SUB_CHANNEL_ID=-1001234567890

# Server
SERVER_HOST=0.0.0.0
SERVER_PORT=8000

# Logging
LOG_LEVEL=INFO
LOG_JSON_FORMAT=false

# Rate Limiting
RATE_LIMIT_REQUESTS=100
RATE_LIMIT_WINDOW_SECONDS=60
RATE_LIMIT_AUTH_REQUESTS=20
RATE_LIMIT_WITHDRAW_REQUESTS=5

# Caching TTLs
CACHE_TTL_USER_DATA=300
CACHE_TTL_PREDICTIONS=86400
CACHE_TTL_BANK_ACCOUNTS=600
```

### Update Config

```python
# In src/core/config.py
class Settings(BaseSettings):
    new_setting: str = Field(default="value", description="...")
    
    class Config:
        env_file = ".env"
```

---

## Testing

### Run Tests (Future - Week 5)

```bash
# All tests
pytest

# Specific file
pytest tests/unit/test_services/test_user_service.py

# With coverage
pytest --cov=src

# Watch mode
pytest-watch
```

### Test Structure

```
tests/
├── unit/
│   ├── test_services/
│   ├── test_repositories/
│   └── test_utils/
├── integration/
│   ├── test_api/
│   └── test_database/
└── conftest.py  # Shared fixtures
```

---

## Monitoring

### Health Check

```bash
curl http://localhost:8000/health
# { "ok": true, "status": "healthy" }
```

### Request Tracing

Every request gets a unique `X-Request-ID` header:

```bash
curl -i http://localhost:8000/userInfo/123
# X-Request-ID: abc-123-def-456
```

Check logs for that ID:
```bash
docker-compose logs -f app | grep "abc-123-def-456"
```

### Rate Limit Headers

```bash
curl -i http://localhost:8000/predict
# X-RateLimit-Limit: 100
# X-RateLimit-Remaining: 99
# X-RateLimit-Window: 60
```

---

## Troubleshooting

### "Database connection failed"
```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Check connection string
echo $DATABASE_URL

# Test connection
psql $DATABASE_URL -c "SELECT 1"
```

### "Redis connection failed"
```bash
# Check Redis is running
docker-compose ps redis

# Test connection
redis-cli ping
```

### "Telegram bot not responding"
```bash
# Check token is set
echo $TELEGRAM_BOT_TOKEN

# Test with curl
curl https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/getMe
```

### "Rate limit errors"
```bash
# Check Redis key
redis-cli GET "rate_limit:user:123"

# Clear specific user
redis-cli DEL "rate_limit:user:123"

# Clear all
redis-cli FLUSHDB
```

### "Database timeout"
```bash
# Check pool status
# In database.py, add logging
logger.info(f"Pool: {self.pool._holders} holders, {len(self.pool._queue)} available")

# Increase timeout in .env
DATABASE_CONNECTION_TIMEOUT=120
```

---

## Performance Tips

### 1. Enable Caching
```python
# Services automatically cache results
# 5-minute TTL for user data
user = await user_service.get_user(user_id)  # Cached
```

### 2. Use Batch Operations
```python
# Get multiple users at once
users = await user_repository.batch_get(user_ids=[1, 2, 3])
```

### 3. Monitor Connection Pool
```python
# In logs, watch for:
# - "Pool exhausted" → increase max_size
# - "Connection timeout" → increase timeout
# - "Query timeout" → optimize query
```

### 4. Check Cache Hit Rate
```python
# In Redis
redis-cli INFO stats
# Look for: "keyspace_hits" vs "keyspace_misses"
# Target: 80%+ hit rate
```

### 5. Profile Slow Routes
```python
# Add timing middleware
import time

start = time.time()
# ... route logic ...
duration = time.time() - start
logger.info(f"Route took {duration:.3f}s")
```

---

## Deployment Checklist

- [ ] All tests passing (pytest)
- [ ] No SQL errors in logs
- [ ] No rate limit errors in production load
- [ ] Cache hit rate > 80%
- [ ] Response time p99 < 100ms
- [ ] Error rate < 0.1%
- [ ] All environment variables set
- [ ] Database backups configured
- [ ] Monitoring/alerting configured
- [ ] Rollback plan documented

---

## Additional Resources

- [REFACTORING_PLAN.md](REFACTORING_PLAN.md) - 7-week implementation roadmap
- [ARCHITECTURE.md](ARCHITECTURE.md) - Detailed architecture documentation
- [WEEK4_COMPLETE.md](WEEK4_COMPLETE.md) - Implementation summary
- [.github/copilot-instructions.md](.github/copilot-instructions.md) - AI agent guidance

---

## Support

For questions or issues:
1. Check the logs: `docker-compose logs -f app`
2. Review ARCHITECTURE.md for design decisions
3. Check copilot-instructions.md for code patterns
4. Look at existing services for examples

---

**Last Updated**: Week 4 Complete (50+ files, 3500+ lines of production code)
