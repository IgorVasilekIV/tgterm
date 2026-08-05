from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand
from aiogram.exceptions import TelegramNetworkError
import asyncio

from src.init import START_TIME, bot, router, logger
import src.main

logger.info("Starting bot...")

async def main():
    dp = Dispatcher()
    dp.include_router(router)
    await bot.delete_webhook()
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
            break
        except TelegramNetworkError as e:
            logger.error(f"Network error occurred: {e}. Retrying in 5 seconds...")
            await asyncio.sleep(5)
        except Exception as e:
            logger.exception(f"An unexpected error occurred: {e}. Stopping.")
            break
    
    await bot.session.close()
    
if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped")