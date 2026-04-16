from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from core.scanner import Scanner
from transports.telegram.utils import safe_edit

router = Router(name="network")


def _keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🔄 Обновить", callback_data="section:network"),
        InlineKeyboardButton(text="⬅️ Назад", callback_data="back:main"),
    ]])


def _speed(bps: float) -> str:
    if bps < 1024:
        return f"{bps:.0f} B/s"
    if bps < 1024 ** 2:
        return f"{bps / 1024:.1f} KB/s"
    if bps < 1024 ** 3:
        return f"{bps / 1024 ** 2:.1f} MB/s"
    return f"{bps / 1024 ** 3:.2f} GB/s"


def _total(b: int) -> str:
    if b < 1024 ** 2:
        return f"{b / 1024:.1f} KB"
    if b < 1024 ** 3:
        return f"{b / 1024 ** 2:.1f} MB"
    return f"{b / 1024 ** 3:.2f} GB"


def _format(info) -> str:
    return (
        f"🌐 <b>Сеть</b>\n\n"
        f"⬆️ Отправка: <b>{_speed(info.bytes_sent_rate)}</b>\n"
        f"⬇️ Получение: <b>{_speed(info.bytes_recv_rate)}</b>\n\n"
        f"📊 Всего отправлено: {_total(info.total_bytes_sent)}\n"
        f"📊 Всего получено:  {_total(info.total_bytes_recv)}\n\n"
        f"🔌 Активных соединений: <b>{info.connections}</b>"
    )


@router.callback_query(F.data == "section:network")
async def network_section(callback: CallbackQuery, scanner: Scanner) -> None:
    info = await scanner.get_network()
    await safe_edit(callback.message, _format(info), _keyboard())
    await callback.answer()
