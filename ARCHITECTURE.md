# Refactored Architecture Overview

## New Project Structure

```
src/
├── api/
│   ├── app.py                 # Application factory and route configuration
│   └── routes/
│       ├── auth.py            # Authentication endpoints
│       ├── users.py           # User management endpoints
│       ├── banking.py         # Banking/withdrawal endpoints
│       ├── predictions.py     # Game prediction endpoints
│       ├── referrals.py       # Referral system endpoints
│       └── webhooks.py        # External webhook handlers
│
├── core/
│   ├── config.py              # Pydantic settings management
│   ├── database.py            # AsyncPG pool manager
│   ├── cache.py               # Redis cache abstraction
│   ├── logging.py             # Structured logging setup
│   └── exceptions.py          # Custom exception classes
│
├── middleware/
│   ├── auth.py                # Telegram auth validation
│   ├── error_handler.py       # Exception → APIResponse conversion
│   ├── rate_limiter.py        # Redis-backed rate limiting
│   └── request_id.py          # Request tracing
│
├── repositories/
│   ├── base.py                # Base repository with CRUD
│   ├── user_repository.py     # User data access
│   ├── prediction_repository.py
│   ├── transaction_repository.py
│   └── invite_repository.py
│
├── services/
│   ├── user_service.py        # User operations with caching
│   ├── prediction_service.py  # Game logic
│   ├── referral_service.py    # Referral rewards
│   ├── payment_service.py     # Payment processing
│   └── telegram_service.py    # Telegram bot notifications
│
├── schemas/
│   ├── common.py              # Common response models
│   ├── auth.py                # Auth request/response
│   ├── user.py                # User models
│   ├── prediction.py          # Prediction models
│   └── banking.py             # Banking models
│
├── utils/
│   ├── validators.py          # Input validation functions
│   └── parsers.py             # Data parsing helpers
│
├── migrations/                # Alembic database migrations (future)
└── tests/                     # Test suites (future)
```

## Key Design Patterns

### 1. Dependency Injection
Global singleton instances for shared resources:

```python
# In services/prediction_service.py
from src.repositories.prediction_repository import prediction_repository
from src.repositories.invite_repository import invite_repository
from src.core.cache import cache

async def create_prediction(user_id: int, guess: int):
    # Uses injected dependencies
    result = await prediction_repository.create_prediction(user_id, guess)
    await cache.invalidate_pattern(f"user:{user_id}:*")
    return result
```

### 2. Repository Pattern
Data access abstraction with parameterized queries:

```python
# In repositories/user_repository.py
async def get_by_user_id(self, user_id: int):
    return await self.pool.fetchrow(
        "SELECT * FROM users WHERE user_id = $1",
        user_id
    )
```

### 3. Service Layer
Business logic with caching and error handling:

```python
# In services/user_service.py
@cache_ttl("user_data", 300)  # 5 minute cache
async def get_user(self, user_id: int):
    return await user_repository.get_by_user_id(user_id)
```

### 4. Exception Hierarchy
Centralized error handling:

```python
# Custom exceptions
ApplicationError (base)
├── ValidationError
├── AuthenticationError
├── NotFoundError
├── InsufficientBalanceError
└── DuplicateGuessError

# Middleware catches and converts to APIResponse
ErrorHandlerMiddleware() →
    ApplicationError → {"ok": false, "error": "message", "error_code": "CODE"}
```

### 5. Middleware Stack
Request processing pipeline:

```
HTTP Request
    ↓
RequestIDMiddleware (X-Request-ID generation)
    ↓
ErrorHandlerMiddleware (exception handling)
    ↓
AuthMiddleware (Telegram validation)
    ↓
RateLimiterMiddleware (Redis-backed limits)
    ↓
Route Handler
    ↓
HTTPResponse
```

## Database Connection Management

### Pool Configuration
```python
# In core/database.py
asyncpg.create_pool(
    dsn=database_url,
    min_size=10,          # Minimum 10 connections
    max_size=50,          # Maximum 50 connections
    max_queries=50000,    # Reuse connections after 50k queries
    max_inactive_connection_lifetime=300,  # Close idle connections
    timeout=60,
)
```

### Usage Pattern
```python
# Automatic connection acquisition
async with self.pool.acquire() as conn:
    result = await conn.fetchrow("SELECT * FROM users WHERE user_id = $1", user_id)

# For transactions
async with self.pool.acquire() as conn:
    async with conn.transaction():
        await conn.execute("UPDATE users SET balance = balance + $1 WHERE user_id = $2", 1000, user_id)
```

## Caching Strategy

### TTL Configuration
```python
# In core/config.py
cache_ttl_user_data = 300        # 5 minutes
cache_ttl_predictions = 86400    # 24 hours
cache_ttl_bank_accounts = 600    # 10 minutes
cache_ttl_withdraw_history = 60  # 1 minute
```

### Invalidation Pattern
```python
# In services/user_service.py
async def add_balance(self, user_id, amount):
    balance = await user_repository.add_balance(user_id, amount)
    # Invalidate all user-related cache
    await cache.invalidate_pattern(f"user:{user_id}:*")
    return balance
```

## API Response Format

All endpoints return consistent JSON format:

### Success Response
```json
{
    "ok": true,
    "data": {
        "user_id": 123,
        "balance": 50000,
        ...
    }
}
```

### Error Response
```json
{
    "ok": false,
    "error": "User not found",
    "error_code": "NOT_FOUND",
    "status_code": 404
}
```

## Rate Limiting

### Per-User Limits
```python
# In middleware/rate_limiter.py
/validate          → 20 requests/minute
/withdraw-request  → 5 requests/minute
(default)          → 100 requests/minute
```

### Redis Key Format
```python
rate_limit:user:{user_id}  # Per-user tracking
rate_limit:ip:{ip_address}  # Per-IP for unauthenticated
```

## Authentication Flow

```
HTTP Request with initData
    ↓
AuthMiddleware.extract_init_data()
    ├─ Check Authorization header (tma <data>)
    ├─ Check POST body (initData field)
    └─ Check query parameter
    ↓
validate_telegram_init_data(initData)
    ├─ Verify HMAC-SHA256 signature
    ├─ Check auth_date expiry (86400 seconds)
    └─ Extract user_data
    ↓
request["user_id"] = user_id
request["user_data"] = user_data
    ↓
Route Handler (access as request["user_id"])
```

## Service Integration Points

### User Service
- Get/create users
- Manage balance (add/subtract)
- Store bank account info
- Cache integration

### Prediction Service
- Create daily predictions
- Enforce one-per-day constraint
- Update loto guesses
- Timezone-aware (Asia/Ho_Chi_Minh)

### Referral Service
- Track invitations
- Process referral rewards (1000 VNĐ)
- Calculate total earnings from referrals

### Payment Service
- Process webhook postbacks
- Validate MD5 hash
- Handle transaction status (complete/reverse)
- Create transaction records

### Telegram Service
- Send user notifications
- Batch message operations
- Retry logic with exponential backoff
- Rate limiting (Semaphore=25)

## Logging Infrastructure

### Structured Logging
```python
# In core/logging.py
Plain format:  [LEVEL] logger:line - message
JSON format:   {"timestamp": "...", "level": "...", "logger": "...", "message": "..."}
```

### Usage
```python
from src.core.logging import get_logger
logger = get_logger(__name__)

logger.info("User created", extra={"user_id": 123, "balance": 0})
logger.error(f"Balance update failed", exc_info=True)
```

## Configuration Management

### Environment-Based
```python
# In .env
DATABASE_URL=postgresql://user:pass@localhost/db
REDIS_URL=redis://localhost:6379/0
TELEGRAM_BOT_TOKEN=xxx
SERVER_PORT=8000
```

### Pydantic Validation
```python
# In core/config.py
class Settings(BaseSettings):
    database_url: str
    redis_url: str
    server_port: int = 8000  # Default value
    
    class Config:
        env_file = ".env"
```

## Testing Architecture (Future)

```
tests/
├── unit/
│   ├── test_services/
│   ├── test_repositories/
│   └── test_utils/
│
├── integration/
│   ├── test_api/
│   ├── test_middleware/
│   └── test_database/
│
└── conftest.py            # Pytest fixtures
```

### Mock Strategy
```python
# In tests/conftest.py
@pytest.fixture
async def user_service_mock(monkeypatch):
    mock_service = AsyncMock(spec=UserService)
    mock_service.get_user.return_value = {"user_id": 123, "balance": 0}
    monkeypatch.setattr("src.services.user_service", mock_service)
    return mock_service
```

## Performance Optimizations

1. **Connection Pooling**: AsyncPG with 10-50 connections
2. **Caching**: Redis with TTL-based invalidation
3. **Rate Limiting**: Redis-backed sliding window
4. **Batch Operations**: Group database queries where possible
5. **Async/Await**: Non-blocking I/O throughout
6. **Parameterized Queries**: SQL injection prevention + efficient parsing

## Migration Path from Monolith

### Phase 1: Parallel Development (Current)
- New architecture in `src/` directory
- Old code in `main.py` / `database.py` still functional
- Can test new code independently

### Phase 2: Route Migration
- Migrate routes from `main.py` to new `src/api/routes/`
- Update imports to use new services
- Run both in parallel during transition

### Phase 3: Data Access Migration
- Gradually replace `db.*` calls with repository calls
- Leverage caching at service layer
- Monitor performance improvements

### Phase 4: Cleanup
- Remove old `main.py` and `database.py`
- Consolidate to new structure only
- Deploy to production

## Running the New Application

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your values

# Start with Docker
docker-compose up -d

# Or run directly
python main_refactored.py
```

## Performance Targets (7-Week Plan)

| Metric | Current | Target | Weeks |
|--------|---------|--------|-------|
| Concurrent Req/s | 50 | 1000 | 7 |
| Avg Response Time | 500ms | 50ms | 7 |
| DB Connection Reuse | 0% | 95%+ | 2 |
| Cache Hit Rate | 0% | 80%+ | 3 |
| Error Rate | 2% | 0.1% | 5 |

---

**Status**: ✅ Week 2-3 infrastructure complete. Ready for testing and Week 5 integration.
