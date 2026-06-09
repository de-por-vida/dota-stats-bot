from aiogram.fsm.state import State, StatesGroup


class Doter(StatesGroup):
    name = State()
    fav_char = State()
    mmr = State()

class City(StatesGroup):
    name = State()