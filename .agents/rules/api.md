---
trigger: model_decision
description: "Use when adding, modifying, or debugging FastAPI endpoints, Pydantic schemas, or WebSocket routes."
---

# Rule: API Routes & Schemas

## Router & Response Envelope
- All route modules are registered in `app/api/router.py` without a global `/api/v1` prefix (paths are mounted at root, e.g., `/validate`, `/userInfo/{user_id}`, `/my-predictions`, `/jobs/trigger-xsmb-check`, `/api/logs`).
- Standard endpoints return `APIResponse[T]` (`ok: bool`, `message: Optional[str]`, `data: Optional[T]`, `total: Optional[int]`).
- Exceptions to `APIResponse`:
  - `GET /health` → `{"ok": True, "status": "healthy"}`
  - `GET /postback` → raw `dict` returned by `PostbackService.process_postback`
  - `POST /jobs/trigger-xsmb-check` → plain `dict` (and raises `HTTPException` on failure)

## Endpoint Inventory & Auth Requirements
- **Public (no `require_auth`)**: `POST /validate`, `GET /total-predictions`, `GET /postback` (uses MD5 `secure_hash`), `POST /api/logs`, `GET /health`, `POST /jobs/trigger-xsmb-check`.
- **Protected (`require_auth`)**: All `/userInfo/*`, `/check-membership/*`, `/bank-account/*`, `/balance/*`, `/coins/*`, `/language/*`, `/withdraw-history/*`, `/withdraw-request`, `/invites/*`, `/my-predictions*`, and legacy `/prediction*` endpoints.
- **Disabled/Removed**: Hourly tournament endpoints (`/tournaments/current`, `/tournaments/my-history`, `/ws/tournaments`, `/tournaments/ws/tournaments`, `POST /jobs/trigger-tournament-process`) and ticket endpoints (`POST /my-predictions/ticket`, `POST /ticket/add/{user_id}`, `PUT /ticket/{user_id}`) are disabled/unregistered.

## Prediction Endpoints: Current vs Legacy
- **Current system (`predictions` table, daily XSMB only)**:
  - `GET /my-predictions?using_ticket=false` and `GET /my-predictions/result?using_ticket=false`
  - `POST /my-predictions` (daily XSMB free prediction, `using_ticket=False`, `tournament_id=None`; closed `18:00`–`18:59` VN time)
  - `DELETE /my-predictions/{prediction_id}` (closed `18:00`–`18:59` VN time)
  - `GET /total-predictions` (returns `total`, `total_free`, `total_ticket: 0`)
  - User-facing prediction titles, subtitles, validation errors, and response messages are in **Vietnamese**.
- **Legacy system (`minigame` table)**:
  - `POST /prediction`, `POST /prediction-loto`, `GET /prediction/{user_id}`, `GET /prediction/today/{user_id}`.
  - Keep intact for backwards compatibility unless explicitly asked to deprecate.

## Schema Conventions (`app/schemas/`)
- Use Pydantic v2 (`field_validator`, `Field(...)`).
- Note camelCase field names on certain existing contracts (e.g., `InitDataRequest.initData`, `BankAccount.bankName`/`accountName`/`accountNumber`, `WithdrawRequest.userId`, `PredictionRequest.userId`/`guessNumber`) — preserve these exact field names to avoid breaking clients.
