---
trigger: model_decision
description: "Use when modifying Telegram Bot API notifications, channel alerts, or WebSocket/Redis Pub/Sub real-time broadcasts."
---

# Rule: Notifications & Real-Time Updates

## Telegram Bot API (`app/services/telegram_service.py`)
- `TelegramService` is shared as a singleton via `app/dependencies.py` (`get_telegram_service`).
- Uses `asyncio.Semaphore(settings.telegram_rate_limit)` (default `25`) and a `0.04s` `asyncio.sleep` in `finally` to respect Telegram Bot API rate limits.
- `send_message` catches exceptions, prints the error, and returns `bool` (`False` on failure) rather than raising, so notification failures do not abort reward/job loops.
- Language selection: Checks `user["language"]` (`"vi"` vs non-`"vi"`) in `LotteryService`, `TournamentService`, and `PredictionService._process_invite_reward`.
- Admin/channel alerts:
  - `UserService.update_balance` notifies `settings.channel_id` when `amount > 5000`.
  - `PostbackService._handle_new_transaction` notifies `settings.channel_id` when `amount_local > 10000`.
  - `LotteryService._award_user` notifies `settings.channel_id` when `amount > 10000`, and `process_daily_results` sends a daily summary to `settings.channel_id`.

## WebSockets & Redis Pub/Sub (`app/core/websocket.py`)
- `ws_manager` (`ConnectionManager`) manages active `WebSocket` connections for `/ws/tournaments` and `/tournaments/ws/tournaments`.
- On app startup, `ws_manager.start_pubsub_listener()` subscribes to Redis channel `"tournament_updates"`.
- Services publish JSON events to `"tournament_updates"` rather than calling `ws_manager.broadcast()` directly:
  - `TournamentService`: `{"type": "tournament_closed", ...}`
  - `LotteryService`: `{"type": "daily_results_processed", ...}`
  - `WithdrawalService`: `{"type": "withdrawal_created", ...}`
  - `PostbackService`: `{"type": "balance_update", ...}`
