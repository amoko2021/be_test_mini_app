"""Validators for Telegram auth and payment webhooks."""

import hashlib
import hmac
import json
import time
from typing import Any, Dict, Optional
from urllib.parse import parse_qs

from src.core.config import settings
from src.core.exceptions import AuthenticationError, ValidationError
from src.core.logging import logger


def validate_telegram_init_data(
    init_data: str,
    max_age: int = None,
) -> Dict[str, Any]:
    """Validate Telegram WebApp initData.

    Args:
        init_data: initData string from Telegram WebApp
        max_age: Maximum age of init data in seconds (default: 24 hours)

    Returns:
        Parsed and validated init data

    Raises:
        AuthenticationError: If validation fails
    """
    if max_age is None:
        max_age = settings.auth_max_age

    logger.debug(f"Validating init_data (length: {len(init_data)})")

    try:
        data = parse_qs(init_data)
    except Exception as e:
        logger.warning(f"Failed to parse init_data: {e}")
        raise AuthenticationError("Invalid init data format")

    # Extract hash
    if "hash" not in data:
        raise AuthenticationError("Missing hash in init_data")

    received_hash = data.pop("hash")[0]

    # Build data check string
    data_check_string = "\n".join(f"{k}={v[0]}" for k, v in sorted(data.items()))

    # Calculate expected hash
    secret_key = hmac.new(
        b"WebAppData",
        settings.bot_token.encode(),
        hashlib.sha256,
    ).digest()

    calculated_hash = hmac.new(
        secret_key,
        data_check_string.encode(),
        hashlib.sha256,
    ).hexdigest()

    # Validate hash
    if calculated_hash != received_hash:
        logger.warning(
            f"Hash mismatch! Expected: {calculated_hash}, Got: {received_hash}"
        )
        raise AuthenticationError("Invalid authentication hash")

    # Check auth_date expiry
    auth_date = int(data.get("auth_date", [0])[0])
    current_time = time.time()
    age = current_time - auth_date

    if age > max_age:
        logger.warning(f"Init data expired! Age: {int(age)}s > Max: {max_age}s")
        raise AuthenticationError("Init data expired")

    if auth_date > current_time + 60:
        logger.warning(
            f"Auth date in future (clock skew: {int(auth_date - current_time)}s)"
        )

    logger.debug("Telegram init_data validation successful")

    # Parse user data
    parsed = {}
    for k, v in data.items():
        try:
            parsed[k] = json.loads(v[0])
        except (json.JSONDecodeError, TypeError):
            parsed[k] = v[0]

    return parsed


def validate_webhook_hash(
    trans_id: str,
    secure_hash: str,
    secret: str = None,
) -> bool:
    """Validate webhook secure hash (MD5).

    Args:
        trans_id: Transaction ID
        secure_hash: Provided secure hash
        secret: Secret key (default: APP_SECURE_HASH)

    Returns:
        True if hash is valid

    Raises:
        ValidationError: If hash is invalid
    """
    if secret is None:
        secret = settings.app_secure_hash

    expected_hash = hashlib.md5(f"{trans_id}-{secret}".encode()).hexdigest()

    if secure_hash != expected_hash:
        logger.warning(
            f"Webhook hash mismatch! Expected: {expected_hash}, Got: {secure_hash}"
        )
        raise ValidationError("Invalid webhook hash", field="secure_hash")

    return True


def validate_guess_number(guess: str) -> bool:
    """Validate guess number format (must be 2 digits: 00-99).

    Args:
        guess: Guess number string

    Returns:
        True if valid

    Raises:
        ValidationError: If format invalid
    """
    if not isinstance(guess, str) or not guess.isdigit() or len(guess) != 2:
        raise ValidationError(
            "Guess number must be a 2-digit number (00-99)",
            field="guessNumber",
        )
    return True


def validate_bank_account_format(account_string: str) -> bool:
    """Validate bank account string format.

    Expected format: "Name - AccountNumber - BankName"

    Args:
        account_string: Bank account string

    Returns:
        True if valid

    Raises:
        ValidationError: If format invalid
    """
    if not account_string or not isinstance(account_string, str):
        raise ValidationError("Bank account data is required", field="wallet")

    parts = [p.strip() for p in account_string.split("-")]

    if len(parts) != 3:
        raise ValidationError(
            "Invalid bank account format. Expected: 'Name - AccountNumber - BankName'",
            field="wallet",
        )

    name, account_num, bank = parts

    if not all([name, account_num, bank]):
        raise ValidationError(
            "All fields (name, account number, bank) are required",
            field="wallet",
        )

    if not account_num.isdigit():
        raise ValidationError(
            "Account number must contain only digits",
            field="accountNumber",
        )

    return True


def validate_positive_amount(amount: float, field_name: str = "amount") -> bool:
    """Validate that amount is positive.

    Args:
        amount: Amount to validate
        field_name: Name of field (for error messages)

    Returns:
        True if valid

    Raises:
        ValidationError: If amount is not positive
    """
    if not isinstance(amount, (int, float)) or amount <= 0:
        raise ValidationError(
            f"{field_name} must be greater than 0",
            field=field_name,
        )
    return True
