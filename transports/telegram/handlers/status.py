import asyncio

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from core.scanner import Scanner

router = Router(name="status")


def _bar(p: float, w: int = 10) -> str:
    filled = round(p / 100 * w)
    return "█" * filled + "░" * (w - filled)


def _icon(p: float) -> str:
    return "🟢" if p < 60 else ("🟡" if p < 85 else "🔴")


@router.message(Command("status"))
async def cmd_status(message: Message, scanner: Scanner) -> None:
    cpu, ram, disk = await asyncio.gather(
        scanner.get_cpu(),
        scanner.get_ram(),
        scanner.get_disk(),
    )

    lines = [
        "📊 <b>Статус сервера</b>\n",
        f"{_icon(cpu.percent)} CPU  {_bar(cpu.percent)} {cpu.percent:.1f}%",
        f"{_icon(ram.percent)} RAM  {_bar(ram.percent)} {ram.percent:.1f}%  ({ram.used_gb:.1f}/{ram.total_gb:.1f}GB)",
    ]
    for part in disk.partitions[:3]:
        lines.append(f"{_icon(part.percent)} Disk {part.mountpoint} {_bar(part.percent)} {part.percent:.1f}%")

    await message.answer("\n".join(lines), parse_mode="HTML")
