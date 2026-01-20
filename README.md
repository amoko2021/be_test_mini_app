# Telegram Mini App Backend API

FastAPI-based backend for a Telegram Mini App featuring user authentication, bank account management, withdrawal processing, prediction games, and an invite/referral system.

## Features

- **User Authentication**: Telegram WebApp initData validation
- **Bank Management**: Account information and balance tracking
- **Withdrawals**: Request processing and history tracking
- **Predictions/Minigame**: XSMB lottery predictions and loto game
- **Invite System**: Referral tracking with reward distribution
- **Surveys**: Postback handling with transaction tracking
- **Logging**: Client-side log aggregation

## Tech Stack

- **Python**: 3.11+
- **Framework**: FastAPI 0.109+
- **Database**: PostgreSQL with asyncpg
- **Validation**: Pydantic v2
- **Server**: Uvicorn
- **Testing**: pytest, pytest-asyncio, pytest-cov
- **Linting**: ruff

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd be_test_mini_app

# Install dependencies
pip install -r requirements.txt
```

## Configuration

Create a `.env` file in the project root:

```bash
# Required
BOT_TOKEN=<telegram_bot_token>
DATABASE_URL=postgresql+asyncpg://user:password@host:port/dbname

# Optional
SUB_CHANNEL_ID=-1001783558982  # Default channel ID
DEBUG=True                    # Enable Swagger docs and auto-reload
HOST=0.0.0.0                  # Default host
PORT=8000                     # Default port
```

## Running the Server

```bash
# Development (with auto-reload)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Production
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4

# Or use the module directly
python -m app.main
```

API documentation available at `http://localhost:8000/docs` (when `DEBUG=True`)

## API Endpoints

### Authentication

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| POST | /validate | Validate Telegram initData | No |

### Users

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | /bank-account/{userId} | Get bank account info | Yes |
| PUT | /bank-account/{userId} | Update bank account | Yes |
| GET | /userInfo/{userId} | Get user info | Yes |
| PUT | /balance/{userId} | Update user balance | Yes |

### Withdrawals

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | /withdraw-history/{userId} | Get withdrawal history | Yes |
| POST | /withdraw-request | Create withdrawal request | Yes |

### Predictions

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| POST | /prediction | Create prediction | Yes |
| POST | /prediction-loto | Create loto prediction | Yes |
| GET | /prediction/{userId} | Get user predictions | Yes |
| GET | /prediction/today/{userId} | Get today's prediction | Yes |
| GET | /total-predictions | Get total predictions today | No |

### Invites

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | /invites/{userId} | Get user invites | Yes |

### Other

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| POST | /api/logs | Receive client logs | No |
| GET | /postback | Handle survey postback | No |
| GET | /health | Health check | No |

## Authentication

Protected endpoints require a Telegram initData token in the `Authorization` header:

```
Authorization: tma <initData>
```

## Testing

```bash
# Run all tests
pytest app/tests/ -v

# Run specific test file
pytest app/tests/test_auth.py -v

# Run single test
pytest app/tests/test_auth.py::test_validate_success -v

# With coverage
pytest app/tests/ --cov=app

# Shorter traceback
pytest app/tests/ -v --tb=short
```

## Linting

```bash
# Check code
ruff check app/

# Format code
ruff format app/

# Check specific file
ruff check app/api/users.py
```

## Project Structure

```
app/
├── main.py              # FastAPI application entry point
├── config.py            # Pydantic Settings configuration
├── dependencies.py      # Dependency injection providers
├── api/                 # Route handlers
│   ├── router.py        # Main router
│   ├── auth.py          # Authentication
│   ├── users.py         # User endpoints
│   ├── withdrawals.py   # Withdrawal endpoints
│   ├── predictions.py   # Prediction endpoints
│   ├── invites.py       # Invite endpoints
│   ├── postback.py      # Postback handling
│   └── logs.py          # Log aggregation
├── schemas/             # Pydantic models
├── services/            # Business logic
├── repositories/        # Data access layer
├── core/                # Core infrastructure
└── tests/               # Test suite
```

## Architecture

The project follows **Clean Architecture** with three layers:

- **API Layer**: Route handlers handle HTTP requests/responses
- **Service Layer**: Business logic and orchestration
- **Repository Layer**: Database operations and data access

## Database Schema

Key tables: `users`, `invites`, `verify`, `minigame`, `withdraw_requests`, `transactions`, `logs`, `user_activity`, `xsmb_result`

## Performance Analysis

### Current Performance Characteristics

The application is designed with performance optimization in mind:

| Aspect | Implementation | Benefit |
|--------|---------------|---------|
| **Async I/O** | asyncpg, FastAPI async handlers | Handles concurrent requests efficiently |
| **Connection Pooling** | Database connection pool | Reduces connection overhead |
| **Parameterized Queries** | Prepared statements | Prevents SQL injection, improves caching |
| **Clean Architecture** | Separation of concerns | Easier optimization and maintenance |

### Scalability Considerations

#### Horizontal Scaling
```bash
# Multiple workers for production
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

- Each worker handles requests independently
- Shared database pool with configured limits
- Stateless design enables easy scaling

#### Database Optimization
- **Indexes**: Ensure proper indexing on frequently queried columns
- **Connection Pool**: Configure `min_size` and `max_size` in connection pool
- **Query Optimization**: Use `EXPLAIN ANALYZE` for slow queries
- **Read Replicas**: Offload read-heavy operations to replicas

### Load Handling

| Load Scenario | Expected Performance | Notes |
|---------------|---------------------|-------|
| **Light Load** (1-10 RPS) | < 10ms response time | Single worker sufficient |
| **Medium Load** (10-100 RPS) | 10-50ms response time | 2-4 workers recommended |
| **Heavy Load** (100-500 RPS) | 50-200ms response time | Scale workers + optimize DB |
| **Peak Load** (500+ RPS) | Requires load balancing | Add Nginx/HAProxy + scaling |

### Optimization Opportunities

1. **Caching**
   - Add Redis for session and data caching
   - Cache frequently accessed user data
   - Implement cache invalidation strategies

2. **Database Optimization**
   ```python
   # Add indexes for common queries
   CREATE INDEX idx_users_telegram_id ON users(telegram_id);
   CREATE INDEX idx_withdrawals_user_id ON withdraw_requests(user_id);
   CREATE INDEX idx_transactions_user_id ON transactions(user_id);
   ```

3. **Connection Pool Configuration**
   ```python
   # Adjust pool size based on load
   min_size=10,    # Minimum connections
   max_size=50,    # Maximum connections
   ```

4. **API Response Optimization**
   - Implement pagination for list endpoints
   - Add compression middleware for large responses
   - Select only required fields in queries

5. **Background Tasks**
   - Offload heavy processing to background workers
   - Use Celery or FastAPI BackgroundTasks for async jobs
   - Queue logs instead of immediate processing

### Monitoring & Profiling

```bash
# Install monitoring tools
pip install prometheus-fastapi-instrumentator

# Profile slow endpoints
python -m cProfile -o profile.stats -m app.main
```

Key metrics to monitor:
- Request rate and response times
- Database connection pool usage
- Error rates and types
- Memory and CPU usage
- Database query performance

### Performance Testing

```bash
# Install Locust for load testing
pip install locust

# Create load test (example)
# Run test
locust -f locustfile.py --host http://localhost:8000
```

Recommended test scenarios:
- `/validate` - Simulate user login
- `/userInfo/{userId}` - Fetch user data
- `/prediction` - Create predictions
- `/withdraw-request` - Process withdrawals

### Production Deployment Checklist

- [ ] Set appropriate worker count based on CPU cores
- [ ] Configure database pool limits
- [ ] Enable compression middleware
- [ ] Set up monitoring (Prometheus/Grafana)
- [ ] Configure log aggregation
- [ ] Enable rate limiting
- [ ] Set up CDN for static assets
- [ ] Configure backup strategy
- [ ] Implement health checks
- [ ] Set up auto-scaling policies
