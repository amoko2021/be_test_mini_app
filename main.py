import hmac
import hashlib
import time
import json
import os
from urllib.parse import parse_qs
from aiohttp import web

BOT_TOKEN = os.getenv("BOT_TOKEN")


def validate_init_data(init_data: str, bot_token: str, max_age=86400):
    data = parse_qs(init_data)

    if "hash" not in data:
        raise ValueError("Missing hash")

    received_hash = data.pop("hash")[0]

    data_check_string = "\n".join(
        f"{k}={v[0]}" for k, v in sorted(data.items())
    )

    secret_key = hmac.new(
        b"WebAppData",
        bot_token.encode(),
        hashlib.sha256
    ).digest()

    calculated_hash = hmac.new(
        secret_key,
        data_check_string.encode(),
        hashlib.sha256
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
        return web.json_response(
            {"ok": False, "error": str(e)},
            status=400
        )


def create_app():
    app = web.Application(middlewares=[cors_middleware])
    app.router.add_route("POST", "/validate", validate)
    app.router.add_route("OPTIONS", "/validate", lambda r: web.Response())
    return app


if __name__ == "__main__":
    web.run_app(create_app(), port=8000)
