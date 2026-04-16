import logging

from aiogram import BaseMiddleware, Dispatcher, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, ErrorEvent, Message, TelegramObject

from core.scanner import Scanner
from transports.telegram.handlers import alerts, cpu, disk, docker_info, logs, menu, ram, status

logger = logging.getLogger(__name__)


class WhitelistMiddleware(BaseMiddleware):
    def __init__(self, allowed_ids: list[int]) -> None:
        self._allowed = set(allowed_ids)

    async def __call__(self, handler, event: TelegramObject, data: dict):
        chat_id = None
        if isinstance(event, Message):
            chat_id = event.chat.id
        elif isinstance(event, CallbackQuery) and event.message:
            chat_id = event.message.chat.id

        if chat_id is not None and chat_id not in self._allowed:
            logger.warning("Blocked chat_id=%s", chat_id)
            return

        return await handler(event, data)


def _nav_router() -> Router:
    r = Router(name="nav")

    @r.callback_query(F.data == "back:main")
    async def back_to_main(callback: CallbackQuery, scanner: Scanner) -> None:
        from transports.telegram.handlers.menu import build_menu_text, main_keyboard
        from transports.telegram.utils import safe_edit

        text = await build_menu_text(scanner)
        await safe_edit(callback.message, text, main_keyboard())
        await callback.answer()

    @r.callback_query(F.data == "menu:refresh")
    async def menu_refresh(callback: CallbackQuery, scanner: Scanner) -> None:
        from transports.telegram.handlers.menu import build_menu_text, main_keyboard
        from transports.telegram.utils import safe_edit

        text = await build_menu_text(scanner)
        await safe_edit(callback.message, text, main_keyboard())
        await callback.answer("Обновлено")

    return r


def setup_dispatcher(dp: Dispatcher, allowed_chat_ids: list[int]) -> None:
    dp.message.middleware(WhitelistMiddleware(allowed_chat_ids))
    dp.callback_query.middleware(WhitelistMiddleware(allowed_chat_ids))

    @dp.errors()
    async def error_handler(event: ErrorEvent) -> bool:
        exc = event.exception
        # Устаревший callback (бот был недоступен, Telegram накопил старые нажатия)
        if isinstance(exc, TelegramBadRequest) and "query is too old" in str(exc):
            logger.debug("Устаревший callback проигнорирован: %s", exc)
            return True
        logger.error("Необработанная ошибка: %s", exc, exc_info=exc)
        return True

    dp.include_routers(
        menu.router,
        cpu.router,
        ram.router,
        disk.router,
        docker_info.router,
        logs.router,
        alerts.router,
        status.router,
        _nav_router(),
    )
