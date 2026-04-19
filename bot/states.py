from aiogram.fsm.state import State, StatesGroup


class Flow(StatesGroup):
    IDLE = State()
    PROCESSING = State()
    AWAITING_APPROVAL = State()
    AWAITING_EDIT_INSTRUCTION = State()
    RENDERING_FINAL = State()
