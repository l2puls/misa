import asyncio
import logging
import sys

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import settings
from core.alert_engine import AlertEngine
from core.db import DB
from core.docker_inspector import DockerInspector
from core.scanner import Scanner
from transports.telegram.bot import TelegramAlertTransport, create_bot
from transports.telegram.router import setup_dispatcher


def configure_logging() -> None:
    logging.basicConfig(
        level=settings.LOG_LEVEL,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )


async def main() -> None:
    configure_logging()
    logger = logging.getLogger("misa")
    logger.info("Запуск MISA")

    db = DB(settings.DB_PATH)
    await db.init()

    # Записываем дефолтные пороги если база только что создана
    for metric, default in (
        ("cpu", settings.DEFAULT_CPU_THRESHOLD),
        ("ram", settings.DEFAULT_RAM_THRESHOLD),
        ("disk", settings.DEFAULT_DISK_THRESHOLD),
    ):
        if await db.get_threshold(metric) is None:
            await db.set_threshold(metric, default, enabled=True)

    scanner = Scanner()
    docker_inspector = DockerInspector()
    bot = create_bot(settings)
    chat_ids = settings.chat_ids()
    transport = TelegramAlertTransport(bot, chat_ids)

    dp = Dispatcher(storage=MemoryStorage())

    # Пробрасываем зависимости в хендлеры через workflow_data диспетчера
    dp["scanner"] = scanner
    dp["docker_inspector"] = docker_inspector
    dp["db"] = db

    setup_dispatcher(dp, chat_ids)

    alert_engine = AlertEngine(transport, scanner, db, settings)
    alert_engine.start()

    logger.info("Бот запущен. Разрешённые чаты: %s", chat_ids)

    # Сбрасываем вебхук (если был) и накопившиеся апдейты
    await bot.delete_webhook(drop_pending_updates=True)

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await alert_engine.stop()
        await bot.session.close()
        logger.info("MISA остановлена")


if __name__ == "__main__":
    asyncio.run(main())
