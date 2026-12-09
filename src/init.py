from aiogram import Bot, Router, BaseMiddleware
from typing import Any, Awaitable, Callable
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

# Access
_raw_allowed_ids = os.getenv("ALLOWED_IDS", "").strip()
STAFF = [
    int(user_id.strip())
    for user_id in _raw_allowed_ids.split(",")
    if user_id.strip()
]
OWNER = STAFF[0] if STAFF else None

# logger
logger.remove()
logger.add(sys.stderr, level="INFO")
os.makedirs("logs", exist_ok=True)
logger.add("logs/bot_{time}.txt", level="DEBUG", rotation="10 MB", retention="7 days", compression="zip")

# uptime
START_TIME = psutil.Process().create_time()


# Middleware            # hi codex
class AccessMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Any, dict[str, Any]], Awaitable[Any]],
        event: Any,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        
        if not STAFF or (user and user.id in STAFF):
            return await handler(event, data)
        
        if hasattr(event, "answer"):
            await event.answer("fuck off.")
        return None
    

router.message.middleware(AccessMiddleware())
router.callback_query.middleware(AccessMiddleware())
router.inline_query.middleware(AccessMiddleware())
router.chosen_inline_result.middleware(AccessMiddleware())