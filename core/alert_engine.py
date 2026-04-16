import asyncio
import logging
import time
from dataclasses import dataclass

from config import Settings
from core.db import DB
from core.interfaces import AlertEvent, IAlertTransport
from core.scanner import Scanner

logger = logging.getLogger(__name__)

# Первая проверка через 30 секунд после старта, потом по расписанию
INITIAL_DELAY_SECONDS = 30


@dataclass
class _State:
    is_firing: bool = False
    last_alert_at: float = 0.0
    open_alert_id: int | None = None


class AlertEngine:
    def __init__(
        self,
        transport: IAlertTransport,
        scanner: Scanner,
        db: DB,
        settings: Settings,
    ) -> None:
        self._transport = transport
        self._scanner = scanner
        self._db = db
        self._settings = settings
        # Состояние алертов для каждой метрики: cpu, ram, disk:/path
        self._states: dict[str, _State] = {}
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self._loop(), name="alert-engine")
        logger.info("AlertEngine запущен (первая проверка через %dс)", INITIAL_DELAY_SECONDS)

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("AlertEngine остановлен")

    async def _loop(self) -> None:
        await asyncio.sleep(INITIAL_DELAY_SECONDS)
        while True:
            try:
                await self._check_all()
                await self._cleanup()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Ошибка в цикле алертов")

            interval = await self._get_interval()
            await asyncio.sleep(interval * 60)

    async def _get_interval(self) -> int:
        val = await self._db.get_setting("monitor_interval")
        try:
            return int(val) if val else self._settings.MONITOR_INTERVAL_MINUTES
        except ValueError:
            return self._settings.MONITOR_INTERVAL_MINUTES

    async def _check_all(self) -> None:
        await asyncio.gather(
            self._check_cpu(),
            self._check_ram(),
            self._check_disk(),
            return_exceptions=True,
        )

    async def _check_cpu(self) -> None:
        threshold = await self._db.get_threshold("cpu")
        if threshold is None:
            return
        info = await self._scanner.get_cpu()
        extra = " | ".join(f"{n} {v:.0f}%" for n, v in info.top_processes[:3] if v > 0)
        await self._evaluate("cpu", info.percent, threshold, extra)

    async def _check_ram(self) -> None:
        threshold = await self._db.get_threshold("ram")
        if threshold is None:
            return
        info = await self._scanner.get_ram()
        extra = " | ".join(f"{n} {v:.1f}GB" for n, v in info.top_processes[:3])
        await self._evaluate("ram", info.percent, threshold, extra)

    async def _check_disk(self) -> None:
        threshold = await self._db.get_threshold("disk")
        if threshold is None:
            return
        info = await self._scanner.get_disk()
        top = "\n".join(f"  {p} — {s:.1f}GB" for p, s in info.top_dirs[:3])
        for part in info.partitions:
            extra = f"{part.mountpoint}: {part.used_gb:.1f}/{part.total_gb:.1f} GB\n{top}"
            await self._evaluate(f"disk:{part.mountpoint}", part.percent, threshold, extra)

    async def _evaluate(self, metric: str, value: float, threshold: float, extra: str) -> None:
        state = self._states.setdefault(metric, _State())
        now = time.time()
        cooldown = self._settings.ALERT_COOLDOWN_MINUTES * 60

        if value >= threshold:
            if not state.is_firing:
                # Новый алерт — первое срабатывание
                state.is_firing = True
                state.last_alert_at = now
                state.open_alert_id = await self._db.record_alert(metric, value, threshold, now)
                await self._transport.send_alert(AlertEvent(metric, value, threshold, extra))
            elif now - state.last_alert_at >= cooldown:
                # Повторный алерт — только если прошло достаточно времени
                state.last_alert_at = now
                await self._transport.send_alert(AlertEvent(metric, value, threshold, extra))
        elif state.is_firing:
            # Метрика вернулась в норму — отправляем recovery
            state.is_firing = False
            if state.open_alert_id:
                await self._db.record_recovery(state.open_alert_id, now)
                state.open_alert_id = None
            await self._transport.send_recovery(AlertEvent(metric, value, threshold, extra))

    async def _cleanup(self) -> None:
        # Удаляем старые записи из истории алертов (старше 7 дней)
        deleted = await self._db.prune_history(keep_days=7)
        if deleted:
            logger.debug("Удалено %d устаревших записей алертов", deleted)
