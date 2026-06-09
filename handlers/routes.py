from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from forms.form import Doter
import aiohttp
from datetime import datetime
import aiosqlite


router = Router()



# SQLite

DB_NAME = 'doter_form.sql'
async def create_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            """
            create table if not exists doters(
            id integer primary key,
            name text,
            fav_char text,
            mmr integer
            )
            """
        )
        await db.commit()


async def add_user(name, fav_char, mmr):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "insert into doters(name, fav_char, mmr) values (?, ?, ?)", (name, fav_char, mmr)
        )
        await db.commit()



async def get_doter():
    async with aiosqlite.connect(DB_NAME) as db:
        get_info = await db.execute('select name, fav_char, mmr from doters')
        result = await get_info.fetchall()
        return result




# API
async def get_player(steam_id):
    async with aiohttp.ClientSession() as session:
        async with session.get(f'https://api.opendota.com/api/players/{steam_id}') as response:
            if response.status == 404:
                return None

            data = await response.json()
            return data

async def get_wl(steam_id):
    async with aiohttp.ClientSession() as session:
        async with session.get(f'https://api.opendota.com/api/players/{steam_id}/wl') as response:
            if response.status == 404:
                return None

            data = await response.json()

            return data

async def get_history(steam_id):
    async with aiohttp.ClientSession() as session:
        async with session.get(f"https://api.opendota.com/api/players/{steam_id}/recentMatches") as response:
            if response.status == 404:
                return None
            data = await response.json()
            return data

HEROES = {}
async def load_heroes():
    global HEROES
    async with aiohttp.ClientSession() as session:
        async with session.get(f'https://api.opendota.com/api/heroes') as response:
            if response.status == 404:
                return None
            data = await response.json()
            HEROES = {hero['id']: hero['localized_name'] for hero in data}





@router.message(Command('cancel'))
async def cancel_form(message: Message, state: FSMContext):
    await state.clear()
    await message.answer('Регистрация отменена!')


@router.message(Command('start'))
async def start(message: Message, state: FSMContext):
    await create_db()
    await message.answer('Начало заполнения анкеты. Введите ваше имя:')
    await state.set_state(Doter.name)

@router.message(Doter.name, F.text)
async def process_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await message.answer('Отлично! Какой твой любимый герой?')
    await state.set_state(Doter.fav_char)

@router.message(Doter.fav_char, F.text)
async def process_fav_char(message: Message, state: FSMContext):
    await state.update_data(fav_char=message.text)
    await message.answer('Прекрасно! Теперь скажи, сколько у тебя MMR? ')
    await state.set_state(Doter.mmr)

@router.message(Doter.mmr, F.text)
async def process_mmr(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer('MMR должен быть числом!!')
        return
    if int(message.text) > 17000 or int(message.text) < 0:
        await message.answer('Числовое значение от 0 до 17000')
        return

    await state.update_data(mmr=message.text)
    data = await state.get_data()
    name = data['name']
    fav_char = data['fav_char']
    mmr = data['mmr']

    await add_user(name, fav_char, mmr)

    await message.answer(
        f'Ты успешно зарегистрировался! <b>{name}</b>\n'
        f'Любимый герой: {fav_char} | MMR: {mmr}\n\n'
        f'/find steam_id — профиль игрока\n'
        f'/matches steam_id — последние 5 матчей',
        parse_mode='HTML'
    )

    await state.clear()


@router.message(Command('get'))
async def get_users(message:Message):
    users = await get_doter()
    if not users:
        await message.answer('Пользователей еще нет')
        return

    text = 'Пользователи в базе:\n\n'
    for name, fav_char, mmr in users:
        text += f'{name}, Любимый герой: {fav_char}, MMR: {mmr}\n'

    await message.answer(text)

@router.message(Command('find'))
async def check_id(message: Message):
    parts = message.text.strip().split()
    if len(parts) != 2:
        await message.answer('Чтобы найти свой аккаунт в доте напиши: /find Steam ID')
        return
    steam_id = parts[1]
    account_id = int(steam_id) - 76561197960265728
    if not steam_id.isdigit():
        await message.answer('Айди стим должно быть числом!')
        return

    await message.answer(f'Ищу профиль игрока {account_id}..')

    try:
        player = await get_player(int(account_id))
    except Exception:
        await message.answer('Не удалось обработать запрос!')
        return

    if player == None:
        await message.answer('Такого игрока - нет!')

    try:
        win_lose = await get_wl(int(account_id))
    except Exception:
        await message.answer('Не удалось обработать запрос!')
        return

    try:
        matches = await get_history(int(account_id))
    except Exception:
        await message.answer('Не удалось обработать запрос!')
        return

    name = player.get('profile',{}).get('personaname')
    icon = player.get('profile', {}).get('avatarfull')
    w = win_lose.get('win', 0)
    l = win_lose.get('lose', 0)

    match = matches[0]
    last_match = match.get('start_time')if matches else None
    kills = match.get('kills')if matches else None
    deaths = match.get('deaths')if matches else None
    assists = match.get('assists')if matches else None
    hero_id = match.get('hero_id')
    cur_hero = HEROES.get(hero_id, f'Неизвестный {hero_id}')

    try:
        w_rate = int(w)/(int(w + l))*100
    except Exception:
        w_rate = 0


    date = datetime.fromtimestamp(last_match).strftime('%d.%m.%Y %H:%M')

    text = f'<b>Никнейм</b>: {name}\n<b>Победы: {w} | Поражения: {l} | Винрейт: {round(w_rate, 2)}% </b>\n<b>Герой, на котором был сыгран последний матч:</b> {cur_hero}\n<b>KDA:</b> {kills}/{deaths}/{assists}\n<b>Дата последнего матча:</b> {date}'


    if icon:
        await message.answer_photo(photo=icon, caption=text, parse_mode='HTML')
    else:
        await message.answer(text, parse_mode='HTML')



@router.message(Command('matches'))
async def check_matches(message: Message):
    parts = message.text.strip().split()
    if len(parts) != 2:
        await message.answer('Запрос должен состоять из двух частей: "/matches" и "Steam ID"')
        return
    steam_id = parts[1]
    if not steam_id.isdigit():
        await message.answer('Steam ID должен быть числом')
        return

    account_id = int(steam_id) - 76561197960265728

    await message.answer(f'Ищу профиль игрока {account_id}..')

    if account_id < 0:
        await message.answer('такого игрока - нет!')
        return

    try:
        matches = await get_history(int(account_id))
    except Exception:
        await message.answer('Не удалось обработать запрос!')
        return

    for match in matches[:5]:
        hero_id = match.get('hero_id')
        hero = HEROES.get(hero_id, 'Неизвестный: {hero_id}')
        k = match.get('kills')
        d = match.get('deaths')
        a = match.get('assists')
        radiant_win = match.get('radiant_win')
        match_date = match.get('start_time')
        date = datetime.fromtimestamp(match_date).strftime('%d.%m.%Y %H:%M')

        is_radiant = match.get('player_slot')<128
        player_win = (is_radiant and radiant_win) or (not is_radiant and not radiant_win)
        result = 'Победа' if player_win else 'Поражение'

        text = f'<b>{hero} | {k}/{d}/{a} | {result} | {date} </b>'

        await message.answer(text, parse_mode='HTML')


