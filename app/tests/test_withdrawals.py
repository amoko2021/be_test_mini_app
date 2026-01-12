"""
Tests for withdrawal service.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from app.services.withdrawal_service import WithdrawalService
from app.repositories.withdrawal_repository import WithdrawalRepository
from app.core.exceptions import InsufficientBalanceError, NotFoundError


class TestWithdrawalService:
    """Tests for WithdrawalService."""

    @pytest.fixture
    def mock_withdrawal_repo(self) -> MagicMock:
        """Create mock WithdrawalRepository."""
        repo = MagicMock(spec=WithdrawalRepository)
        return repo

    @pytest.fixture
    def mock_pool(self) -> MagicMock:
        """Create mock database pool."""
        return MagicMock()

    @pytest.fixture
    def withdrawal_service(
        self,
        mock_withdrawal_repo: MagicMock,
        mock_pool: MagicMock,
    ) -> WithdrawalService:
        """Create WithdrawalService with mocked dependencies."""
        return WithdrawalService(mock_withdrawal_repo, mock_pool)

    @pytest.mark.asyncio
    async def test_create_withdrawal_success(
        self,
        withdrawal_service: WithdrawalService,
        mock_withdrawal_repo: MagicMock,
        mock_pool: MagicMock,
    ):
        """Test successful withdrawal creation."""
        mock_withdrawal_repo.create_with_balance_deduction = AsyncMock(
            return_value={
                "success": True,
                "request_id": 1,
                "amount": 5000.0,
                "new_balance": 5000.0,
            }
        )

        result = await withdrawal_service.create_withdrawal(
            user_id=123456789,
            amount=5000.0,
            bank_account={
                "accountName": "NGUYEN VAN A",
                "accountNumber": "1234567890",
                "bankName": "VIETCOMBANK",
            },
        )

        assert result["request_id"] == 1
        assert result["amount"] == 5000.0
        assert result["new_balance"] == 5000.0

    @pytest.mark.asyncio
    async def test_create_withdrawal_insufficient_balance(
        self,
        withdrawal_service: WithdrawalService,
        mock_withdrawal_repo: MagicMock,
        mock_pool: MagicMock,
    ):
        """Test withdrawal with insufficient balance."""
        mock_withdrawal_repo.create_with_balance_deduction = AsyncMock(
            return_value={
                "success": False,
                "error": "Insufficient balance",
                "current_balance": 1000.0,
                "requested_amount": 5000.0,
            }
        )

        with pytest.raises(InsufficientBalanceError) as exc_info:
            await withdrawal_service.create_withdrawal(
                user_id=123456789,
                amount=5000.0,
            )

        assert exc_info.value.details["current_balance"] == 1000.0
        assert exc_info.value.details["requested_amount"] == 5000.0

    @pytest.mark.asyncio
    async def test_create_withdrawal_user_not_found(
        self,
        withdrawal_service: WithdrawalService,
        mock_withdrawal_repo: MagicMock,
        mock_pool: MagicMock,
    ):
        """Test withdrawal when user not found."""
        mock_withdrawal_repo.create_with_balance_deduction = AsyncMock(
            return_value={
                "success": False,
                "error": "User not found",
            }
        )

        with pytest.raises(NotFoundError):
            await withdrawal_service.create_withdrawal(
                user_id=999,
                amount=5000.0,
            )

    @pytest.mark.asyncio
    async def test_get_history(
        self,
        withdrawal_service: WithdrawalService,
        mock_withdrawal_repo: MagicMock,
    ):
        """Test getting withdrawal history."""
        mock_withdrawal_repo.get_by_user_id = AsyncMock(
            return_value=[
                {
                    "id": 1,
                    "user_id": 123456789,
                    "amount": 5000.0,
                    "status": "paid",
                    "created_at": "2024-01-01 10:00:00",
                    "updated_at": None,
                    "bank_info": "TEST - 123 - BANK",
                },
            ]
        )

        result = await withdrawal_service.get_history(123456789)

        assert len(result) == 1
        assert result[0]["amount"] == 5000.0
        assert result[0]["status"] == "paid"

    @pytest.mark.asyncio
    async def test_mark_as_paid(
        self,
        withdrawal_service: WithdrawalService,
        mock_withdrawal_repo: MagicMock,
    ):
        """Test marking withdrawal as paid."""
        mock_withdrawal_repo.mark_as_paid = AsyncMock(return_value=True)

        result = await withdrawal_service.mark_as_paid(1)

        assert result is True
        mock_withdrawal_repo.mark_as_paid.assert_called_once_with(1)

    @pytest.mark.asyncio
    async def test_mark_as_canceled(
        self,
        withdrawal_service: WithdrawalService,
        mock_withdrawal_repo: MagicMock,
    ):
        """Test marking withdrawal as canceled."""
        mock_withdrawal_repo.mark_as_canceled = AsyncMock(return_value=True)

        result = await withdrawal_service.mark_as_canceled(1)

        assert result is True
        mock_withdrawal_repo.mark_as_canceled.assert_called_once_with(1)
