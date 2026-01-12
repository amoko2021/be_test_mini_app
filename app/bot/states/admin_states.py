"""FSM States for admin operations."""

from aiogram.fsm.state import State, StatesGroup


class SendMessageState(StatesGroup):
    message = State()


class SendMessageToUserState(StatesGroup):
    user_id = State()
    message = State()


class SendIdToCheckInfo(StatesGroup):
    user_id = State()


class SendAmountToAdd(StatesGroup):
    user_id = State()
    amount = State()


class SendPaidContentToUserState(StatesGroup):
    user_id = State()
    file_id = State()
    caption = State()
    amount = State()


class SendPaidContentToAllState(StatesGroup):
    file_id = State()
    caption = State()
    amount = State()


class DeclineWithdrawState(StatesGroup):
    waiting_for_reason = State()
