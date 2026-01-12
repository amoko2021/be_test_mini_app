"""Telegram bot keyboards."""

from aiogram.types import InlineKeyboardButton, KeyboardButton, WebAppInfo
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

from app.config import get_settings

PAGE_SIZE = 20
MAX_NUMBER = 100


def get_webapp_keyboard(url: str = None, text: str = "Open"):
    """Create inline keyboard with WebApp button."""
    settings = get_settings()
    webapp_url = url or settings.webapp_url
    
    kb = InlineKeyboardBuilder()
    kb.add(
        InlineKeyboardButton(
            text=text,
            web_app=WebAppInfo(url=webapp_url),
        ),
        InlineKeyboardButton(
            text="Tham gia channel",
            url="https://t.me/lamgiau_online",
        )
    )
    kb.adjust(1)
    return kb.as_markup()


def get_reply_keyboard():
    """Create main reply keyboard."""
    layout = []
    layout.append([KeyboardButton(text="Tai khoan")])
    layout.append(
        [KeyboardButton(text="Xo so hom nay"), KeyboardButton(text="Du doan XSMB")]
    )
    layout.append([KeyboardButton(text="Moi ban be nhan thuong"), KeyboardButton(text="Cai dat")])
    button = ReplyKeyboardBuilder(markup=layout)
    return button.as_markup(resize_keyboard=True)


def get_results_keyboard(results: dict):
    """Create inline keyboard from lottery results."""
    markup = []
    
    for prize, numbers in results.items():
        row_list = []
        if len(numbers) == 6:
            for i in range(3):
                number = numbers[i]
                row_list.append(
                    InlineKeyboardButton(text=number, callback_data=" ")
                )
            markup.append(row_list)
            row_list = []
            for i in range(3, 6):
                number = numbers[i]
                row_list.append(
                    InlineKeyboardButton(text=number, callback_data=" ")
                )
        else:
            for number in numbers:
                if prize == "DB":
                    row_list.append(
                        InlineKeyboardButton(text=f"{number}", callback_data=" ")
                    )
                else:
                    row_list.append(
                        InlineKeyboardButton(text=number, callback_data=" ")
                    )
        markup.append(row_list)

    button = InlineKeyboardBuilder(markup=markup)
    return button.as_markup()


def get_change_wallet_keyboard():
    """Create wallet management keyboard."""
    button = InlineKeyboardBuilder()
    button.add(
        InlineKeyboardButton(
            text="Thay doi vi nhan thuong",
            callback_data="change_wallet",
        ),
        InlineKeyboardButton(
            text="Rut tien",
            callback_data="withdraw",
        ),
    )
    button.adjust(1)
    return button.as_markup()


def get_settings_keyboard(user_id: int):
    """Create settings keyboard."""
    button = InlineKeyboardBuilder()
    button.add(
        InlineKeyboardButton(
            text="Language",
            callback_data="settings_language",
        ),
    )
    button.adjust(1)
    return button.as_markup()


def get_language_keyboard(user_id: int):
    """Create language selection keyboard."""
    button = InlineKeyboardBuilder()
    button.add(
        InlineKeyboardButton(text="vi", callback_data="lang_vi")
    )
    button.add(
        InlineKeyboardButton(text="en", callback_data="lang_en")
    )
    return button.as_markup()


def get_guess_number_keyboard(page: int = 0, selected: str | None = None):
    """Create number selection keyboard for guessing game."""
    kb = InlineKeyboardBuilder()

    start = page * PAGE_SIZE
    end = min(start + PAGE_SIZE, MAX_NUMBER)

    for i in range(start, end):
        num = f"{i:02d}"
        text = f"[x] {num}" if selected == num else num
        kb.button(text=text, callback_data=f"guess_pick_{num}")

    kb.adjust(4)

    nav_row = []
    if page > 0:
        nav_row.append(
            InlineKeyboardButton(text="< Truoc", callback_data=f"guess_page_{page - 1}")
        )

    nav_row.append(
        InlineKeyboardButton(text="Xac nhan", callback_data="guess_confirm")
    )

    if end < MAX_NUMBER:
        nav_row.append(
            InlineKeyboardButton(text="Sau >", callback_data=f"guess_page_{page + 1}")
        )

    kb.row(*nav_row)
    return kb.as_markup()


def get_amount_withdraw_keyboard(selected: int | None = None):
    """Create withdraw amount selection keyboard."""
    kb = InlineKeyboardBuilder()

    for amt in [10, 20, 50, 100]:
        kb.button(
            text=f"[x] {amt}.000 VND" if amt == selected else f"{amt}.000 VND",
            callback_data=f"withdraw_pick_{amt}",
        )

    kb.button(text="Xac nhan", callback_data="withdraw_confirm")
    kb.adjust(2, 2, 1)
    return kb.as_markup()


def get_admin_confirm_pay_keyboard(user_id: int, withdraw_id: int):
    """Create admin withdraw confirmation keyboard."""
    kb = InlineKeyboardBuilder()

    kb.button(
        text="Xac nhan da tra tien",
        callback_data=f"admin_withdraw_confirm_to_{user_id}_{withdraw_id}",
    )
    kb.button(
        text="Tu choi",
        callback_data=f"admin_withdraw_decline_{user_id}_{withdraw_id}",
    )
    kb.button(
        text="Tu choi - Ly do bao mat",
        callback_data=f"admin_withdraw_decline_privacy_{user_id}_{withdraw_id}",
    )
    kb.adjust(1)
    return kb.as_markup()


def get_admin_manager_keyboard():
    """Create admin management keyboard."""
    settings = get_settings()
    
    kb = InlineKeyboardBuilder()
    kb.button(text="Gui tin nhan den nguoi dung", callback_data="admin_send_message_to_user")
    kb.button(text="Thong ke nguoi dung", callback_data="admin_user_statistics")
    kb.button(text="Gui broadcast", callback_data="admin_broadcast_message")
    kb.button(text="Kiem tra thong tin user", callback_data="admin_check_user_info")
    kb.button(text="Cong tien", callback_data="admin_add_balance_to_user")
    kb.button(text="Paid content", callback_data="admin_send_paid_content_to_user")
    kb.button(text="Paid content to all", callback_data="admin_send_paid_content_to_all")
    kb.button(text="Gui tin nhan tham gia channel", callback_data="admin_send_channel_join_message")
    
    if settings.admin_dashboard_url:
        kb.button(text="Admin Web Dashboard", url=settings.admin_dashboard_url)
    
    kb.adjust(2)
    return kb.as_markup()


def get_channel_join_bonus_keyboard():
    """Create channel join bonus keyboard."""
    button = InlineKeyboardBuilder()
    button.add(
        InlineKeyboardButton(
            text="Tham gia channel",
            url="https://t.me/lamgiau_online",
        )
    )
    button.add(
        InlineKeyboardButton(
            text="Kiem tra da tham gia",
            callback_data="check_join_bonus",
        )
    )
    button.adjust(1)
    return button.as_markup()
