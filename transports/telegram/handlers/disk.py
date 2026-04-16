from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from core.scanner import Scanner
from transports.telegram.utils import safe_edit

router = Router(name="disk")


def _keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🔄 Обновить", callback_data="section:disk"),
        InlineKeyboardButton(text="⬅️ Назад", callback_data="back:main"),
    ]])


def _icon(p: float) -> str:
    return "🟢" if p < 70 else ("🟡" if p < 85 else "🔴")


def _bar(p: float, w: int = 10) -> str:
    filled = round(p / 100 * w)
    return "█" * filled + "░" * (w - filled)


def _format(info) -> str:
    if not info.partitions:
        return "💾 Нет данных о дисках"

    lines = ["💾 <b>Диски</b>\n"]
    for part in info.partitions:
        icon = _icon(part.percent)
        warn = " ⚠️" if part.percent >= 85 else ""
        lines.append(
            f"{icon} <b>{part.mountpoint}</b>{warn}\n"
            f"<code>{_bar(part.percent)}  {part.percent:.0f}%  "
            f"{part.used_gb:.1f} / {part.total_gb:.1f} GB</code>"
        )

    if info.top_dirs:
        lines.append("\n📁 <b>Топ папок:</b>")
        lines.append("<code>")
        for path, size_gb in info.top_dirs[:6]:
            lines.append(f"  {path:<30}  {size_gb:6.1f} GB")
        lines.append("</code>")

    return "\n".join(lines)


@router.callback_query(F.data == "section:disk")
async def disk_section(callback: CallbackQuery, scanner: Scanner) -> None:
    await callback.answer("Сканирую диск…")
    info = await scanner.get_disk()
    await safe_edit(callback.message, _format(info), _keyboard())
