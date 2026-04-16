from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class AlertEvent:
    metric: str        # 'cpu', 'ram', 'disk:/'
    value: float       # текущее значение в процентах
    threshold: float   # порог, который был превышен
    extra: str = ""    # дополнительный контекст для сообщения


@dataclass
class CPUInfo:
    percent: float
    cores: int
    per_core: list[float] = field(default_factory=list)          # нагрузка по каждому ядру
    top_processes: list[tuple[str, float]] = field(default_factory=list)  # (имя, процент)


@dataclass
class RAMInfo:
    total_gb: float
    used_gb: float
    percent: float
    top_processes: list[tuple[str, float]] = field(default_factory=list)  # (имя, гигабайты)


@dataclass
class DiskPartition:
    mountpoint: str
    total_gb: float
    used_gb: float
    percent: float


@dataclass
class DiskInfo:
    partitions: list[DiskPartition] = field(default_factory=list)
    top_dirs: list[tuple[str, float]] = field(default_factory=list)  # (путь, гигабайты)


@dataclass
class NetworkInfo:
    bytes_recv_rate: float   # байт/сек входящий трафик
    bytes_sent_rate: float   # байт/сек исходящий трафик
    total_bytes_recv: int
    total_bytes_sent: int
    connections: int


@dataclass
class ContainerInfo:
    name: str
    status: str
    image: str
    uptime: str
    is_running: bool


@dataclass
class ContainerMemStat:
    name: str
    usage_mb: float   # реальное потребление в МБ (без page cache)
    limit_gb: float   # лимит памяти контейнера в ГБ
    percent: float    # usage / limit * 100


@dataclass
class ThresholdConfig:
    metric: str
    value: float
    enabled: bool


class IAlertTransport(ABC):
    """Абстрактный транспорт для отправки алертов.
    Реализуйте этот интерфейс чтобы подключить Telegram, Discord, Slack и т.д."""

    @abstractmethod
    async def send_alert(self, event: AlertEvent) -> None: ...

    @abstractmethod
    async def send_recovery(self, event: AlertEvent) -> None: ...
