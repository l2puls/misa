from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from core.docker_inspector import DockerInspector
from transports.telegram.utils import safe_edit

router = Router(name="docker")


def _keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🔄 Обновить", callback_data="section:docker"),
        InlineKeyboardButton(text="⬅️ Назад", callback_data="back:main"),
    ]])


def _status_icon(c) -> str:
    if c.is_running:
        return "🟢"
    return "🔴" if c.status in ("exited", "dead") else "🟡"


def _format(containers) -> str:
    if not containers:
        return "🐳 Docker недоступен или контейнеры не найдены"

    running = sum(1 for c in containers if c.is_running)
    lines = [f"🐳 <b>Docker: {running}/{len(containers)} запущено</b>\n"]
    for c in containers:
        uptime = f" ⏱ {c.uptime}" if c.is_running else ""
        lines.append(f"{_status_icon(c)} <code>{c.name}</code> [{c.status}]{uptime}")
        lines.append(f"   📦 {c.image}")
    return "\n".join(lines)


@router.callback_query(F.data == "section:docker")
async def docker_section(callback: CallbackQuery, docker_inspector: DockerInspector) -> None:
    await callback.answer("Запрашиваю Docker…")
    containers = await docker_inspector.get_containers()
    await safe_edit(callback.message, _format(containers), _keyboard())
