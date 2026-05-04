# 🕵️ ВайлдШпион — Telegram-бот для анализа Wildberries

Telegram-бот для продавцов и будущих продавцов Wildberries. Считает примерные
продажи и выручку любого товара через анализ изменений остатков (снимки каждые
4 часа), помогает оценить прибыльность ниши и шпионить за конкурентами.

> Алгоритм:
> Остаток утром − Остаток вечером = Продажи за день
> Продажи × Цена со скидкой = Дневная выручка продавца

## Стек

- Python 3.11+
- aiogram 3.x
- aiosqlite (SQLite)
- requests + WB открытое API
- APScheduler — снятие остатков каждые 4 часа
- matplotlib — графики продаж
- openpyxl — Excel для Premium
- python-dotenv — конфиги

## Структура

```
wildshpion_bot/
├── bot.py                    # точка входа
├── config.py                 # загрузка .env
├── .env.example
├── database/
│    ├── db.py                # aiosqlite-обёртка
│    └── models.py            # схема и dataclass-модели
├── parsers/
│    ├── wb_api.py            # карточки + остатки WB
│    └── wb_search.py         # поиск по запросу
├── analytics/
│    ├── sales_calc.py        # расчёт продаж по остаткам
│    ├── trends.py            # тренды
│    └── top_products.py      # топ ниши
├── handlers/
│    ├── start.py             # /start /help /status
│    ├── analyze.py           # /analyze /chart /export
│    ├── niche.py             # /niche (Premium)
│    ├── subscription.py      # /subscribe + Telegram Stars
│    └── admin.py             # /admin
├── keyboards/
│    └── inline.py            # inline-клавиатуры
├── scheduler/
│    └── stock_grabber.py     # снимки остатков по расписанию
├── utils/
│    ├── charts.py            # PNG-графики (matplotlib)
│    ├── excel_export.py      # Excel-отчёты (openpyxl)
│    └── formatting.py        # форматирование сообщений
└── requirements.txt
```

## Команды бота

| Команда            | Описание                          | Доступ        |
|--------------------|-----------------------------------|---------------|
| `/start`           | Приветствие + как пользоваться    | Все           |
| `/help`            | Помощь с примерами                | Все           |
| `/analyze <арт>`   | Анализ продаж товара              | Все (3/день)  |
| `/chart <арт>`     | График продаж за 30 дней          | Premium       |
| `/niche <запрос>`  | Топ товаров в нише                | Premium       |
| `/export <арт>`    | Скачать Excel с данными           | Premium       |
| `/subscribe`       | Купить Premium                    | Все           |
| `/status`          | Мой статус и лимиты               | Все           |
| `/admin`           | Статистика бота                   | Только админ  |

## Запуск

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium       # один раз — для обхода antibot WB
cp .env.example .env  # подставь свой BOT_TOKEN от @BotFather
python bot.py
```

> **Важно про IP:** WB фильтрует запросы antibot challenge'ом и блокирует
> зарубежные датацентровые IP. Запускай бота с **российского IP** —
> домашний интернет, мобильный 4G/LTE, или VPS у Selectel/Timeweb/RuVDS/
> Yandex Cloud. Внутри бот использует headless Chromium (Playwright):
> один раз решает antibot challenge на `wildberries.ru` и далее
> переиспользует session-cookies для всех API-запросов.

## База данных

Создаётся автоматически при первом запуске (`database/bot.db` по умолчанию).
Схема:

- `users` — пользователи и их Premium-статус
- `stock_snapshots` — снимки остатков каждые 4 часа
- `sales_stats` — агрегированные продажи по дням (article + date уникальны)
- `watched_articles` — артикулы, которые мониторятся автоматически
- `user_analyses` — история анализов

Артикул автоматически попадает в `watched_articles`, когда любой пользователь
делает по нему `/analyze` — после этого APScheduler подхватывает его и каждые
`STOCK_CHECK_INTERVAL_HOURS` часов сохраняет остатки.

## Подписка

- Бесплатно: 3 анализа в день, история за 3 дня, базовый анализ.
- Premium: 999 анализов в день, история за 90 дней, графики, ниша, Excel,
  тренды. Покупается через Telegram Stars (валюта `XTR`) на 30 дней.

## Конфиг (.env)

```
BOT_TOKEN=your_telegram_bot_token_here
ADMIN_ID=your_telegram_id_here
DB_PATH=database/bot.db
FREE_DAILY_LIMIT=3
PREMIUM_PRICE_STARS=600
STOCK_CHECK_INTERVAL_HOURS=4
MIN_DAYS_FOR_STATS=3
```

## Замечания

- WB не отдаёт прямых продаж, поэтому продажи считаются как сумма падений
  остатка между снимками. Точность растёт с количеством собранных снимков:
  через 3 дня данные становятся стабильнее.
- В нишевом анализе оценка продаж/выручки — приближённая, на базе количества
  отзывов (≈3% покупателей оставляют отзыв, средний цикл ~6 мес.).
- Для оплаты используется Telegram Stars: `provider_token` пустой, а валюта
  `XTR` — это нативная схема WebApp Payments 2.0.
