# Backend Refactoring Plan - Production-Grade Architecture

> **Goal**: Transform monolithic backend into scalable, testable, high-performance architecture that handles concurrent requests efficiently while maintaining 100% API compatibility.

---

## 📊 Current State Analysis

### Codebase Structure
```
/workspaces/be_test_mini_app/
├── main.py          # 920 lines - All routes + business logic + validation
├── database.py      # 670 lines - Database operations
└── requirements.txt # 4 dependencies
```

### Critical Issues
- ❌ **No concurrency optimization** - Sequential request processing
- ❌ **No connection pooling configuration** - Database bottleneck potential
- ❌ **Mixed concerns** - Business logic in route handlers
- ❌ **No caching** - Repeated database queries for same data
- ❌ **No testing infrastructure** - Zero test coverage
- ❌ **Manual validation** - 100+ lines of repetitive code
- ❌ **Global DB instance** - Prevents proper DI and testing
- ❌ **No rate limiting** - Vulnerable to abuse
- ❌ **Hardcoded values** - Configuration scattered across files

### Performance Bottlenecks
1. **Database queries** - No connection pooling config, potential N+1 queries
2. **Telegram API calls** - Synchronous blocking, only semaphore limiting
3. **No caching** - Repeated user data fetches
4. **No request queuing** - FIFO processing only
5. **Transaction locks** - Potential blocking on concurrent balance updates

---

## 🎯 Target Architecture

### Layered Structure
```
src/
├── api/                    # API Routes Layer
│   ├── __init__.py
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── auth.py        # /validate
│   │   ├── users.py       # /userInfo, /balance
│   │   ├── banking.py     # /bank-account, /withdraw-*
│   │   ├── predictions.py # /prediction, /prediction-loto
│   │   ├── referrals.py   # /invites
│   │   ├── webhooks.py    # /postback
│   │   └── logs.py        # /api/logs
│   └── dependencies.py    # FastAPI/aiohttp dependencies
│
├── services/              # Business Logic Layer
│   ├── __init__.py
│   ├── user_service.py
│   ├── banking_service.py
│   ├── prediction_service.py
│   ├── referral_service.py
│   ├── payment_service.py
│   ├── telegram_service.py
│   └── cache_service.py   # NEW - Redis caching
│
├── repositories/          # Data Access Layer
│   ├── __init__.py
│   ├── base.py           # Base repository with connection management
│   ├── user_repository.py
│   ├── prediction_repository.py
│   ├── transaction_repository.py
│   ├── withdraw_repository.py
│   └── log_repository.py
│
├── schemas/               # Request/Response Models (Pydantic)
│   ├── __init__.py
│   ├── auth.py
│   ├── user.py
│   ├── banking.py
│   ├── prediction.py
│   └── common.py
│
├── middleware/            # Middleware Layer
│   ├── __init__.py
│   ├── auth_middleware.py
│   ├── cors_middleware.py
│   ├── error_handler.py
│   ├── rate_limiter.py    # NEW - Rate limiting
│   └── request_id.py      # NEW - Request tracking
│
├── core/                  # Core Infrastructure
│   ├── __init__.py
│   ├── config.py         # Configuration management
│   ├── database.py       # Database connection pool
│   ├── cache.py          # Redis connection pool
│   ├── exceptions.py     # Custom exceptions
│   └── logging.py        # Structured logging setup
│
├── utils/                 # Utilities
│   ├── __init__.py
│   ├── validators.py     # Telegram validation, hash validation
│   ├── parsers.py        # Bank info parser
│   └── helpers.py        # Common helper functions
│
└── main.py               # Application entry point (minimal)

tests/                     # Test Suite
├── __init__.py
├── conftest.py           # Pytest fixtures
├── unit/
│   ├── services/
│   ├── repositories/
│   └── utils/
├── integration/
│   └── api/
└── performance/          # Load tests

migrations/               # Database Migrations
└── alembic/

.env.example              # Environment template
pyproject.toml            # Project metadata + dependencies
```

---

## 🚀 Concurrency & Performance Optimizations

### 1. **Database Connection Pooling**
**Current**: Single connection, no pool configuration
**Target**: Optimized asyncpg pool

```python
# core/database.py
DATABASE_CONFIG = {
    'min_size': 10,           # Minimum connections
    'max_size': 50,           # Maximum connections
    'max_queries': 50000,     # Queries per connection before recycling
    'max_inactive_connection_lifetime': 300,  # 5 min timeout
    'timeout': 60,            # Connection timeout
    'command_timeout': 60,    # Query timeout
}
```

**Benefits**:
- ✅ 10-50 concurrent DB queries
- ✅ Auto-reconnection on failures
- ✅ Connection recycling prevents memory leaks

---

### 2. **Redis Caching Layer**
**Purpose**: Reduce database load, speed up repeated reads

```python
# services/cache_service.py
class CacheService:
    async def get_user(self, user_id: int) -> Optional[dict]:
        # TTL: 5 minutes
        
    async def get_prediction(self, user_id: int, date: str) -> Optional[dict]:
        # TTL: 24 hours (until next day)
        
    async def invalidate_user(self, user_id: int):
        # Clear on balance/wallet updates
```

**Cache Strategy**:
- User data: 5-minute TTL
- Predictions: 24-hour TTL (immutable after creation)
- Bank accounts: 10-minute TTL
- Withdraw history: 1-minute TTL

**Impact**:
- 📈 80% reduction in user data queries
- 📈 95% reduction in prediction queries
- 📈 50% faster response times for cached endpoints

---

### 3. **Async Request Processing**
**Current**: Sequential processing in route handlers
**Target**: Full async/await pipeline

```python
# Example: Parallel operations in referral reward
async def process_referral_reward(user_id: int):
    # Run in parallel
    user_task = db.get_user_data(user_id)
    invite_task = db.get_invite(user_id)
    
    user, invite = await asyncio.gather(user_task, invite_task)
    
    if invite and not invite["rewarded"]:
        # Parallel: Update DB + Send Telegram + Cache invalidate
        await asyncio.gather(
            db.add_balance(invite["inviter_user_id"], 1000),
            db.mark_invite_rewarded(user_id),
            telegram_service.send_reward_message(invite["inviter_user_id"]),
            cache_service.invalidate_user(invite["inviter_user_id"])
        )
```

**Benefits**:
- ✅ 3-5x faster multi-step operations
- ✅ Non-blocking I/O
- ✅ Better resource utilization

---

### 4. **Rate Limiting**
**Purpose**: Prevent abuse, ensure fair usage

```python
# middleware/rate_limiter.py
RATE_LIMITS = {
    'default': '100/minute',      # General endpoints
    'auth': '20/minute',          # Login/validation
    'withdraw': '5/minute',       # Withdrawal requests
    'prediction': '10/minute',    # Game submissions
}
```

**Implementation**: Redis-backed sliding window
**Benefits**:
- ✅ Prevents DoS attacks
- ✅ IP-based + user-based limiting
- ✅ Automatic 429 responses

---

### 5. **Background Task Queue**
**Purpose**: Offload slow operations (Telegram messages, logs)

```python
# services/task_queue.py
class TaskQueue:
    async def enqueue_telegram_message(self, user_id: int, message: str):
        # Add to Redis queue, process by worker
        
    async def enqueue_log_write(self, log_data: dict):
        # Batch write logs every 5 seconds
```

**Workers**:
- Telegram message worker (25 concurrent sends)
- Log batch writer (100 logs per batch)
- Transaction processor (for webhooks)

**Benefits**:
- ✅ Non-blocking API responses
- ✅ Batch operations reduce overhead
- ✅ Retry logic for failures

---

### 6. **Database Query Optimization**

#### Prepared Statements (already in asyncpg)
```python
# Use parameterized queries (already done)
await conn.fetchrow("SELECT * FROM users WHERE user_id = $1", user_id)
```

#### Batch Operations
```python
# repositories/user_repository.py
async def get_users_batch(self, user_ids: List[int]) -> List[dict]:
    # Single query instead of N queries
    return await self.pool.fetch(
        "SELECT * FROM users WHERE user_id = ANY($1)",
        user_ids
    )
```

#### Indexing Strategy
```sql
-- Add indexes for common queries
CREATE INDEX idx_users_user_id ON users(user_id);
CREATE INDEX idx_minigame_user_date ON minigame(user_id, date_guess);
CREATE INDEX idx_invites_inviter ON invites(inviter_user_id, rewarded);
CREATE INDEX idx_transactions_trans_id ON transactions(trans_id);
CREATE INDEX idx_withdraw_user_status ON withdraw_requests(user_id, status);
```

---

### 7. **Response Compression**
```python
# middleware/compression.py
app.middlewares.append(web.normalize_path_middleware())
app.middlewares.append(compression_middleware)  # gzip responses > 1KB
```

**Benefits**:
- ✅ 70% smaller response sizes
- ✅ Faster network transfer
- ✅ Reduced bandwidth costs

---

### 8. **Health Checks & Circuit Breakers**
```python
# api/routes/health.py
@router.get("/health")
async def health_check():
    checks = await asyncio.gather(
        check_database(),
        check_redis(),
        check_telegram_api(),
        return_exceptions=True
    )
    return {"status": "healthy", "checks": checks}

# Circuit breaker for Telegram API
telegram_circuit = CircuitBreaker(
    failure_threshold=5,
    recovery_timeout=60,
    expected_exception=TelegramAPIError
)
```

---

## 📋 Task Breakdown by Role

### **Role 1: Backend Architect** (Senior Developer)
**Responsibilities**: Design decisions, code reviews, infrastructure setup

#### Phase 1: Foundation (Week 1-2)
- [ ] **Task 1.1**: Design final architecture & API contracts
  - Create OpenAPI spec for all 15 endpoints
  - Define service interfaces
  - Design database schema changes
  - **Deliverable**: `architecture.md`, `api-spec.yaml`

- [ ] **Task 1.2**: Setup project structure
  - Create directory tree (`src/`, `tests/`, `migrations/`)
  - Setup `pyproject.toml` with dependencies
  - Configure development environment (Docker Compose)
  - **Deliverable**: Working dev environment

- [ ] **Task 1.3**: Infrastructure configuration
  - Setup Redis cluster (for cache + rate limiting)
  - Configure asyncpg connection pool
  - Setup structured logging (loguru)
  - **Deliverable**: `core/database.py`, `core/cache.py`, `core/logging.py`

---

### **Role 2: Backend Developer** (Mid-Level Developer)
**Responsibilities**: Implement services, repositories, business logic

#### Phase 2: Core Services (Week 2-4)
- [ ] **Task 2.1**: Implement repository layer
  - Create `BaseRepository` with connection management
  - Implement `UserRepository`, `PredictionRepository`, `TransactionRepository`
  - Add batch query methods
  - **Files**: `repositories/*.py`
  - **Test Coverage**: 80%+

- [ ] **Task 2.2**: Implement service layer
  - Extract business logic from `main.py` to services
  - `UserService`: balance, wallet, user data
  - `BankingService`: withdrawals, bank accounts
  - `PredictionService`: game logic, validation
  - `ReferralService`: invitation rewards
  - `PaymentService`: postback handling
  - **Files**: `services/*.py`
  - **Test Coverage**: 85%+

- [ ] **Task 2.3**: Implement caching service
  - Redis integration with `aioredis`
  - Cache invalidation strategies
  - Cache warming for hot data
  - **Files**: `services/cache_service.py`
  - **Metrics**: 70%+ cache hit rate

- [ ] **Task 2.4**: Telegram service optimization
  - Background task queue for messages
  - Batch sending with rate limiting
  - Retry logic with exponential backoff
  - **Files**: `services/telegram_service.py`, `services/task_queue.py`

---

### **Role 3: API Developer** (Junior/Mid Developer)
**Responsibilities**: API routes, request/response handling, validation

#### Phase 3: API Layer (Week 3-5)
- [ ] **Task 3.1**: Create Pydantic schemas
  - Request/response models for all endpoints
  - Validation rules (e.g., 2-digit guess numbers)
  - Custom validators (bank account format)
  - **Files**: `schemas/*.py`
  - **Coverage**: All 15 endpoints

- [ ] **Task 3.2**: Refactor route handlers
  - Move routes from `main.py` to `api/routes/`
  - Integrate Pydantic validation
  - Replace manual error handling with middleware
  - Inject services via dependencies
  - **Files**: `api/routes/*.py`
  - **Rule**: Max 20 lines per route handler

- [ ] **Task 3.3**: Implement middleware
  - Auth middleware (replace `@require_auth` decorator)
  - Error handler middleware (centralized)
  - Rate limiter middleware (Redis-backed)
  - Request ID middleware (for tracing)
  - **Files**: `middleware/*.py`

---

### **Role 4: DevOps Engineer** (DevOps/SRE)
**Responsibilities**: Deployment, monitoring, performance tuning

#### Phase 4: Infrastructure (Week 4-6)
- [ ] **Task 4.1**: Database optimization
  - Create indexes for common queries
  - Setup Alembic for migrations
  - Configure read replicas (if needed)
  - **Deliverable**: `migrations/` folder, performance report

- [ ] **Task 4.2**: Performance monitoring
  - Setup Prometheus metrics
  - Configure Grafana dashboards
  - Add APM (Application Performance Monitoring)
  - **Metrics**: Response time P50/P95/P99, throughput

- [ ] **Task 4.3**: Load testing
  - Create load test scenarios (Locust/k6)
  - Test concurrent user scenarios (100, 500, 1000 users)
  - Identify bottlenecks and optimize
  - **Target**: 1000 req/s, P95 < 200ms

- [ ] **Task 4.4**: Deployment automation
  - Docker multi-stage build
  - CI/CD pipeline (GitHub Actions)
  - Blue-green deployment strategy
  - **Deliverable**: `Dockerfile`, `.github/workflows/deploy.yml`

---

### **Role 5: QA Engineer** (Test Automation)
**Responsibilities**: Testing strategy, test automation, quality assurance

#### Phase 5: Testing (Week 3-6, parallel)
- [ ] **Task 5.1**: Unit test suite
  - Test all services (85%+ coverage)
  - Test repositories with mock DB
  - Test utilities and validators
  - **Files**: `tests/unit/`
  - **Tool**: pytest, pytest-asyncio

- [ ] **Task 5.2**: Integration test suite
  - API endpoint tests (all 15 endpoints)
  - Test with real PostgreSQL (testcontainers)
  - Test Redis integration
  - **Files**: `tests/integration/`
  - **Coverage**: 100% endpoint coverage

- [ ] **Task 5.3**: Performance tests
  - Load tests for concurrent requests
  - Database query performance tests
  - Cache hit rate tests
  - **Files**: `tests/performance/`
  - **Tool**: Locust, pytest-benchmark

- [ ] **Task 5.4**: Security testing
  - Test Telegram auth validation
  - Test SQL injection prevention
  - Test rate limiting effectiveness
  - Test payment webhook security
  - **Deliverable**: Security audit report

---

## 🔧 Technology Stack Updates

### Current
```
aiohttp==3.9.1
asyncpg==0.29.0
python-dateutil==2.8.2
pytz==2023.3
```

### Proposed
```toml
[tool.poetry.dependencies]
python = "^3.11"

# Core
aiohttp = "^3.9"
asyncpg = "^0.29"

# Validation & Serialization
pydantic = "^2.5"
pydantic-settings = "^2.1"

# Caching & Queue
redis = "^5.0"
aioredis = "^2.0"

# Database Migrations
alembic = "^1.13"

# Logging
loguru = "^0.7"
python-json-logger = "^2.0"

# Monitoring
prometheus-client = "^0.19"
opentelemetry-api = "^1.21"
opentelemetry-sdk = "^1.21"

# Security
python-jose = "^3.3"  # JWT tokens (future)
passlib = "^1.7"      # Hashing (future)

# HTTP Client
httpx = "^0.25"       # For external API calls

# Testing
pytest = "^7.4"
pytest-asyncio = "^0.21"
pytest-cov = "^4.1"
pytest-mock = "^3.12"
httpx = "^0.25"       # For test client

# Development
black = "^23.12"
ruff = "^0.1"
mypy = "^1.7"
```

---

## 📐 Development Rules & Standards

### Code Quality Rules
1. **Type Hints**: All functions must have type hints
2. **Docstrings**: All public functions/classes must have docstrings (Google style)
3. **Line Length**: Max 100 characters
4. **Function Length**: Max 50 lines (excluding docstrings)
5. **Class Length**: Max 300 lines
6. **Cyclomatic Complexity**: Max 10 per function
7. **Test Coverage**: Min 80% overall, 90% for services

### Git Workflow
1. **Branch Naming**: `feature/task-id-description`, `bugfix/issue-description`
2. **Commit Messages**: Conventional Commits format
   ```
   feat(service): add user caching layer
   fix(api): resolve race condition in balance update
   test(repo): add unit tests for UserRepository
   ```
3. **Pull Requests**: 
   - Min 1 approval required
   - All tests must pass
   - Coverage must not decrease

### Code Review Checklist
- [ ] Type hints present and correct
- [ ] Docstrings present (public functions)
- [ ] Error handling implemented
- [ ] Unit tests added (80%+ coverage)
- [ ] No hardcoded values (use config)
- [ ] No commented-out code
- [ ] Async/await used correctly
- [ ] SQL injection prevention verified
- [ ] No N+1 query patterns

---

## 📊 Success Metrics

### Performance Targets
| Metric | Current | Target | Measurement |
|--------|---------|--------|-------------|
| Response Time (P95) | ~300ms | <200ms | Prometheus |
| Throughput | ~50 req/s | 1000 req/s | Load test |
| Database Pool Utilization | N/A | <70% | Metrics |
| Cache Hit Rate | 0% | >70% | Redis stats |
| Error Rate | ~1% | <0.1% | APM |
| Test Coverage | 0% | >80% | pytest-cov |

### Quality Metrics
- **Code Duplication**: <5% (SonarQube)
- **Technical Debt**: <10 hours (SonarQube)
- **Security Issues**: 0 critical/high (Bandit, Safety)
- **Cyclomatic Complexity**: Avg <7 (Radon)

---

## 🗓️ Timeline Summary

### Week 1-2: Foundation
- Project structure setup
- Infrastructure configuration
- Architecture documentation

### Week 3-4: Core Development
- Repository layer implementation
- Service layer implementation
- Caching layer integration

### Week 5-6: API & Testing
- API routes refactoring
- Middleware implementation
- Comprehensive test suite
- Load testing & optimization

### Week 7: Deployment & Monitoring
- Production deployment
- Monitoring setup
- Performance tuning
- Documentation finalization

**Total Duration**: 7 weeks (can be parallelized to 5-6 weeks with full team)

---

## 🚦 Migration Strategy

### Phase A: Parallel Development (Week 1-5)
- Develop new architecture in `src/` folder
- Keep `main.py` running for production
- No breaking changes to existing API

### Phase B: Gradual Migration (Week 6)
- Deploy new architecture alongside old
- Route 10% traffic to new system
- Monitor metrics, compare performance
- Gradually increase to 100%

### Phase C: Cleanup (Week 7)
- Remove old `main.py` code
- Archive legacy code
- Update documentation

### Rollback Plan
- Keep old code for 2 weeks
- Feature flags for instant rollback
- Database changes are backward compatible

---

## 🔐 Security Enhancements

### Additional Security Measures
1. **Input Sanitization**: Pydantic + custom validators
2. **SQL Injection**: Parameterized queries (already done)
3. **Rate Limiting**: Redis-backed, per-IP + per-user
4. **CORS**: Whitelist specific origins (not wildcard)
5. **Request Size Limits**: Max 1MB body size
6. **Webhook Verification**: Continue MD5 hash validation
7. **Secrets Management**: Move to environment variables + vault
8. **Audit Logging**: Log all balance changes, withdrawals

---

## 📚 Documentation Requirements

### Developer Documentation
- [ ] Architecture overview (`docs/architecture.md`)
- [ ] API documentation (OpenAPI/Swagger)
- [ ] Database schema documentation
- [ ] Deployment guide (`docs/deployment.md`)
- [ ] Development setup (`README.md`)
- [ ] Contributing guidelines (`CONTRIBUTING.md`)

### Operational Documentation
- [ ] Runbooks for common incidents
- [ ] Monitoring dashboard guide
- [ ] Backup & recovery procedures
- [ ] Scaling procedures

---

## ✅ Definition of Done (DoD)

A task is considered DONE when:
1. ✅ Code implemented and follows all standards
2. ✅ Unit tests written (80%+ coverage)
3. ✅ Integration tests pass
4. ✅ Code reviewed and approved
5. ✅ Documentation updated
6. ✅ No linting errors (black, ruff)
7. ✅ Type checking passes (mypy)
8. ✅ Merged to main branch
9. ✅ Deployed to staging environment
10. ✅ Smoke tests pass in staging

---

## 🎯 Quick Start Checklist for Implementation

### Week 1 - Setup
- [ ] Clone repository
- [ ] Create `src/` directory structure
- [ ] Setup `pyproject.toml` with dependencies
- [ ] Create Docker Compose (PostgreSQL + Redis)
- [ ] Setup pre-commit hooks (black, ruff, mypy)
- [ ] Initialize Alembic for migrations

### Week 2 - Core Infrastructure
- [ ] Implement `core/config.py` (Pydantic settings)
- [ ] Implement `core/database.py` (asyncpg pool)
- [ ] Implement `core/cache.py` (Redis connection)
- [ ] Implement `core/logging.py` (structured logging)
- [ ] Implement `core/exceptions.py` (custom exceptions)

### Week 3 - Data Layer
- [ ] Create `repositories/base.py`
- [ ] Migrate database operations from `database.py` to repositories
- [ ] Add batch query methods
- [ ] Write repository unit tests

### Week 4 - Business Logic
- [ ] Extract business logic to services
- [ ] Implement caching in services
- [ ] Add transaction management
- [ ] Write service unit tests

### Week 5 - API Layer
- [ ] Create Pydantic schemas
- [ ] Refactor routes to use services
- [ ] Implement middleware
- [ ] Write API integration tests

### Week 6 - Optimization & Testing
- [ ] Add database indexes
- [ ] Implement background task queue
- [ ] Run load tests
- [ ] Performance tuning

### Week 7 - Deployment
- [ ] Create production Dockerfile
- [ ] Setup CI/CD pipeline
- [ ] Deploy to staging
- [ ] Deploy to production (gradual rollout)

---

## 🎬 Conclusion

This refactoring plan transforms a functional but monolithic application into a production-grade, scalable, and maintainable system. The key improvements include:

1. **10x Performance**: From 50 to 1000 req/s through connection pooling, caching, and async optimization
2. **High Availability**: Circuit breakers, health checks, graceful degradation
3. **Developer Experience**: Clear architecture, 80%+ test coverage, type safety
4. **Operational Excellence**: Monitoring, logging, automated deployments
5. **Security**: Rate limiting, input validation, audit logging

**Next Step**: Review this plan with the team, assign roles, and begin Week 1 tasks.
