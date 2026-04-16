# MISA

**Механизм Инфраструктурного Сканирования и Алертов**

Telegram-бот для мониторинга Linux-сервера в реальном времени. Запускается прямо на сервере, за которым следит — показывает нагрузку на CPU, RAM, диски, Docker-контейнеры и логи. Присылает алерты когда что-то идёт не так, и сообщает когда всё вернулось в норму.

---

## Что умеет

**Главное меню** показывает живую сводку сразу при открытии:

```
🖥 MISA — сервер

CPU  ████░░░░   4.2%  🟢
RAM  ██░░░░░░   3.1/16.0 GB  🟢
HDD /    ████████  45%  112/250GB  🟡
```

**Разделы меню:**

- `💻 CPU` — средняя нагрузка, загрузка каждого ядра отдельно, топ процессов с барами
- `🧠 RAM` — сколько занято, топ процессов по потреблению памяти
- `💾 Диск` — занятость разделов, топ самых тяжёлых папок
- `🐳 Docker` — список контейнеров, статус, время работы
- `📋 Логи` — последние 50 строк из journalctl
- `🔔 Алерты` — настройка порогов прямо кнопками

**Алерты:**

Бот сам следит за нагрузкой в фоне и пишет в чат когда что-то превышает порог:

```
⚠️ MISA ALERT: Disk /
Использование: 94% (порог: 85%)
/: 94.2 / 100.0 GB
  /var/lib/docker  — 31.2GB
  /var/log         —  5.1GB
```

И отдельно сообщает когда ситуация нормализовалась:

```
✅ MISA RECOVERY: Disk /
Вернулся в норму: 71.0% (порог: 85%)
```

---

## Быстрый старт

### 1. Получить токен бота

Напишите [@BotFather](https://t.me/BotFather) в Telegram:

```
/newbot
```

Скопируйте токен — он выглядит так: `1234567890:AABBCCDDEEFFaabbccddeeff`

### 2. Узнать свой chat ID

Напишите [@userinfobot](https://t.me/userinfobot) — он пришлёт ваш числовой ID.

### 3. Создать .env

```bash
cp .env.example .env
nano .env
```

Минимальная конфигурация:

```env
TELEGRAM_BOT_TOKEN=ваш_токен_от_BotFather
ALLOWED_CHAT_IDS=ваш_chat_id
```

Если нужно разрешить несколько пользователей — перечислите через запятую:

```env
ALLOWED_CHAT_IDS=123456789,987654321
```

### 4. Запустить

```bash
docker compose up -d
```

Посмотреть логи:

```bash
docker compose logs -f
```

Остановить:

```bash
docker compose down
```

> Без Docker — см. раздел [Запуск без Docker](#запуск-без-docker) ниже.

---

## Команды

| Команда | Что делает |
|---|---|
| `/start` | Открыть главное меню с живой сводкой |
| `/status` | Быстрая текстовая сводка CPU / RAM / Disk |
| `/top` | Топ-5 процессов по CPU и RAM |
| `/alerts` | Показать настройки алертов |
| `/set_alert cpu 80` | Установить порог CPU на 80% |
| `/set_alert ram 85` | Установить порог RAM на 85% |
| `/set_alert disk 90` | Установить порог диска на 90% |
| `/set_alert interval 5` | Проверять каждые 5 минут |

---

## Настройка алертов

Пороги можно менять двумя способами:

**Через меню** — откройте `🔔 Алерты`, там кнопки с готовыми значениями (60 / 70 / 80 / 85 / 90 / 95%) для каждой метрики. Нажал — сохранилось.

**Через команду:**

```
/set_alert cpu 80
/set_alert ram 90
/set_alert disk 85
/set_alert interval 10
```

**Как работают алерты:**

1. Бот запускается и через 30 секунд делает первую проверку
2. Дальше проверяет каждые N минут (по умолчанию 5)
3. Если метрика превысила порог — присылает алерт
4. Повторный алерт по той же метрике — не раньше чем через 30 минут (антиспам)
5. Как только метрика вернулась в норму — присылает recovery-сообщение
6. История алертов хранится в SQLite и автоматически чистится раз в 7 дней

---

## Конфигурация

Все настройки через `.env` файл:

| Переменная | По умолчанию | Описание |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | — | Токен от @BotFather, обязательно |
| `ALLOWED_CHAT_IDS` | — | Chat ID через запятую, обязательно |
| `MONITOR_INTERVAL_MINUTES` | `5` | Как часто проверять метрики |
| `ALERT_COOLDOWN_MINUTES` | `30` | Минимум между повторными алертами |
| `DEFAULT_CPU_THRESHOLD` | `90` | Начальный порог CPU (%) |
| `DEFAULT_RAM_THRESHOLD` | `90` | Начальный порог RAM (%) |
| `DEFAULT_DISK_THRESHOLD` | `85` | Начальный порог диска (%) |
| `DB_PATH` | `/data/misa.db` | Путь к базе SQLite |
| `LOG_LEVEL` | `INFO` | Уровень логов (DEBUG / INFO / WARNING) |

---

## Архитектура

Проект разделён на два слоя: **ядро** и **транспорт**.

```
MISA/
├── core/                        # Ядро — не знает про Telegram
│   ├── interfaces.py            # Абстрактный IAlertTransport
│   ├── scanner.py               # Сбор метрик через psutil
│   ├── docker_inspector.py      # Метрики Docker
│   ├── alert_engine.py          # Фоновый мониторинг и алерты
│   └── db.py                    # SQLite: пороги, история
│
├── transports/
│   └── telegram/                # Telegram-транспорт
│       ├── bot.py               # TelegramAlertTransport
│       ├── router.py            # Middleware + роутеры
│       └── handlers/            # Один файл = один раздел
│           ├── menu.py
│           ├── cpu.py
│           ├── ram.py
│           ├── disk.py
│           ├── docker_info.py
│           ├── logs.py
│           ├── alerts.py
│           └── status.py
│
├── main.py                      # Точка входа
├── config.py                    # Настройки из .env
├── docker-compose.yml
├── Dockerfile
└── pyproject.toml
```

Ядро (`core/`) полностью независимо от мессенджера. Telegram — это один из возможных транспортов. Чтобы подключить Discord или Slack, достаточно реализовать один интерфейс.

---

## Подключение нового транспорта

Реализуйте `IAlertTransport` из `core/interfaces.py`:

```python
from core.interfaces import AlertEvent, IAlertTransport

class DiscordTransport(IAlertTransport):
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    async def send_alert(self, event: AlertEvent) -> None:
        # event.metric   — 'cpu', 'ram', 'disk:/'
        # event.value    — текущее значение (%)
        # event.threshold — порог который был превышен
        # event.extra    — дополнительный контекст
        await post_to_discord(self.webhook_url, f"🚨 {event.metric}: {event.value:.1f}%")

    async def send_recovery(self, event: AlertEvent) -> None:
        await post_to_discord(self.webhook_url, f"✅ {event.metric} в норме")
```

Передайте транспорт в `AlertEngine` в `main.py`:

```python
transport = DiscordTransport(webhook_url="https://discord.com/api/webhooks/...")
alert_engine = AlertEngine(transport, scanner, docker_inspector, db, settings)
alert_engine.start()
```

Больше ничего менять не нужно — ядро само позаботится об остальном.

---

## Запуск без Docker

```bash
# Установить Poetry
pip install poetry

# Установить зависимости
poetry install

# Создать .env
cp .env.example .env
nano .env

# Запустить
poetry run python main.py
```

> При запуске без Docker бот видит только процессы и метрики хоста напрямую через psutil. Переменную `HOST_ROOT` в `.env` не нужно указывать — она используется только внутри контейнера.

---

## Требования

- Linux (Ubuntu, Debian, Fedora и др.)
- Docker + Docker Compose **или** Python 3.11+
- Telegram-бот (создаётся бесплатно через @BotFather)
- Права на чтение `/proc`, `/sys` и `/var/run/docker.sock`
