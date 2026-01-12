"""FSM States for wallet operations."""

from aiogram.fsm.state import State, StatesGroup


class ChangeWalletState(StatesGroup):
    waiting_for_wallet = State()


class AmountState(StatesGroup):
    amount = State()


class GuessState(StatesGroup):
    choosing = State()
