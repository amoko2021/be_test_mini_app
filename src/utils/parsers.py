"""Helper functions for parsing and formatting."""

from typing import Dict, Optional


def parse_bank_info(wallet_data: str) -> Optional[Dict[str, str]]:
    """Parse bank info from wallet string.

    Expected format: "DUONG VAN DOAN - 0385901122 - VPBANK"

    Args:
        wallet_data: Bank account string

    Returns:
        Dict with accountName, accountNumber, bankName, or None if invalid
    """
    if not wallet_data or not isinstance(wallet_data, str):
        return None

    wallet_data = wallet_data.strip()
    if not wallet_data:
        return None

    parts = [p.strip() for p in wallet_data.split("-")]

    if len(parts) != 3:
        return None

    account_name, account_number, bank_name = parts

    if not all([account_name, account_number, bank_name]):
        return None

    return {
        "accountName": account_name,
        "accountNumber": account_number,
        "bankName": bank_name,
    }


def format_bank_info(
    account_name: str,
    account_number: str,
    bank_name: str,
) -> str:
    """Format bank info into wallet string.

    Args:
        account_name: Account holder name
        account_number: Account number
        bank_name: Bank name

    Returns:
        Formatted wallet string
    """
    return f"{account_name.strip()} - {account_number.strip()} - {bank_name.strip()}"


def format_vnd_amount(amount: float) -> str:
    """Format amount as Vietnamese Dong.

    Args:
        amount: Amount in VNĐ

    Returns:
        Formatted string with currency symbol
    """
    return f"{amount:,.0f} VNĐ"


def format_usd_amount(amount: float) -> str:
    """Format amount as US Dollars.

    Args:
        amount: Amount in USD

    Returns:
        Formatted string with currency symbol
    """
    return f"${amount:.2f}"


def truncate_string(s: str, max_length: int = 100, suffix: str = "...") -> str:
    """Truncate string to max length.

    Args:
        s: String to truncate
        max_length: Maximum length
        suffix: Suffix to add if truncated

    Returns:
        Truncated string
    """
    if len(s) <= max_length:
        return s
    return s[: max_length - len(suffix)] + suffix
