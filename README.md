# faceit-tg-bot

Бот, который превращает ссылки на видео FACEIT (`faceit.com/.../videos/<id>`)
в нативные видео прямо в телеграм-чате — с превью и проигрыванием без перехода
по ссылке.

## Как это работает

1. Бот видит в сообщении ссылку вида `faceit.com/.../videos/<clip_id>`
2. Достаёт метаданные клипа из открытого API FACEIT
   (`/api/allstar/v1/clips/<clip_id>`)
3. Строит прямую ссылку на MP4 на CDN Allstar
4. Присылает видео в чат реплаем на сообщение со ссылкой, с подписью
   (название клипа, карта, раунд)

Файлы до 20 МБ Telegram скачивает сам по ссылке, до ~49 МБ бот качает
и загружает сам, больше — пришлёт прямую ссылку на mp4.

## Установка и запуск

```bash
cd faceit-tg-bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export BOT_TOKEN="123456:ABC-..."   # токен от @BotFather
python bot.py
```

## Настройка в Telegram

1. Создай бота у [@BotFather](https://t.me/BotFather) (`/newbot`), получи токен.
2. **Выключи Privacy Mode**, иначе бот не увидит сообщения в группе:
   у BotFather `/mybots` → выбрать бота → **Bot Settings** → **Group Privacy** →
   **Turn off**. После этого бота нужно удалить из группы и добавить заново.
3. Добавь бота в групповой чат.

Опционально:

- `DELETE_ORIGINAL=1` — бот будет удалять исходное сообщение со ссылкой после
  отправки видео. Для этого боту нужно админское право «удаление сообщений»
  в группе.

## Запуск на постоянке

Любой always-on вариант: VPS, Raspberry Pi, systemd unit, docker, tmux на
маке. Пример systemd-юнита:

```ini
[Unit]
Description=faceit-tg-bot
After=network.target

[Service]
WorkingDirectory=/opt/faceit-tg-bot
Environment=BOT_TOKEN=123456:ABC-...
ExecStart=/opt/faceit-tg-bot/.venv/bin/python bot.py
Restart=always

[Install]
WantedBy=multi-user.target
```

## Ограничения

- Если клип только что создан, FACEIT может ещё не успеть его отрендерить —
  бот такой клип пропустит (в логе будет `not processed yet`).
- Работает только со ссылками вида `/videos/<24 hex>`; ссылки на матчи,
  демки и профили бот игнорирует.
