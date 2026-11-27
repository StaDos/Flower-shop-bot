from aiogram.fsm.state import StatesGroup, State

class AddProductState(StatesGroup):
    waiting_for_name = State()
    waiting_for_category = State()   # вибір/введення тематичної папки
    waiting_for_price = State()
    waiting_for_description = State()
    waiting_for_photo = State()
    waiting_for_stock = State()
    waiting_for_colors = State()     # мультивибір кольорів кнопками

class BloomAddState(StatesGroup):
    waiting_for_name = State()
    waiting_for_description = State()
    waiting_for_photo = State()

class FeedbackState(StatesGroup):
    waiting_for_text = State()


class DeleteProductState(StatesGroup):
    waiting_for_id = State()
    waiting_for_confirm = State()

class BloomDeleteState(StatesGroup):
    waiting_for_id = State()
    waiting_for_confirm = State()
