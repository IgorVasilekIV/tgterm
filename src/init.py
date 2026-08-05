from aiogram import Bot, Router
import os
from dotenv import load_dotenv
from loguru import logger
import psutil
import sys

load_dotenv()

# aiogram
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is not set in the environment variables")
bot = Bot(token=BOT_TOKEN)

router = Router()

# logger
logger.remove()
logger.add(sys.stderr, level="INFO")
os.makedirs("logs", exist_ok=True)
logger.add("logs/bot_{time}.txt", level="DEBUG", rotation="10 MB", retention="7 days", compression="zip")

# uptime
START_TIME = psutil.Process().create_time()
