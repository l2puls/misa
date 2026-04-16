import asyncio
import logging
from datetime import datetime, timezone

from core.interfaces import ContainerInfo, ContainerMemStat

logger = logging.getLogger(__name__)


def _parse_uptime(started_at: str) -> str:
    """Переводит ISO-время запуска контейнера в читаемый аптайм."""
    try:
        started = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
        delta = datetime.now(timezone.utc) - started
        total = int(delta.total_seconds())
        days, rem = divmod(total, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, _ = divmod(rem, 60)
        if days:
            return f"{days}д {hours}ч"
        if hours:
            return f"{hours}ч {minutes}м"
        return f"{minutes}м"
    except Exception:
        return "—"


class DockerInspector:
    def __init__(self) -> None:
        self._client = None

    def _get_client(self):
        if self._client is None:
            import docker  # ленивый импорт — docker может не быть установлен
            self._client = docker.from_env()
        return self._client

    async def get_containers(self) -> list[ContainerInfo]:
        return await asyncio.to_thread(self._containers_sync)

    def _containers_sync(self) -> list[ContainerInfo]:
        try:
            client = self._get_client()
            containers = client.containers.list(all=True)
            result: list[ContainerInfo] = []
            for c in containers:
                attrs = c.attrs or {}
                state = attrs.get("State", {})
                started_at = state.get("StartedAt", "")
                is_running = state.get("Running", False)
                uptime = _parse_uptime(started_at) if is_running else "—"
                image_tags = c.image.tags if c.image and c.image.tags else []
                image_name = image_tags[0] if image_tags else "unknown"
                result.append(ContainerInfo(
                    name=c.name,
                    status=c.status,
                    image=image_name,
                    uptime=uptime,
                    is_running=is_running,
                ))
            return result
        except Exception as e:
            logger.warning("Docker недоступен: %s", e)
            return []

    async def get_mem_stats(self) -> list[ContainerMemStat]:
        """Возвращает потребление памяти по каждому запущенному контейнеру.
        Аналог: docker stats --no-stream"""
        return await asyncio.to_thread(self._mem_stats_sync)

    def _mem_stats_sync(self) -> list[ContainerMemStat]:
        try:
            client = self._get_client()
            containers = client.containers.list()  # только запущенные
            result: list[ContainerMemStat] = []
            for c in containers:
                try:
                    raw = c.stats(stream=False)
                    mem = raw.get("memory_stats", {})
                    usage = mem.get("usage", 0)
                    limit = mem.get("limit", 0)
                    if limit == 0:
                        continue

                    # Docker CLI вычитает page cache из usage (как делает docker stats)
                    # cgroups v1: stats.cache, cgroups v2: stats.inactive_file
                    mem_stats = mem.get("stats", {})
                    cache = mem_stats.get("cache", mem_stats.get("inactive_file", 0))
                    real_usage = max(0, usage - cache)

                    percent = real_usage / limit * 100
                    result.append(ContainerMemStat(
                        name=c.name,
                        usage_mb=real_usage / 1024 ** 2,
                        limit_gb=limit / 1024 ** 3,
                        percent=percent,
                    ))
                except Exception:
                    pass
            return sorted(result, key=lambda x: x.usage_mb, reverse=True)
        except Exception as e:
            logger.warning("Не удалось получить docker stats: %s", e)
            return []

    async def is_available(self) -> bool:
        try:
            client = self._get_client()
            await asyncio.to_thread(client.ping)
            return True
        except Exception:
            return False
