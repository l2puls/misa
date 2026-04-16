import asyncio
import math

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from core.scanner import Scanner
from transports.telegram.utils import safe_edit

router = Router(name="cpu")

BAR = 8  # ширина бара в символах


def _keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🔄 Обновить", callback_data="section:cpu"),
        InlineKeyboardButton(text="⬅️ Назад", callback_data="back:main"),
    ]])


def _bar(p: float, w: int = BAR) -> str:
    filled = round(p / 100 * w)
    return "█" * filled + "░" * (w - filled)


def _format(info) -> str:
    lines = [f"💻 <b>CPU {info.percent:.1f}% avg</b> — {info.cores} ядер\n"]

    # Ядра в две колонки чтобы не растягивать сообщение
    cores = info.per_core
    half = math.ceil(len(cores) / 2)
    rows = []
    for i in range(half):
        left = f"{i:2d} [{_bar(cores[i])}] {cores[i]:4.1f}%"
        if i + half < len(cores):
            j = i + half
            right = f"  {j:2d} [{_bar(cores[j])}] {cores[j]:4.1f}%"
        else:
            right = ""
        rows.append(left + right)

    lines.append("<code>" + "\n".join(rows) + "</code>")

    # Топ процессов — только те у кого ненулевая нагрузка
    procs = [(n, v) for n, v in info.top_processes if v > 0]
    if procs:
        lines.append("\n<b>Топ процессы:</b>")
        lines.append("<code>")
        max_name = min(max(len(n) for n, _ in procs[:6]), 18)
        for name, pct in procs[:6]:
            bar = _bar(min(pct, 100), w=6)
            lines.append(f"{name:<{max_name}}  [{bar}] {pct:5.1f}%")
        lines.append("</code>")

    return "\n".join(lines)


@router.callback_query(F.data == "section:cpu")
async def cpu_section(callback: CallbackQuery, scanner: Scanner) -> None:
    info = await scanner.get_cpu()
    await safe_edit(callback.message, _format(info), _keyboard())
    await callback.answer()


@router.message(Command("top"))
async def cmd_top(message: Message, scanner: Scanner) -> None:
    cpu_info, ram_info = await asyncio.gather(scanner.get_cpu(), scanner.get_ram())

    cpu_top = "\n".join(
        f"  {i+1}. {n:<20} {v:.1f}%" for i, (n, v) in enumerate(cpu_info.top_processes[:5])
    )
    ram_top = "\n".join(
        f"  {i+1}. {n:<20} {v:.2f} GB" for i, (n, v) in enumerate(ram_info.top_processes[:5])
    )

    await message.answer(
        f"💻 <b>Топ по CPU:</b>\n<code>{cpu_top or '  —'}</code>\n\n"
        f"🧠 <b>Топ по RAM:</b>\n<code>{ram_top or '  —'}</code>",
        parse_mode="HTML",
    )
