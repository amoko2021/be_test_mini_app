"""
XSMB Result checking job.
Runs daily at 18:45 to check lottery results and distribute rewards.
"""

import asyncio
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import aiohttp

from app.config import get_settings

logger = logging.getLogger(__name__)
VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


async def get_results_json():
    """Fetch XSMB results from API."""
    settings = get_settings()
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(settings.result_url_v2, timeout=10) as resp:
                if resp.status != 200:
                    return {}, ""
                data = await resp.json()
                return data.get("results", {}), data.get("time", "")
    except Exception as e:
        logger.error(f"Failed to fetch XSMB results: {e}")
        return {}, ""


async def send_telegram_message(session, bot_token, chat_id, text):
    """Send Telegram message with rate limiting."""
    try:
        payload = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
        }
        api_url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        async with session.post(api_url, json=payload, timeout=10) as resp:
            return resp.status == 200
    except Exception as e:
        logger.error(f"Failed to send message to {chat_id}: {e}")
        return False
    finally:
        await asyncio.sleep(0.04)  # Rate limiting


async def check_xsmb_result_job(pool, target_date=None):
    """
    Check XSMB result and distribute rewards.
    
    Args:
        pool: Database connection pool
        target_date: Optional date string in format 'YYYY-MM-DD'.
                    If None, uses today's date in Vietnam timezone.
    """
    settings = get_settings()
    messages = []

    # Determine the target date
    if target_date:
        try:
            target_date_obj = datetime.strptime(target_date, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError(f"Invalid date format: {target_date}. Use YYYY-MM-DD")
    else:
        target_date_obj = datetime.now(VN_TZ).date()

    async with aiohttp.ClientSession() as session:
        async with pool.acquire() as conn:
            async with conn.transaction():
                # 1. Check if already processed today
                exists = await conn.fetchval(
                    "SELECT 1 FROM xsmb_result WHERE result_date = $1",
                    target_date_obj,
                )
                if exists:
                    raise ValueError(
                        f"This date ({target_date_obj.strftime('%Y-%m-%d')}) has already been processed!"
                    )

                # 2. Get results
                result, date = await get_results_json()
                if not result or "DB" not in result and "ĐB" not in result:
                    logger.warning("[XSMB] Result not ready")
                    return

                # Get winning number (last 2 digits of special prize)
                special_prize = result.get("ĐB", result.get("DB", [""]))
                win_number = special_prize[0][-2:] if special_prize else ""

                if not win_number:
                    logger.warning("[XSMB] Could not extract winning number")
                    return

                # 3. Count LOTO hits
                loto_count = {}
                for prize_key in ["ĐB", "DB", "G1", "G2", "G3", "G4", "G5", "G6", "G7"]:
                    for number in result.get(prize_key, []):
                        last_two = number[-2:]
                        loto_count[last_two] = loto_count.get(last_two, 0) + 1

                # 4. Get statistics
                total_players = await conn.fetchval(
                    """
                    SELECT COUNT(*)
                    FROM minigame
                    WHERE (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date = $1
                      AND guess_number IS NOT NULL
                    """,
                    target_date_obj,
                )

                winners = await conn.fetch(
                    """
                    SELECT user_id
                    FROM minigame
                    WHERE (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date = $1
                      AND guess_number = $2
                    """,
                    target_date_obj,
                    win_number,
                )

                losers = await conn.fetch(
                    """
                    SELECT user_id
                    FROM minigame
                    WHERE (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date = $1
                      AND guess_number != $2
                    """,
                    target_date_obj,
                    win_number,
                )

                # 5. Distribute rewards to winners
                for row in winners:
                    await conn.execute(
                        "UPDATE users SET balance = balance + $1 WHERE user_id = $2",
                        settings.reward_amount,
                        row["user_id"],
                    )
                    messages.append((
                        row["user_id"],
                        f"CHUC MUNG BAN!\n\n"
                        f"So trung: {win_number}\n"
                        f"Nhan duoc {settings.reward_amount:,} VND"
                    ))

                for row in losers:
                    messages.append((
                        row["user_id"],
                        f"Rat tiec!\n\n"
                        f"So trung hom nay: {win_number}\n"
                        f"Hen may man ngay mai!"
                    ))

                # 6. Process LOTO
                loto_players = await conn.fetch(
                    """
                    SELECT user_id, guess_number_loto
                    FROM minigame
                    WHERE (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date = $1
                      AND guess_number_loto IS NOT NULL
                    """,
                    target_date_obj,
                )

                loto_winners_count = 0
                total_loto_payout = 0

                for row in loto_players:
                    user_loto = row["guess_number_loto"]
                    hits = loto_count.get(user_loto, 0)

                    if hits > 0:
                        reward = hits * settings.loto_reward_per_hit
                        loto_winners_count += 1
                        total_loto_payout += reward

                        await conn.execute(
                            "UPDATE users SET balance = balance + $1 WHERE user_id = $2",
                            reward,
                            row["user_id"],
                        )
                        messages.append((
                            row["user_id"],
                            f"TRUNG LO!\n\n"
                            f"So lo cua ban: {user_loto}\n"
                            f"Ve {hits} nhay\n"
                            f"Nhan duoc {reward:,} VND"
                        ))
                    else:
                        messages.append((
                            row["user_id"],
                            f"Lo khong trung!\n\n"
                            f"So lo cua ban: {user_loto}\n"
                            f"Chuc may man lan sau!"
                        ))

                # 7. Send channel notification
                channel_message = (
                    f"KET QUA MINIGAME XSMB ngay {date}\n\n"
                    f"So dac biet: {win_number}\n"
                    f"Tham gia: {total_players}\n"
                    f"Trung: {len(winners)}\n"
                    f"Thuong: {settings.reward_amount:,} VND\n\n"
                    f"LOTO (LO):\n"
                    f"Tham gia: {len(loto_players)}\n"
                    f"Trung: {loto_winners_count}\n"
                    f"Tong thuong: {total_loto_payout:,} VND"
                )

                try:
                    channel_id = int(settings.channel_id)
                    messages.append((channel_id, channel_message))
                    messages.append((settings.sub_channel_id, channel_message))
                except ValueError:
                    pass

                # 8. Mark as processed
                await conn.execute(
                    "INSERT INTO xsmb_result (result_date, win_number) VALUES ($1, $2)",
                    target_date_obj,
                    win_number,
                )

        # 9. Send Telegram messages (after DB commit)
        for chat_id, text in messages:
            await send_telegram_message(session, settings.bot_token, chat_id, text)

    logger.info("[XSMB] Result processing completed")
