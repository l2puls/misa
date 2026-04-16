import logging

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode

from config import Settings
from core.interfaces import AlertEvent, IAlertTransport

logger = logging.getLogger(__name__)

_METRIC_LABELS = {
    "cpu": "CPU",
    "ram": "RAM",
}


def _metric_label(metric: str) -> str:
    if metric in _METRIC_LABELS:
        return _METRIC_LABELS[metric]
    if metric.startswith("disk:"):
        return f"Disk {metric[5:]}"
    return metric.upper()


def _format_alert(event: AlertEvent) -> str:
    label = _metric_label(event.metric)
    lines = [
        f"⚠️ <b>MISA ALERT: {label}</b>",
        f"Использование: <b>{event.value:.1f}%</b> (порог: {event.threshold:.0f}%)",
    ]
    if event.extra:
        lines.append(event.extra)
    return "\n".join(lines)


def _format_recovery(event: AlertEvent) -> str:
    label = _metric_label(event.metric)
    return (
        f"✅ <b>MISA RECOVERY: {label}</b>\n"
        f"Вернулся в норму: <b>{event.value:.1f}%</b> (порог: {event.threshold:.0f}%)"
    )


class TelegramAlertTransport(IAlertTransport):
    def __init__(self, bot: Bot, chat_ids: list[int]) -> None:
        self._bot = bot
        self._chat_ids = chat_ids

    async def send_alert(self, event: AlertEvent) -> None:
        text = _format_alert(event)
        for chat_id in self._chat_ids:
            try:
                await self._bot.send_message(chat_id, text, parse_mode=ParseMode.HTML)
            except Exception as e:
                logger.error("Не удалось отправить алерт в чат %s: %s", chat_id, e)

    async def send_recovery(self, event: AlertEvent) -> None:
        text = _format_recovery(event)
        for chat_id in self._chat_ids:
            try:
                await self._bot.send_message(chat_id, text, parse_mode=ParseMode.HTML)
            except Exception as e:
                logger.error("Не удалось отправить recovery в чат %s: %s", chat_id, e)


def create_bot(settings: Settings) -> Bot:
    if settings.PROXY_URL:
        logger.info("Используем прокси: %s", settings.PROXY_URL.split("@")[-1])
        # AiohttpSession принимает proxy= строкой и сам строит ProxyConnector через aiohttp-socks
        return Bot(token=settings.TELEGRAM_BOT_TOKEN, session=AiohttpSession(proxy=settings.PROXY_URL))
    return Bot(token=settings.TELEGRAM_BOT_TOKEN)
