from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup, Message


async def safe_edit(msg: Message, text: str, keyboard: InlineKeyboardMarkup | None = None) -> None:
    """edit_text that silently swallows 'message is not modified' errors."""
    try:
        await msg.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
    except TelegramBadRequest as e:
        if "not modified" not in str(e).lower():
            raise
