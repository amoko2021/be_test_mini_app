# Pydantic schemas for request/response DTOs
from app.schemas.common import APIResponse, ErrorResponse
from app.schemas.auth import InitDataRequest, ValidateResponse, TelegramUser
from app.schemas.user import (
    UserInfo,
    BankAccount,
    BankAccountUpdate,
    BalanceUpdate,
    CoinsUpdate,
    LanguageUpdate,
    TicketUpdate,
    MembershipResponse,
)
from app.schemas.withdrawal import (
    WithdrawRequest,
    WithdrawHistoryItem,
    WithdrawResponse,
)
from app.schemas.prediction import (
    PredictionRequest,
    PredictionLotoRequest,
    PredictionResponse,
)
from app.schemas.invite import InviteInfo
from app.schemas.postback import PostbackParams
from app.schemas.log import LogRequest

__all__ = [
    "APIResponse",
    "ErrorResponse",
    "InitDataRequest",
    "ValidateResponse",
    "TelegramUser",
    "UserInfo",
    "BankAccount",
    "BankAccountUpdate",
    "BalanceUpdate",
    "CoinsUpdate",
    "LanguageUpdate",
    "TicketUpdate",
    "MembershipResponse",
    "WithdrawRequest",
    "WithdrawHistoryItem",
    "WithdrawResponse",
    "PredictionRequest",
    "PredictionLotoRequest",
    "PredictionResponse",
    "InviteInfo",
    "PostbackParams",
    "LogRequest",
]
