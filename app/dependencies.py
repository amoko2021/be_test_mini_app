"""
Dependency injection providers for FastAPI.
Provides instances of services, repositories, and other dependencies.
"""

from typing import Annotated

import asyncpg
from fastapi import Depends, Request

from app.config import Settings, get_settings
from app.repositories import (
    UserRepository,
    WithdrawalRepository,
    PredictionRepository,
    InviteRepository,
    TransactionRepository,
    LogRepository,
    TournamentRepository,
)
from app.services import (
    AuthService,
    UserService,
    WithdrawalService,
    PredictionService,
    InviteService,
    TelegramService,
    PostbackService,
    LogService,
    LotteryService,
    TournamentService,
)


# Type aliases for cleaner dependency injection
SettingsDep = Annotated[Settings, Depends(get_settings)]


# ============== Database Pool ==============


async def get_pool(request: Request) -> asyncpg.Pool:
    """Get database connection pool from app state."""
    return request.app.state.pool


PoolDep = Annotated[asyncpg.Pool, Depends(get_pool)]


# ============== Repositories ==============


async def get_user_repository(pool: PoolDep) -> UserRepository:
    """Get UserRepository instance."""
    return UserRepository(pool)


async def get_withdrawal_repository(pool: PoolDep) -> WithdrawalRepository:
    """Get WithdrawalRepository instance."""
    return WithdrawalRepository(pool)


async def get_prediction_repository(pool: PoolDep) -> PredictionRepository:
    """Get PredictionRepository instance."""
    return PredictionRepository(pool)


async def get_invite_repository(pool: PoolDep) -> InviteRepository:
    """Get InviteRepository instance."""
    return InviteRepository(pool)


async def get_transaction_repository(pool: PoolDep) -> TransactionRepository:
    """Get TransactionRepository instance."""
    return TransactionRepository(pool)


async def get_log_repository(pool: PoolDep) -> LogRepository:
    """Get LogRepository instance."""
    return LogRepository(pool)


async def get_tournament_repository(pool: PoolDep) -> TournamentRepository:
    """Get TournamentRepository instance."""
    return TournamentRepository(pool)


UserRepoDep = Annotated[UserRepository, Depends(get_user_repository)]
WithdrawalRepoDep = Annotated[WithdrawalRepository, Depends(get_withdrawal_repository)]
PredictionRepoDep = Annotated[PredictionRepository, Depends(get_prediction_repository)]
InviteRepoDep = Annotated[InviteRepository, Depends(get_invite_repository)]
TransactionRepoDep = Annotated[
    TransactionRepository, Depends(get_transaction_repository)
]
LogRepoDep = Annotated[LogRepository, Depends(get_log_repository)]
TournamentRepoDep = Annotated[TournamentRepository, Depends(get_tournament_repository)]


# ============== Services ==============

# Cached TelegramService instance (created once)
_telegram_service: TelegramService | None = None


def get_telegram_service(settings: Settings) -> TelegramService:
    """Get cached TelegramService instance."""
    global _telegram_service
    if _telegram_service is None:
        _telegram_service = TelegramService(settings)
    return _telegram_service


async def get_telegram_service_dep(
    settings: SettingsDep,
) -> TelegramService:
    """Get TelegramService instance."""
    return get_telegram_service(settings)


async def get_auth_service(settings: SettingsDep) -> AuthService:
    """Get AuthService instance."""
    return AuthService(settings)


async def get_user_service(
    user_repo: UserRepoDep,
    settings: SettingsDep,
) -> UserService:
    """Get UserService instance."""
    telegram = get_telegram_service(settings)
    return UserService(user_repo, telegram)


async def get_withdrawal_service(
    withdrawal_repo: WithdrawalRepoDep,
    pool: PoolDep,
) -> WithdrawalService:
    """Get WithdrawalService instance."""
    return WithdrawalService(withdrawal_repo, pool)


async def get_lottery_service(
    prediction_repo: PredictionRepoDep,
    user_repo: UserRepoDep,
    transaction_repo: TransactionRepoDep,
    settings: SettingsDep,
) -> LotteryService:
    """Get LotteryService instance."""
    telegram = get_telegram_service(settings)
    return LotteryService(
        prediction_repo, user_repo, transaction_repo, settings, telegram
    )


async def get_log_service(log_repo: LogRepoDep) -> LogService:
    """Get LogService instance."""
    return LogService(log_repo)


async def get_tournament_service(
    tournament_repo: TournamentRepoDep,
    user_repo: UserRepoDep,
    settings: SettingsDep,
) -> TournamentService:
    """Get TournamentService instance."""
    telegram = get_telegram_service(settings)
    return TournamentService(tournament_repo, user_repo, telegram, settings)


async def get_prediction_service(
    prediction_repo: PredictionRepoDep,
    invite_repo: InviteRepoDep,
    user_repo: UserRepoDep,
    settings: SettingsDep,
    lottery_service: LotteryService = Depends(get_lottery_service),
    tournament_service: TournamentService = Depends(get_tournament_service),
) -> PredictionService:
    """Get PredictionService instance."""
    telegram = get_telegram_service(settings)
    return PredictionService(
        prediction_repo,
        invite_repo,
        user_repo,
        telegram,
        lottery_service,
        tournament_service,
    )


async def get_invite_service(invite_repo: InviteRepoDep) -> InviteService:
    """Get InviteService instance."""
    return InviteService(invite_repo)


async def get_postback_service(
    settings: SettingsDep,
    transaction_repo: TransactionRepoDep,
    user_repo: UserRepoDep,
) -> PostbackService:
    """Get PostbackService instance."""
    telegram = get_telegram_service(settings)
    return PostbackService(settings, transaction_repo, user_repo, telegram)


# Service type aliases
TelegramServiceDep = Annotated[TelegramService, Depends(get_telegram_service_dep)]
AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
UserServiceDep = Annotated[UserService, Depends(get_user_service)]
WithdrawalServiceDep = Annotated[WithdrawalService, Depends(get_withdrawal_service)]
PredictionServiceDep = Annotated[PredictionService, Depends(get_prediction_service)]
InviteServiceDep = Annotated[InviteService, Depends(get_invite_service)]
PostbackServiceDep = Annotated[PostbackService, Depends(get_postback_service)]
LogServiceDep = Annotated[LogService, Depends(get_log_service)]
LotteryServiceDep = Annotated[LotteryService, Depends(get_lottery_service)]
TournamentServiceDep = Annotated[TournamentService, Depends(get_tournament_service)]
