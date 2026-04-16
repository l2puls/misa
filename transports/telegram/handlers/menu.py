from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from core.scanner import Scanner

router = Router(name="menu")


def _bar(p: float, w: int = 8) -> str:
    filled = round(p / 100 * w)
    return "█" * filled + "░" * (w - filled)


def _icon(p: float) -> str:
    return "🟢" if p < 60 else ("🟡" if p < 85 else "🔴")


def main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💻 CPU", callback_data="section:cpu"),
            InlineKeyboardButton(text="🧠 RAM", callback_data="section:ram"),
        ],
        [
            InlineKeyboardButton(text="💾 Диск", callback_data="section:disk"),
            InlineKeyboardButton(text="🐳 Docker", callback_data="section:docker"),
        ],
        [
            InlineKeyboardButton(text="📋 Логи", callback_data="section:logs"),
            InlineKeyboardButton(text="🔔 Алерты", callback_data="section:alerts"),
        ],
        [
            InlineKeyboardButton(text="🔄 Обновить", callback_data="menu:refresh"),
        ],
    ])


async def build_menu_text(scanner: Scanner) -> str:
    cpu_pct, ram, partitions = await scanner.quick_summary()

    lines = ["🖥 <b>MISA</b> — сервер\n"]
    lines.append(f"<code>CPU  {_bar(cpu_pct)}  {cpu_pct:5.1f}%  {_icon(cpu_pct)}")
    lines.append(f"RAM  {_bar(ram.percent)}  {ram.used_gb:.1f}/{ram.total_gb:.1f} GB  {_icon(ram.percent)}")

    for p in partitions[:2]:
        label = f"HDD {p.mountpoint:<4}" if p.mountpoint != "/" else "HDD /    "
        lines.append(f"{label} {_bar(p.percent)} {p.percent:4.0f}%  {p.used_gb:.0f}/{p.total_gb:.0f}GB  {_icon(p.percent)}")

    lines.append("</code>")
    return "\n".join(lines)


@router.message(CommandStart())
async def cmd_start(message: Message, scanner: Scanner) -> None:
    text = await build_menu_text(scanner)
    await message.answer(text, reply_markup=main_keyboard(), parse_mode="HTML")
