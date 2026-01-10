import hmac
import hashlib
import time
import json
import os
import zlib
from urllib.parse import parse_qs
from aiohttp import web
import aiohttp
from database import db
from cache import cache
from rate_limiter import rate_limit_middleware
from datetime import datetime
import pytz
import asyncio

# App secure hash for postback validation
APP_SECURE_HASH = "7kvhJ8lE03UyvH9vvXiG2k90em4UcPrB"


BOT_TOKEN = os.getenv("BOT_TOKEN")
SEND_SEM = asyncio.Semaphore(25)  # rate-limit Telegram
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
SUB_CHANNEL_ID = int(os.getenv("SUB_CHANNEL_ID", "-1001783558982"))


def validate_init_data(init_data: str, bot_token: str, max_age=86400):
    # Debug: Check BOT_TOKEN
    if not bot_token:
        # print("❌ ERROR: BOT_TOKEN is not configured!")
        raise ValueError("BOT_TOKEN not configured")

    # print(f"🔍 Validating init_data (length: {len(init_data)})")

    data = parse_qs(init_data)

    if "hash" not in data:
        # print("❌ ERROR: Missing hash in init_data")
        raise ValueError("Missing hash")

    received_hash = data.pop("hash")[0]

    # Debug: Log fields present in data
    # print(f"📋 Fields in init_data: {sorted(data.keys())}")

    data_check_string = "\n".join(f"{k}={v[0]}" for k, v in sorted(data.items()))

    # Debug: Log data_check_string info
    # print(f"📝 Data check string length: {len(data_check_string)}")
    # print(f"📝 Data check string preview: {data_check_string[:100]}...")

    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()

    calculated_hash = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()

    # Debug: Compare hashes
    # print(f"🔐 Received hash:   {received_hash}")
    # print(f"🔐 Calculated hash: {calculated_hash}")

    if calculated_hash != received_hash:
        # print("❌ HASH MISMATCH!")
        raise ValueError("Invalid hash")

    # print("✅ Hash validation passed")

    auth_date = int(data.get("auth_date", [0])[0])
    current_time = time.time()
    age = current_time - auth_date

    # print(f"⏰ Auth date: {auth_date}, Current: {int(current_time)}, Age: {int(age)}s")

    if age > max_age:
        # print(f"❌ Data expired! Age: {int(age)}s > Max: {max_age}s")
        raise ValueError("Data expired")

    if auth_date > current_time + 60:
        print(
            f"⚠️  Warning: auth_date is in the future (clock skew: {int(auth_date - current_time)}s)"
        )

    parsed = {}
    for k, v in data.items():
        try:
            parsed[k] = json.loads(v[0])
        except Exception:
            parsed[k] = v[0]

    # print("✅ Init data validation successful")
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


def require_auth(handler):
    """
    Decorator to require Telegram Web App authentication
    Expects 'initData' in request headers or body
    """

    async def wrapper(request):
        try:
            # Try to get initData from Authorization header first
            auth_header = request.headers.get("Authorization", "")
            init_data = None

            if auth_header.startswith("tma "):
                init_data = auth_header[4:]  # Remove "tma " prefix
            else:
                # Fallback to body for POST/PUT requests
                if request.method in ["POST", "PUT"]:
                    body = await request.json()
                    init_data = body.get("initData")

            if not init_data:
                return web.json_response(
                    {"ok": False, "error": "Authentication required. Missing initData"},
                    status=401,
                )

            # Validate initData
            try:
                parsed_data = validate_init_data(init_data, BOT_TOKEN)
                # Store validated user data in request for use in handler
                request["user_data"] = parsed_data
                request["user_id"] = parsed_data.get("user", {}).get("id")
            except ValueError as e:
                return web.json_response(
                    {"ok": False, "error": f"Invalid authentication: {str(e)}"},
                    status=401,
                )

            return await handler(request)

        except Exception as e:
            return web.json_response(
                {"ok": False, "error": f"Authentication error: {str(e)}"}, status=401
            )

    return wrapper


# 🔥 Compression middleware
@web.middleware
async def compression_middleware(request, handler):
    """
    Compress response with gzip if client supports it
    Handles edge cases like OPTIONS, empty responses, etc.
    """
    response = await handler(request)

    # Skip compression for:
    # - Non-200 status codes that might not have body
    # - OPTIONS requests
    # - Responses that are already compressed
    # - Small responses (< 1KB)
    if (
        request.method == "OPTIONS"
        or response.status in [204, 304]
        or "Content-Encoding" in response.headers
        or not isinstance(response, web.Response)
    ):
        return response

    # Check if client accepts gzip
    accept_encoding = request.headers.get("Accept-Encoding", "")
    if "gzip" not in accept_encoding.lower():
        return response

    # Only compress text-based content
    content_type = response.content_type
    if not any(
        ct in content_type
        for ct in ["text/", "application/json", "application/javascript"]
    ):
        return response

    # Get response body
    if hasattr(response, "body") and response.body:
        body = response.body

        # Only compress if body is larger than 1KB
        if len(body) < 1024:
            return response

        # Compress the body
        compressed_body = zlib.compress(body, level=6)

        # Only use compressed version if it's actually smaller
        if len(compressed_body) < len(body):
            response.body = compressed_body
            response.headers["Content-Encoding"] = "gzip"
            response.headers["Content-Length"] = str(len(compressed_body))

    return response


# 🔥 CORS middleware
@web.middleware
async def cors_middleware(request, handler):
    if request.method == "OPTIONS":
        return web.Response(
            status=200,
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, POST, PUT, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type, Authorization",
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


@require_auth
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


@require_auth
async def get_user_info(request):
    """
    GET /userInfo/{userId}
    Returns all user information from users table
    """
    try:
        user_id = int(request.match_info["userId"])

        # Get user data from database
        user_data = await db.get_user_data(user_id)

        if not user_data:
            return web.json_response(
                {"ok": False, "error": "User not found"}, status=404
            )

        return web.json_response({"ok": True, "data": user_data})

    except ValueError:
        return web.json_response({"ok": False, "error": "Invalid user ID"}, status=400)
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)


@require_auth
async def update_bank_account(request):
    """
    PUT /bank-account/{userId}
    Update user's bank account information
    Request body: {bankName, accountName, accountNumber}
    """
    try:
        user_id = int(request.match_info["userId"])
        body = await request.json()

        # Validate required fields
        bank_name = body.get("bankName", "").strip()
        account_name = body.get("accountName", "").strip()
        account_number = body.get("accountNumber", "").strip()

        if not bank_name or not account_name or not account_number:
            return web.json_response(
                {
                    "ok": False,
                    "error": "bankName, accountName, and accountNumber are required",
                },
                status=400,
            )

        # Format wallet data: "accountName - accountNumber - bankName"
        wallet_data = f"{account_name} - {account_number} - {bank_name}"

        # Update wallet in database
        await db.update_wallet(user_id, wallet_data)

        return web.json_response(
            {
                "ok": True,
                "message": "Bank account updated successfully",
                "data": {
                    "accountName": account_name,
                    "accountNumber": account_number,
                    "bankName": bank_name,
                },
            }
        )

    except ValueError:
        return web.json_response({"ok": False, "error": "Invalid user ID"}, status=400)
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)


@require_auth
async def update_balance(request):
    """
    PUT /balance/{userId}
    Update user's balance
    Request body: {amount}
    """
    try:
        user_id = int(request.match_info["userId"])
        body = await request.json()

        # Validate amount
        amount = body.get("amount")

        if amount is None:
            return web.json_response(
                {"ok": False, "error": "amount is required"}, status=400
            )

        try:
            amount = float(amount)
        except (ValueError, TypeError):
            return web.json_response(
                {"ok": False, "error": "amount must be a valid number"}, status=400
            )

        # Add balance to user (creates user if not exists)
        await db.add_balance(user_id, amount)
        if amount > 5000:
            async with aiohttp.ClientSession() as session:
                await send_telegram_message(
                    session,
                    SUB_CHANNEL_ID,
                    f"🎉 User {user_id} vừa nhận được {amount} khi tham gia làm nhiệm vụ tại bot @ket_qua_xsmb_bot.",
                )

        # Get updated user data
        user_data = await db.get_user_data(user_id)

        return web.json_response(
            {
                "ok": True,
                "message": "Balance updated successfully",
                "data": {
                    "user_id": user_id,
                    "balance": user_data["balance"] if user_data else amount,
                },
            }
        )

    except ValueError:
        return web.json_response({"ok": False, "error": "Invalid user ID"}, status=400)
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)


@require_auth
async def get_withdraw_history(request):
    """
    GET /withdraw-history/{userId}
    Returns withdrawal history for a user
    """
    try:
        user_id = int(request.match_info["userId"])

        # Get withdraw history from database
        history = await db.get_withdraw_history(user_id)

        return web.json_response({"ok": True, "data": history, "total": len(history)})

    except ValueError:
        return web.json_response({"ok": False, "error": "Invalid user ID"}, status=400)
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)


@require_auth
async def create_withdraw_request(request):
    """
    POST /withdraw-request
    Create a new withdrawal request
    Request body: {userId, amount, bankAccount: {accountName, accountNumber, bankName}}
    """
    try:
        body = await request.json()

        user_id = body.get("userId")
        amount = body.get("amount")
        bank_account = body.get("bank_account")

        # Validate required fields
        if user_id is None:
            return web.json_response(
                {"ok": False, "error": "userId is required"}, status=400
            )

        if amount is None:
            return web.json_response(
                {"ok": False, "error": "amount is required"}, status=400
            )

        # Validate types
        try:
            user_id = int(user_id)
            amount = float(amount)
        except (ValueError, TypeError):
            return web.json_response(
                {"ok": False, "error": "Invalid userId or amount format"}, status=400
            )

        # Validate amount
        if amount <= 0:
            return web.json_response(
                {"ok": False, "error": "Amount must be greater than 0"}, status=400
            )

        # Parse bank account information
        bank_info = None
        if bank_account:
            account_name = bank_account.get("accountName", "").strip()
            account_number = bank_account.get("accountNumber", "").strip()
            bank_name = bank_account.get("bankName", "").strip()

            if account_name and account_number and bank_name:
                bank_info = f"{account_name} - {account_number} - {bank_name}"

        # Create withdraw request
        result = await db.create_withdraw_request(user_id, amount, bank_info)

        if not result["success"]:
            return web.json_response(
                {"ok": False, "error": result["error"], "details": result}, status=400
            )

        return web.json_response(
            {
                "ok": True,
                "message": "Withdrawal request created successfully",
                "data": {
                    "request_id": result["request_id"],
                    "amount": result["amount"],
                    "new_balance": result["new_balance"],
                },
            }
        )

    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)


async def send_telegram_message(
    session: aiohttp.ClientSession,
    chat_id: int,
    text: str,
    with_keyboard: bool = False,
    with_inline_webapp: bool = False,
):
    async with SEND_SEM:
        try:
            payload = {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
            }

            if with_keyboard:
                payload["reply_markup"] = {
                    "keyboard": [
                        ["Tài khoản"],
                        ["🎯 Xổ số hôm nay", "🎁Dự đoán XSMB"],
                        ["Mời bạn bè nhận thưởng"],
                    ],
                    "resize_keyboard": True,
                }
            if with_inline_webapp:
                payload["reply_markup"] = {
                    "inline_keyboard": [
                        [
                            {
                                "text": "Tham gia",
                                "web_app": {
                                    "url": "https://tele-web-app-production-81db.up.railway.app"
                                },
                            }
                        ]
                    ]
                }

            async with session.post(
                f"{TELEGRAM_API}/sendMessage",
                json=payload,
                timeout=10,
            ) as resp:
                response_data = await resp.json()

        except Exception as e:
            print(f"Error sending Telegram message: {e}")

        await asyncio.sleep(0.04)  # chống 429


@require_auth
async def create_prediction(request):
    """
    POST /prediction
    Create a new prediction for guess_number (số đề)
    Request body: {userId, guessNumber}
    """
    try:
        body = await request.json()

        user_id = body.get("userId")
        guess_number = body.get("guessNumber")

        # Validate required fields
        if user_id is None:
            return web.json_response(
                {"ok": False, "error": "userId is required"}, status=400
            )

        if guess_number is None:
            return web.json_response(
                {"ok": False, "error": "guessNumber is required"}, status=400
            )

        # Validate types
        try:
            user_id = int(user_id)
            guess_number = str(guess_number).strip()
        except (ValueError, TypeError):
            return web.json_response(
                {"ok": False, "error": "Invalid userId or guessNumber format"},
                status=400,
            )

        # Validate guess_number format (must be 2 digits: 00-99)
        if not guess_number.isdigit() or len(guess_number) != 2:
            return web.json_response(
                {"ok": False, "error": "guessNumber must be a 2-digit number (00-99)"},
                status=400,
            )

        # Check if user already guessed today
        existing_guess = await db.get_today_guess(user_id)
        if existing_guess and existing_guess["guess_number"]:
            return web.json_response(
                {
                    "ok": False,
                    "error": "You have already made a prediction today",
                    "existing_guess": existing_guess["guess_number"],
                },
                status=400,
            )

        # Get current time in Asia/Ho_Chi_Minh timezone
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        current_time = datetime.now(tz)

        # Insert prediction
        await db.insert_minigame(user_id, guess_number, current_time)

        invite = await db.get_invite(user_id)

        if invite and not invite["rewarded"]:
            inviter_id = invite["inviter_user_id"]

            if inviter_id != user_id:
                await db.add_balance(inviter_id, 1000)
                await db.mark_invite_rewarded(user_id)
                async with aiohttp.ClientSession() as session:
                    await send_telegram_message(
                        session,
                        inviter_id,
                        f"🎉 Bạn vừa nhận được <b>1,000 VNĐ</b> từ việc mời bạn bè tham gia bot và xác thực thành công!",
                    )
        return web.json_response(
            {
                "ok": True,
                "message": "Prediction created successfully",
                "data": {
                    "user_id": user_id,
                    "guess_number": guess_number,
                    "time_guess": current_time.strftime("%Y-%m-%d %H:%M:%S"),
                },
            }
        )

    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)


@require_auth
async def create_prediction_loto(request):
    """
    POST /prediction-loto
    Create a new prediction for guess_number_loto (số lô tô)
    Request body: {userId, guessNumber}
    """
    try:
        body = await request.json()

        user_id = body.get("userId")
        guess_number = body.get("guessNumber")

        # Validate required fields
        if user_id is None:
            return web.json_response(
                {"ok": False, "error": "userId is required"}, status=400
            )

        if guess_number is None:
            return web.json_response(
                {"ok": False, "error": "guessNumber is required"}, status=400
            )

        # Validate types
        try:
            user_id = int(user_id)
            guess_number = str(guess_number).strip()
        except (ValueError, TypeError):
            return web.json_response(
                {"ok": False, "error": "Invalid userId or guessNumber format"},
                status=400,
            )

        # Validate guess_number format (must be 2 digits: 00-99)
        if not guess_number.isdigit() or len(guess_number) != 2:
            return web.json_response(
                {"ok": False, "error": "guessNumber must be a 2-digit number (00-99)"},
                status=400,
            )

        # Get current time in Asia/Ho_Chi_Minh timezone
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        current_time = datetime.now(tz)

        # Update or insert prediction
        result = await db.update_guess_number_loto(user_id, guess_number, current_time)

        if not result["success"]:
            return web.json_response(
                {"ok": False, "error": result["message"]}, status=400
            )

        return web.json_response(
            {
                "ok": True,
                "message": result["message"],
                "data": {
                    "user_id": user_id,
                    "guess_number_loto": guess_number,
                    "time_guess": current_time.strftime("%Y-%m-%d %H:%M:%S"),
                },
            }
        )

    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)


@require_auth
async def get_prediction(request):
    """
    GET /prediction/{userId}
    Get today's predictions for a user (both guess_number and guess_number_loto)
    """
    try:
        user_id = int(request.match_info["userId"])

        # Get today's guess
        guess = await db.get_today_guess(user_id)

        if not guess:
            return web.json_response(
                {"ok": False, "error": "No prediction found for today"}, status=404
            )

        return web.json_response(
            {
                "ok": True,
                "data": {
                    "guess_number": guess["guess_number"],
                    "guess_number_loto": guess["guess_number_loto"],
                },
            }
        )

    except ValueError:
        return web.json_response({"ok": False, "error": "Invalid user ID"}, status=400)
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)


@require_auth
async def get_prediction_today(request):
    """
    GET /prediction/today/{userId}
    Get today's predictions for a user
    Returns guess_number and guess_number_loto (both single 2-digit numbers)
    """
    try:
        user_id = int(request.match_info["userId"])

        # Get today's guess
        guess = await db.get_today_guess(user_id)

        if not guess:
            return web.json_response(
                {
                    "ok": True,
                    "data": {
                        "guess_number": None,
                        "guess_number_loto": None,
                    },
                }
            )

        return web.json_response(
            {
                "ok": True,
                "data": {
                    "guess_number": guess["guess_number"],
                    "guess_number_loto": guess["guess_number_loto"],
                },
            }
        )

    except ValueError:
        return web.json_response({"ok": False, "error": "Invalid user ID"}, status=400)
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)


@require_auth
async def get_invites(request):
    """
    GET /invites/{userId}
    Get list of users invited by this user
    """
    try:
        user_id = int(request.match_info["userId"])

        # Get invited users list
        invites = await db.get_invited_users(user_id)

        return web.json_response({"ok": True, "data": invites, "total": len(invites)})

    except ValueError:
        return web.json_response({"ok": False, "error": "Invalid user ID"}, status=400)
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=500)


async def receive_logs(request):
    """
    POST /api/logs
    Receive logs from frontend application
    Request body: {
        level: 'error' | 'warn' | 'info',
        message: string,
        error: {name, message, stack, code, config, response} (optional),
        context: object (optional),
        user: object (optional),
        device: object (optional)
    }
    """
    try:
        body = await request.json()

        # Validate required fields
        level = body.get("level", "info")
        message = body.get("message", "")

        if not message:
            return web.json_response(
                {"ok": False, "error": "message is required"}, status=400
            )

        # Validate level
        if level not in ["error", "warn", "info"]:
            level = "info"

        # Extract optional fields
        error = body.get("error")
        context = body.get("context")
        user_info = body.get("user")
        device_info = body.get("device")

        # Insert log into database
        log_id = await db.insert_log(
            level=level,
            message=message,
            error=error,
            context=context,
            user_info=user_info,
            device_info=device_info,
        )

        return web.json_response(
            {
                "ok": True,
                "message": "Log received successfully",
                "log_id": log_id,
            }
        )

    except Exception as e:
        # Even if logging fails, return success to prevent frontend errors
        print(f"Error saving log: {e}")
        return web.json_response(
            {"ok": True, "message": "Log received (error storing)"}
        )


async def health_check(request):
    """
    GET /health
    Health check endpoint for monitoring
    """
    try:
        # Check database connection
        db_status = "ok" if db.pool else "error"

        # Check cache connection
        cache_status = "ok" if cache.enabled else "disabled"

        return web.json_response(
            {
                "status": "healthy",
                "database": db_status,
                "cache": cache_status,
                "timestamp": datetime.now(
                    pytz.timezone("Asia/Ho_Chi_Minh")
                ).isoformat(),
            }
        )
    except Exception as e:
        return web.json_response({"status": "unhealthy", "error": str(e)}, status=503)


async def handle_postback(request):
    """
    Handle postback from survey platform
    Validates secure_hash and adds money to user if completed
    """
    try:
        # Get parameters from query string
        params = request.rel_url.query

        status = params.get("status")
        trans_id = params.get("trans_id")
        user_id = params.get("user_id")
        subid_1 = params.get("subid_1")
        subid_2 = params.get("subid_2")
        amount_local = params.get("amount_local")
        amount_usd = params.get("amount_usd")
        ip_click = params.get("ip_click")
        postback_type = params.get("type")
        secure_hash = params.get("secure_hash")

        # Log received postback
        print(
            f"📩 Postback received: trans_id={trans_id}, user_id={user_id}, amount_local={amount_local}, status={status}"
        )

        # Validate required fields
        if not all([trans_id, user_id, amount_local, secure_hash]):
            return web.json_response(
                {"ok": False, "error": "Missing required parameters"}, status=400
            )

        # Validate secure_hash using MD5
        expected_hash = hashlib.md5(
            f"{trans_id}-{APP_SECURE_HASH}".encode()
        ).hexdigest()

        if secure_hash != expected_hash:
            print(
                f"❌ Invalid hash! Expected: {expected_hash}, Received: {secure_hash}"
            )
            return web.json_response(
                {"ok": False, "error": "Invalid secure_hash"}, status=403
            )

        print(f"✅ Hash validation passed")

        # Convert user_id and amount_local to proper types
        try:
            user_id_int = int(user_id)
            amount_float = float(amount_local)
            status_int = int(status)
        except ValueError as e:
            return web.json_response(
                {
                    "ok": False,
                    "error": f"Invalid user_id, amount_local, or status: {str(e)}",
                },
                status=400,
            )

        # Handle status=2 (transaction reversal/cancellation)
        if status_int == 2:
            # Get the original transaction
            original_transaction = await db.get_transaction(trans_id)

            if not original_transaction:
                return web.json_response(
                    {
                        "ok": False,
                        "error": "Original transaction not found",
                        "trans_id": trans_id,
                    },
                    status=404,
                )

            # Only reverse if the original transaction was status=1
            if original_transaction["status"] == 1:
                original_amount = original_transaction["amount"]
                original_user_id = original_transaction["user_id"]

                # Subtract the amount from user balance
                await db.subtract_balance(original_user_id, original_amount)

                # Update transaction status to 2 (reversed)
                await db.store_transaction(
                    trans_id=trans_id,
                    user_id=original_user_id,
                    amount=original_amount,
                    amount_usd=float(amount_usd) if amount_usd else 0,
                    status=2,
                    trans_type=original_transaction["type"],
                )

                print(
                    f"🔄 Reversed transaction {trans_id}: Subtracted {original_amount} from user {original_user_id}"
                )

                return web.json_response(
                    {
                        "ok": True,
                        "message": "Transaction reversed successfully",
                        "trans_id": trans_id,
                        "user_id": original_user_id,
                        "amount_reversed": original_amount,
                    }
                )
            else:
                # Transaction was already reversed or in different status
                return web.json_response(
                    {
                        "ok": True,
                        "message": "Transaction already reversed or not applicable",
                        "trans_id": trans_id,
                        "original_status": original_transaction["status"],
                    }
                )

        # Handle status=1 (new transaction or confirmation)
        # Determine if we should add balance based on type and amount
        should_add_balance = False
        message = ""

        if postback_type == "complete":
            # Complete = successful survey completion
            should_add_balance = amount_float > 0
            message = "Survey completed"
        elif postback_type == "out":
            # Out with amount > 0 = screenout with bonus ($0.01)
            # Out with amount = 0 = normal screenout, no reward
            if amount_float > 0:
                should_add_balance = True
                message = "Screenout with bonus"
            else:
                message = "Screenout without bonus"
        elif postback_type == "bonus":
            # Bonus = survey rating reward ($0.01)
            should_add_balance = amount_float > 0
            message = "Survey rating bonus"
        else:
            # Unknown type, but still process if amount > 0
            should_add_balance = amount_float > 0
            message = f"Unknown type: {postback_type}"

        if should_add_balance:
            # Add balance to user
            await db.add_balance(user_id_int, amount_float)

            # Store transaction
            await db.store_transaction(
                trans_id=trans_id,
                user_id=user_id_int,
                amount=amount_float,
                amount_usd=float(amount_usd) if amount_usd else 0,
                status=1,
                trans_type=postback_type,
            )

            print(f"✅ Added {amount_float} to user {user_id_int} - {message}")

            return web.json_response(
                {
                    "ok": True,
                    "message": f"Postback processed successfully - {message}",
                    "trans_id": trans_id,
                    "user_id": user_id_int,
                    "amount_added": amount_float,
                    "type": postback_type,
                }
            )
        else:
            # Store transaction even if no balance added (for tracking)
            await db.store_transaction(
                trans_id=trans_id,
                user_id=user_id_int,
                amount=0,
                amount_usd=float(amount_usd) if amount_usd else 0,
                status=1,
                trans_type=postback_type,
            )

            print(f"ℹ️ No balance added - {message} (amount: {amount_float})")
            return web.json_response(
                {
                    "ok": True,
                    "message": f"Received but no balance added - {message}",
                    "trans_id": trans_id,
                    "type": postback_type,
                }
            )

    except Exception as e:
        print(f"❌ Error processing postback: {str(e)}")
        return web.json_response(
            {"ok": False, "error": f"Server error: {str(e)}"}, status=500
        )


def create_app():
    # Add compression and rate limiting middlewares
    app = web.Application(
        middlewares=[
            compression_middleware,  # Compress responses (gzip)
            rate_limit_middleware,  # Rate limiting
            cors_middleware,  # CORS
        ]
    )
    app.router.add_route("GET", "/health", health_check)
    app.router.add_route("POST", "/validate", validate)
    app.router.add_route("OPTIONS", "/validate", lambda r: web.Response())
    app.router.add_route("GET", "/bank-account/{userId}", get_bank_account)
    app.router.add_route("PUT", "/bank-account/{userId}", update_bank_account)
    app.router.add_route("GET", "/userInfo/{userId}", get_user_info)
    app.router.add_route("PUT", "/balance/{userId}", update_balance)
    app.router.add_route("GET", "/withdraw-history/{userId}", get_withdraw_history)
    app.router.add_route("POST", "/withdraw-request", create_withdraw_request)
    app.router.add_route("POST", "/prediction", create_prediction)
    app.router.add_route("POST", "/prediction-loto", create_prediction_loto)
    app.router.add_route("GET", "/prediction/{userId}", get_prediction)
    app.router.add_route("GET", "/prediction/today/{userId}", get_prediction_today)
    app.router.add_route("GET", "/invites/{userId}", get_invites)
    app.router.add_route("POST", "/api/logs", receive_logs)
    app.router.add_route("OPTIONS", "/api/logs", lambda r: web.Response())
    app.router.add_route("GET", "/postback", handle_postback)
    return app


async def init_app():
    """Initialize database and cache connections before starting the app"""
    await db.init()
    await cache.init()


if __name__ == "__main__":
    app = create_app()
    app.on_startup.append(lambda app: init_app())
    web.run_app(app, port=8000)
