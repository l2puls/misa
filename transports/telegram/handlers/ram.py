import asyncio

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from core.docker_inspector import DockerInspector
from core.interfaces import ContainerMemStat, RAMInfo
from core.scanner import Scanner
from transports.telegram.utils import safe_edit

router = Router(name="ram")

BAR_MAIN = 16   # ширина главного бара RAM
BAR_PROC = 8    # ширина бара процессов
BAR_DOCK = 6    # ширина бара Docker-контейнеров


def _keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🔄 Обновить", callback_data="section:ram"),
        InlineKeyboardButton(text="⬅️ Назад", callback_data="back:main"),
    ]])


def _bar(p: float, w: int) -> str:
    filled = round(min(p, 100) / 100 * w)
    return "█" * filled + "░" * (w - filled)


def _icon(p: float) -> str:
    return "🟢" if p < 60 else ("🟡" if p < 85 else "🔴")


def _fmt_mb(mb: float) -> str:
    if mb >= 1024:
        return f"{mb / 1024:.2f} GB"
    return f"{mb:.0f} MB"


def _format(ram: RAMInfo, docker_stats: list[ContainerMemStat]) -> str:
    lines = [
        f"🧠 <b>RAM  {ram.used_gb:.1f} / {ram.total_gb:.1f} GB</b>  {_icon(ram.percent)}\n",
        f"<code>[{_bar(ram.percent, BAR_MAIN)}]  {ram.percent:.1f}%   "
        f"свободно: {ram.total_gb - ram.used_gb:.1f} GB</code>",
    ]

    # Топ процессов с барами — процент считаем от общего объёма RAM
    procs = [(n, v) for n, v in ram.top_processes if v > 0]
    if procs:
        lines.append("\n<b>Топ процессы:</b>")
        lines.append("<code>")
        max_name = min(max(len(n) for n, _ in procs[:7]), 20)
        for name, gb in procs[:7]:
            pct = gb / ram.total_gb * 100
            lines.append(
                f"{name:<{max_name}}  [{_bar(pct, BAR_PROC)}]  "
                f"{gb:5.2f} GB  {pct:5.1f}%"
            )
        lines.append("</code>")

    # Docker-секция — аналог docker stats
    if docker_stats:
        lines.append("\n<b>🐳 Docker:</b>")
        lines.append("<code>")
        # Длина самого длинного имени, но не больше 24
        max_name = min(max(len(c.name) for c in docker_stats), 24)
        for c in docker_stats:
            lines.append(
                f"{c.name:<{max_name}}  [{_bar(c.percent, BAR_DOCK)}]  "
                f"{_fmt_mb(c.usage_mb):>8} / {c.limit_gb:.1f}GB   {c.percent:5.2f}%"
            )
        lines.append("</code>")
    elif docker_stats is not None:
        lines.append("\n<i>🐳 Docker: нет запущенных контейнеров</i>")

    return "\n".join(lines)


@router.callback_query(F.data == "section:ram")
async def ram_section(callback: CallbackQuery, scanner: Scanner, docker_inspector: DockerInspector) -> None:
    ram_info, docker_stats = await asyncio.gather(
        scanner.get_ram(),
        docker_inspector.get_mem_stats(),
    )
    await safe_edit(callback.message, _format(ram_info, docker_stats), _keyboard())
    await callback.answer()
