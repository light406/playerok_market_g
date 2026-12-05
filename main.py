import asyncio
import logging
import uvicorn

from api import app
from bot import create_bot_and_dispatcher
from config import settings
from database import init_db
from ton_watcher import poll_ton_deposits

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("playerok_market")


async def run_all() -> None:
    init_db()

    server_config = uvicorn.Config(
        app=app,
        host=settings.HOST,
        port=settings.PORT,
        log_level="info",
    )
    server = uvicorn.Server(server_config)

    tasks = [asyncio.create_task(server.serve())]

    if settings.BOT_TOKEN:
        bot, dp = create_bot_and_dispatcher()
        tasks.append(asyncio.create_task(dp.start_polling(bot)))
        tasks.append(asyncio.create_task(poll_ton_deposits()))
        logger.info("Telegram bot polling and TON watcher started.")
    else:
        logger.warning("BOT_TOKEN is not set — running Mini App + API server in web-only mode.")

    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(run_all())
