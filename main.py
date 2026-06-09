import asyncio
from aiogram import Bot, Dispatcher
from config import TOKEN
from handlers.routes import router, load_heroes



dp = Dispatcher()
dp.include_router(router)


async def main():
    bot = Bot(token=TOKEN)

    await load_heroes()

    print('start..')


    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())