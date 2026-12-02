---
trigger: model_decision
description: "Use when adding, modifying, or debugging FastAPI endpoints, Pydantic schemas, or WebSocket routes."
---

# Rule: API Routes & Schemas

## Router & Response Envelope
- All route modules are registered in `app/api/router.py` without a global `/api/v1` prefix (paths are mounted at root, e.g., `/validate`, `/userInfo/{user_id}`, `/my-predictions`, `/tournaments/current`, `/jobs/trigger-xsmb-check`, `/api/logs`).
- Standard endpoints return `APIResponse[T]` (`ok: bool`, `message: Optional[str]`, `data: Optional[T]`, `total: Optional[int]`).
- Exceptions to `APIResponse`:
  - `GET /health` → `{"ok": True, "status": "healthy"}`
  - `GET /postback` → raw `dict` returned by `PostbackService.process_postback`
  - `POST /jobs/trigger-xsmb-check` and `POST /jobs/trigger-tournament-process` → plain `dict` (and raise `HTTPException` on failure)

## Endpoint Inventory & Auth Requirements
- **Public (no `require_auth`)**: `POST /validate`, `GET /total-predictions`, `GET /postback` (uses MD5 `secure_hash`), `POST /api/logs`, `GET /health`, `POST /jobs/*`, WebSockets (`/ws/tournaments`, `/tournaments/ws/tournaments`).
- **Protected (`require_auth`)**: All `/userInfo/*`, `/check-membership/*`, `/bank-account/*`, `/balance/*`, `/coins/*`, `/language/*`, `/ticket/*`, `/withdraw-history/*`, `/withdraw-request`, `/invites/*`, `/my-predictions*`, `/tournaments/current`, `/tournaments/my-history`, and legacy `/prediction*` endpoints.

## Prediction Endpoints: Current vs Legacy
- **Current system (`predictions` & `tournaments` tables)**:
  - `GET /my-predictions?using_ticket=...` and `GET /my-predictions/result?using_ticket=...`
  - `POST /my-predictions` (free hourly tournament, `using_ticket=False`)
  - `POST /my-predictions/ticket` (daily XSMB, deducts 1 ticket, `using_ticket=True`)
  - `DELETE /my-predictions/{prediction_id}`
  - `GET /total-predictions`
- **Legacy system (`minigame` table)**:
  - `POST /prediction`, `POST /prediction-loto`, `GET /prediction/{user_id}`, `GET /prediction/today/{user_id}`.
  - Keep intact for backwards compatibility unless explicitly asked to deprecate.

## Schema Conventions (`app/schemas/`)
- Use Pydantic v2 (`field_validator`, `Field(...)`).
- Note camelCase field names on certain existing contracts (e.g., `InitDataRequest.initData`, `BankAccount.bankName`/`accountName`/`accountNumber`, `WithdrawRequest.userId`, `PredictionRequest.userId`/`guessNumber`) — preserve these exact field names to avoid breaking clients.
