import hmac
import hashlib
import time
import json
import os
from urllib.parse import parse_qs
from aiohttp import web
from database import db

BOT_TOKEN = os.getenv("BOT_TOKEN")


def validate_init_data(init_data: str, bot_token: str, max_age=86400):
    data = parse_qs(init_data)

    if "hash" not in data:
        raise ValueError("Missing hash")

    received_hash = data.pop("hash")[0]

    data_check_string = "\n".join(f"{k}={v[0]}" for k, v in sorted(data.items()))

    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()

    calculated_hash = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()

    if calculated_hash != received_hash:
        raise ValueError("Invalid hash")

    auth_date = int(data.get("auth_date", [0])[0])
    if time.time() - auth_date > max_age:
        raise ValueError("Data expired")

    parsed = {}
    for k, v in data.items():
        try:
            parsed[k] = json.loads(v[0])
        except Exception:
            parsed[k] = v[0]

    return parsed


def parse_bank_info(wallet_data: str):
    """
    Parse bank info from wallet string format: "DUONG VAN DOAN - 0385901122 - VPBANK"
    Returns dict with bankName, accountName, accountNumber
    """
    if not wallet_data or wallet_data.strip() == "":
        return None

    parts = [p.strip() for p in wallet_data.split("-")]

    if len(parts) != 3:
        return None

    return {"accountName": parts[0], "accountNumber": parts[1], "bankName": parts[2]}


# 🔥 CORS middleware
@web.middleware
async def cors_middleware(request, handler):
    if request.method == "OPTIONS":
        return web.Response(
            status=200,
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type",
            },
        )

    response = await handler(request)
    response.headers["Access-Control-Allow-Origin"] = "*"
    return response


async def validate(request):
    try:
        body = await request.json()
        init_data = body.get("initData")

        if not init_data:
            raise ValueError("initData is required")

        parsed = validate_init_data(init_data, BOT_TOKEN)

        return web.json_response({"ok": True, "data": parsed})

    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=400)


async def get_bank_account(request):
    """
    GET /bank-account/{userId}
    Returns bank account information from user's wallet data
    """
    try:
        user_id = int(request.match_info["userId"])

        # Get user data from database
        user_data = await db.get_user_data(user_id)

        if not user_data:
            return web.json_response(
                {"ok": False, "error": "User not found"}, status=404
            )

        # Parse bank info from wallet field
        bank_info = parse_bank_info(user_data.get("wallet", ""))

        if not bank_info:
            return web.json_response(
                {"ok": False, "error": "No bank account information available"},
                status=404,
            )

        return web.json_response({"ok": True, "data": bank_info})

    except ValueError:
        return web.json_response({"ok": False, "error": "Invalid user ID"}, status=400)
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)


def create_app():
    app = web.Application(middlewares=[cors_middleware])
    app.router.add_route("POST", "/validate", validate)
    app.router.add_route("OPTIONS", "/validate", lambda r: web.Response())
    app.router.add_route("GET", "/bank-account/{userId}", get_bank_account)
    return app


async def init_app():
    """Initialize database connection before starting the app"""
    await db.init()


if __name__ == "__main__":
    app = create_app()
    app.on_startup.append(lambda app: init_app())
    web.run_app(app, port=8000)
