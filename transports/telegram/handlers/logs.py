from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from core.scanner import Scanner
from transports.telegram.utils import safe_edit

router = Router(name="logs")

# Оставляем запас на HTML-теги вокруг текста
_MAX_LOG = 3900


def _keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🔄 Обновить", callback_data="section:logs"),
        InlineKeyboardButton(text="⬅️ Назад", callback_data="back:main"),
    ]])


@router.callback_query(F.data == "section:logs")
async def logs_section(callback: CallbackQuery, scanner: Scanner) -> None:
    await callback.answer("Читаю логи…")
    raw = await scanner.get_logs(lines=50)
    snippet = raw[-_MAX_LOG:] if len(raw) > _MAX_LOG else raw
    await safe_edit(callback.message, f"📋 <b>Последние логи</b>\n\n<pre>{snippet}</pre>", _keyboard())
