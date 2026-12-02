---
trigger: model_decision
description: "Use when working on authentication, Telegram initData validation, postback hash verification, distributed locks, or configuration secrets."
---

# Rule: Security, Auth & Concurrency Locks

## Telegram WebApp Authentication (`app/core/security.py`, `app/services/auth_service.py`)
- Protected endpoints use `require_auth` (`AuthDep`), expecting header: `Authorization: tma <initData>`.
- `AuthService.validate_init_data` verifies:
  1. `BOT_TOKEN` is configured.
  2. `hash` is present in query string.
  3. HMAC-SHA256 using `secret_key = hmac("WebAppData", bot_token)` over sorted `k=v` lines matches `hash`.
  4. `auth_date` age does not exceed `settings.init_data_max_age` (default `86400` seconds).
- `extract_user_id` reads `parsed_data["user"]["id"]`.
- **Known gap**: Several endpoints (`GET /userInfo/{user_id}`, `PUT /balance/{user_id}`, `POST /withdraw-request`, etc.) accept `user_id` in path/body while only checking `require_auth` without verifying `auth.user_id == user_id`. Be aware of this before assuming path/body `user_id` is enforced against the token.

## Survey Postback Verification (`app/services/postback_service.py`)
- `GET /postback` validates `secure_hash` using MD5: `md5(f"{trans_id}-{settings.app_secure_hash}")`.
- Note: `app/config.py` currently has a hardcoded fallback for `app_secure_hash`; always override via environment variables in production.

## Redis Distributed Locks
Critical concurrent operations acquire non-blocking or timed Redis locks via `get_redis()`:
- `WithdrawalService`: `withdrawal_lock:{user_id}` (timeout 30s) — serializes balance deduction per user.
- `PostbackService`: `postback_lock:{trans_id}` (timeout 60s, non-blocking) — ensures idempotent transaction processing.
- `TournamentService`: `tournament_processing_lock` (timeout 300s, non-blocking) — prevents duplicate hourly tournament settlement.
- `LotteryService`: `xsmb_processing_lock` (timeout 600s, non-blocking) — prevents duplicate daily XSMB settlement.

Preserve these locks when modifying any of those flows.
