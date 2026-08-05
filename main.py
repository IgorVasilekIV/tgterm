from dotenv import load_dotenv
import os
from loguru import logger

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand
from aiogram.exceptions import TelegramNetworkError
import asyncio

from router import router

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is not set in the environment variables")

logger.remove()
logger.add(sys.stderr, level="INFO")
os.makedirs("logs", exist_ok=True)
logger.add("logs/bot_{time}.txt", level="DEBUG", rotation="10 MB", retention="7 days", compression="zip")

bot = Bot(token=BOT_TOKEN)

logger.info("Starting bot...")

async def main():
    dp = Dispatcher()
    dp.include_router(router)
    bot.delete_webhook()
    await bot.delete_my_commands()
    
    commands = [
        BotCommand(command="start", description="Start the bot"),
        BotCommand(command="help", description="Get help information"),
        BotCommand(command="terminal", description="Access the terminal"),
    ]
    await bot.set_my_commands(commands, language_code="en")
    
    while True:
        try:
            await dp.start_polling(bot)
        except TelegramNetworkError as e:
            logger.error(f"Network error occurred: {e}. Retrying in 5 seconds...")
            await asyncio.sleep(5)
        except Exception as e:
            logger.exception(f"An unexpected error occurred: {e}. Retrying in 10 seconds...")
            await asyncio.sleep(10)
    
    await bot.session.close()
    
if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped")