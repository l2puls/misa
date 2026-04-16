import re

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from core.db import DB
from transports.telegram.utils import safe_edit

router = Router(name="alerts")

_METRICS = ("cpu", "ram", "disk")
# Делим пресеты на две строки — иначе кнопки не влезают на экран
_PRESETS_ROW1 = (60, 70, 80)
_PRESETS_ROW2 = (85, 90, 95)


def _alerts_keyboard(thresholds: dict) -> InlineKeyboardMarkup:
    rows = []
    for metric in _METRICS:
        cfg = thresholds.get(metric)
        val = f"{cfg.value:.0f}%" if cfg else "—"
        icon = "✅" if (cfg and cfg.enabled) else "❌"
        rows.append([
            InlineKeyboardButton(text=f"{metric.upper()}: {val} {icon}", callback_data=f"alert_toggle:{metric}")
        ])
        rows.append([
            InlineKeyboardButton(text=str(v), callback_data=f"alert_set:{metric}:{v}")
            for v in _PRESETS_ROW1
        ])
        rows.append([
            *[InlineKeyboardButton(text=str(v), callback_data=f"alert_set:{metric}:{v}") for v in _PRESETS_ROW2],
            InlineKeyboardButton(text="Выкл", callback_data=f"alert_disable:{metric}"),
        ])

    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _render(db: DB) -> tuple[str, InlineKeyboardMarkup]:
    thresholds = await db.get_all_thresholds()
    lines = ["🔔 <b>Настройки алертов</b>\n"]
    for metric in _METRICS:
        cfg = thresholds.get(metric)
        if cfg:
            state = "вкл" if cfg.enabled else "выкл"
            lines.append(f"  {metric.upper()}: {cfg.value:.0f}% [{state}]")
        else:
            lines.append(f"  {metric.upper()}: не задан")
    lines.append("\n<i>/set_alert cpu 80  /set_alert interval 5</i>")
    return "\n".join(lines), _alerts_keyboard(thresholds)


@router.callback_query(F.data == "section:alerts")
async def alerts_callback(callback: CallbackQuery, db: DB) -> None:
    text, kb = await _render(db)
    await safe_edit(callback.message, text, kb)
    await callback.answer()


@router.callback_query(F.data.startswith("alert_set:"))
async def alert_set_callback(callback: CallbackQuery, db: DB) -> None:
    _, metric, value_str = callback.data.split(":")
    value = float(value_str)
    await db.set_threshold(metric, value, enabled=True)
    text, kb = await _render(db)
    await safe_edit(callback.message, text, kb)
    await callback.answer(f"✅ {metric.upper()} → {value:.0f}%")


@router.callback_query(F.data.startswith("alert_toggle:"))
async def alert_toggle_callback(callback: CallbackQuery, db: DB) -> None:
    metric = callback.data.split(":")[1]
    new_state = await db.toggle_threshold(metric)
    text, kb = await _render(db)
    await safe_edit(callback.message, text, kb)
    await callback.answer("Включён" if new_state else "Отключён")


@router.callback_query(F.data.startswith("alert_disable:"))
async def alert_disable_callback(callback: CallbackQuery, db: DB) -> None:
    metric = callback.data.split(":")[1]
    await db.set_threshold(metric, 100.0, enabled=False)
    text, kb = await _render(db)
    await safe_edit(callback.message, text, kb)
    await callback.answer(f"🔕 {metric.upper()} отключён")


@router.message(Command("alerts"))
async def cmd_alerts(message: Message, db: DB) -> None:
    text, kb = await _render(db)
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


@router.message(Command("set_alert"))
async def cmd_set_alert(message: Message, db: DB) -> None:
    if not message.text:
        return
    parts = message.text.strip().split()
    if len(parts) != 3:
        await message.answer("Использование: /set_alert cpu 80  |  /set_alert interval 5")
        return

    _, metric, value_str = parts
    metric = metric.lower()

    if not re.fullmatch(r"\d+(\.\d+)?", value_str):
        await message.answer("Значение должно быть числом")
        return

    value = float(value_str)

    if metric == "interval":
        if not 1 <= value <= 1440:
            await message.answer("Интервал от 1 до 1440 минут")
            return
        await db.set_setting("monitor_interval", str(int(value)))
        await message.answer(f"✅ Интервал мониторинга: {int(value)} мин")
        return

    if metric not in _METRICS:
        await message.answer(f"Доступные метрики: {', '.join(_METRICS)}, interval")
        return

    if not 0 < value <= 100:
        await message.answer("Порог от 1 до 100%")
        return

    await db.set_threshold(metric, value, enabled=True)
    await message.answer(f"✅ {metric.upper()} порог: {value:.0f}%")
