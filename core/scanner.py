import asyncio
import os
import time
from typing import Any, Optional

import psutil

from core.interfaces import CPUInfo, DiskInfo, DiskPartition, NetworkInfo, RAMInfo

# Если бот запущен в Docker, хост смонтирован сюда — используем для du
HOST_ROOT = os.environ.get("HOST_ROOT", "/")


def _to_gb(b: int | float) -> float:
    return round(b / 1024 ** 3, 2)


class Scanner:
    def __init__(self) -> None:
        self._net_prev: Optional[Any] = None
        self._net_prev_time: float = 0.0

    # ── CPU ──────────────────────────────────────────────────────────────────

    async def get_cpu(self) -> CPUInfo:
        return await asyncio.to_thread(self._cpu_sync)

    def _cpu_sync(self) -> CPUInfo:
        cores = psutil.cpu_count(logical=True) or 1

        # Первый проход инициализирует счётчики процессов, без него всё вернёт 0
        for p in psutil.process_iter(["cpu_percent"]):
            pass
        time.sleep(0.5)

        percent = psutil.cpu_percent()
        per_core = psutil.cpu_percent(percpu=True)

        procs = []
        for p in psutil.process_iter(["name", "cpu_percent"]):
            try:
                name = p.info.get("name") or "?"
                cpu = p.info.get("cpu_percent") or 0.0
                procs.append((name, cpu))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        top = sorted(procs, key=lambda x: x[1], reverse=True)[:8]
        return CPUInfo(percent=percent, cores=cores, per_core=per_core, top_processes=top)

    # ── Быстрая сводка для главного меню (без итерации процессов) ────────────

    async def quick_summary(self) -> tuple[float, RAMInfo, list[DiskPartition]]:
        return await asyncio.to_thread(self._quick_summary_sync)

    def _quick_summary_sync(self) -> tuple[float, RAMInfo, list[DiskPartition]]:
        cpu = psutil.cpu_percent(interval=0.2)
        vm = psutil.virtual_memory()
        ram = RAMInfo(
            total_gb=_to_gb(vm.total),
            used_gb=_to_gb(vm.used),
            percent=vm.percent,
            top_processes=[],
        )
        return cpu, ram, self._disk_partitions_sync()

    # ── RAM ──────────────────────────────────────────────────────────────────

    async def get_ram(self) -> RAMInfo:
        return await asyncio.to_thread(self._ram_sync)

    def _ram_sync(self) -> RAMInfo:
        vm = psutil.virtual_memory()
        procs = []
        for p in psutil.process_iter(["name", "memory_info"]):
            try:
                mi = p.info.get("memory_info")
                if mi:
                    procs.append((p.info.get("name") or "?", _to_gb(mi.rss)))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        top = sorted(procs, key=lambda x: x[1], reverse=True)[:8]
        return RAMInfo(
            total_gb=_to_gb(vm.total),
            used_gb=_to_gb(vm.used),
            percent=vm.percent,
            top_processes=top,
        )

    # ── Диск ─────────────────────────────────────────────────────────────────

    async def get_disk(self) -> DiskInfo:
        partitions = await asyncio.to_thread(self._disk_partitions_sync)
        top_dirs = await self._top_dirs()
        return DiskInfo(partitions=partitions, top_dirs=top_dirs)

    # Типы файловых систем, которые не нужно показывать
    _SKIP_FS = {"squashfs", "tmpfs", "devtmpfs", "overlay", "overlayfs"}

    def _disk_partitions_sync(self) -> list[DiskPartition]:
        result = []
        seen: set[str] = set()
        host = HOST_ROOT.rstrip("/")

        for part in psutil.disk_partitions(all=False):
            if part.fstype in self._SKIP_FS:
                continue
            # snap-пакеты монтируются через loop-устройства — пропускаем
            if part.device.startswith("/dev/loop"):
                continue
            if "/snap/" in part.mountpoint:
                continue
            real_mount = part.mountpoint
            if real_mount in seen:
                continue
            seen.add(real_mount)

            # Убираем префикс HOST_ROOT чтобы показывать реальные пути хоста
            display = real_mount[len(host):] or "/" if (host and real_mount.startswith(host)) else real_mount

            try:
                usage = psutil.disk_usage(real_mount)
                if usage.total == 0:
                    continue
                result.append(DiskPartition(
                    mountpoint=display,
                    total_gb=_to_gb(usage.total),
                    used_gb=_to_gb(usage.used),
                    percent=usage.percent,
                ))
            except (PermissionError, OSError):
                pass
        return sorted(result, key=lambda x: x.mountpoint)

    async def _top_dirs(self) -> list[tuple[str, float]]:
        scan_path = HOST_ROOT
        try:
            proc = await asyncio.create_subprocess_exec(
                "du", "-x", "--max-depth=2", scan_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=15)
            dirs = []
            for line in stdout.decode("utf-8", errors="replace").strip().splitlines():
                parts = line.split("\t", 1)
                if len(parts) != 2:
                    continue
                try:
                    size_gb = int(parts[0]) / 1024 ** 2
                    path = parts[1]
                    if path != scan_path:
                        # Убираем PREFIX хоста из пути для отображения
                        display = path.replace(HOST_ROOT.rstrip("/"), "", 1) or "/"
                        dirs.append((display, round(size_gb, 2)))
                except ValueError:
                    pass
            return sorted(dirs, key=lambda x: x[1], reverse=True)[:8]
        except Exception:
            return []

    # ── Сеть ─────────────────────────────────────────────────────────────────

    async def get_network(self) -> NetworkInfo:
        return await asyncio.to_thread(self._network_sync)

    def _network_sync(self) -> NetworkInfo:
        now = time.monotonic()
        current = psutil.net_io_counters()

        recv_rate = sent_rate = 0.0
        if self._net_prev is not None:
            elapsed = now - self._net_prev_time
            if elapsed > 0:
                recv_rate = (current.bytes_recv - self._net_prev.bytes_recv) / elapsed
                sent_rate = (current.bytes_sent - self._net_prev.bytes_sent) / elapsed

        self._net_prev = current
        self._net_prev_time = now

        try:
            conns = len(psutil.net_connections())
        except Exception:
            conns = 0

        return NetworkInfo(
            bytes_recv_rate=max(0.0, recv_rate),
            bytes_sent_rate=max(0.0, sent_rate),
            total_bytes_recv=current.bytes_recv,
            total_bytes_sent=current.bytes_sent,
            connections=conns,
        )

    # ── Логи ─────────────────────────────────────────────────────────────────

    async def get_logs(self, lines: int = 50) -> str:
        # Внутри Docker journalctl не видит журнал по machine-id контейнера,
        # поэтому явно указываем директорию примонтированного хост-журнала.
        journal_dirs = ["/run/log/journal", "/var/log/journal"]
        for jdir in journal_dirs:
            try:
                proc = await asyncio.create_subprocess_exec(
                    "journalctl", "-D", jdir, "-n", str(lines),
                    "--no-pager", "-o", "short",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
                text = stdout.decode("utf-8", errors="replace").strip()
                # journalctl пишет "-- No entries --" когда ничего не нашёл
                if text and "No entries" not in text:
                    return text
            except Exception:
                pass

        # Фолбэк: читаем syslog напрямую (хост через /host, или локальный)
        for syslog_path in ("/host/var/log/syslog", "/var/log/syslog",
                            "/host/var/log/messages", "/var/log/messages"):
            try:
                proc = await asyncio.create_subprocess_exec(
                    "tail", "-n", str(lines), syslog_path,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
                text = stdout.decode("utf-8", errors="replace").strip()
                if text:
                    return text
            except Exception:
                pass

        return "Логи недоступны"
