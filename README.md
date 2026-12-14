# ОРЛС — FENIX ONLINE

Закрытый портал отдела по работе с личным составом AMAZING ONLINE.

## Возможности

- Регистрация сотрудников с ником, паролем, игровой маской, званием, датой вступления и запрашиваемой должностью.
- Одобрение и отклонение заявок руководством; повторная подача после отказа с тем же ником.
- Роли: стажёр, инструктор, старший инструктор, заместитель начальника и начальник отдела.
- Личные дела сотрудников, аватары, смена собственного пароля, состав и управление должностями.
- Настраиваемая программа стажировки: один массовый фотоотчёт на раздел (например, 5 БЭ × 2 фото = 10 файлов), отдельная проверка и повторная сдача только отклонённого раздела.
- Методичка с экзаменационными материалами, системой повышения и лекциями.
- Заявки на снятие внутреннего выговора.
- Журнал административных действий и VK-уведомления с кнопками одобрения/отклонения.
- SQLite или PostgreSQL.

## Переменные окружения

Скопируй `.env.example` в локальный `.env`. Реальные пароли, секреты и токены не добавляй в GitHub.

| Переменная | Назначение |
|---|---|
| `ENVIRONMENT` | `development` локально, `production` на хостинге |
| `SESSION_SECRET` | Случайный секрет сессий, минимум 32 символа; постоянный в production |
| `OWNER_PASSWORD` | Пароль владельца `Fenix_Rudcov`; если не задан, владелец автоматически не создаётся |
| `DATABASE_URL` | PostgreSQL URL; если пустой, используется SQLite |
| `DB_PATH` | Путь к SQLite-файлу |
| `UPLOAD_DIR` | Постоянная папка загруженных файлов при SQLite |
| `COOKIE_SECURE` | `1` для HTTPS production, `0` для локального HTTP |
| `VK_GROUP_TOKEN` | Токен сообщества VK для исходящих сообщений |
| `VK_PEER_ID` | ID беседы VK |
| `VK_CONFIRMATION_CODE` | Код подтверждения Callback API |
| `VK_SECRET` | Секрет Callback API; обязателен для обработки кнопок |
| `VK_ADMIN_IDS` | Список числовых ID VK-администраторов через запятую |

Сгенерировать SESSION_SECRET:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Локальный запуск

Требуется Python 3.11 или новее. Python 3.12 используется в CI.

**Windows PowerShell:**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
pip install -r requirements.txt
uvicorn app:app --env-file .env --host 127.0.0.1 --port 8000 --reload
```

Открой http://127.0.0.1:8000.

Перед локальным запуском впиши в `.env` пароль владельца в `OWNER_PASSWORD`. Для локального HTTP оставь `COOKIE_SECURE=0` и `ENVIRONMENT=development`.

## Развёртывание на Maze Hosting или другом Python-хостинге

Платформа должна поддерживать Python 3.11+, ASGI-приложения и запуск Uvicorn. Команды:

**Сборка:**

```bash
pip install -r requirements.txt
```

**Запуск:**

```bash
uvicorn app:app --host 0.0.0.0 --port $PORT
```

В панели хостинга добавь переменные из таблицы выше. Для production обязательно:
- `ENVIRONMENT=production`;
- собственный случайный `SESSION_SECRET` не короче 32 символов;
- `OWNER_PASSWORD` для автоматического создания владельца;
- `COOKIE_SECURE=1`, если домен работает по HTTPS.

Для SQLite укажи `DB_PATH` и `UPLOAD_DIR` внутри постоянного доступного для записи хранилища. Если у тарифа нет постоянного диска, используй PostgreSQL через `DATABASE_URL`: иначе локальная база и файлы могут потеряться после пересоздания контейнера. Уточни в панели Maze точный путь постоянного хранилища и поддерживаемый способ запуска ASGI — они зависят от тарифа.

## Render

`render.yaml` задаёт команду сборки и запуска, но сам по себе не подключает постоянный диск. На бесплатном эфемерном файловом хранилище SQLite и локальные загрузки не следует считать постоянными. Для постоянных данных используй PostgreSQL либо подключённый постоянный диск и соответствующие `DB_PATH` / `UPLOAD_DIR`. Этот репозиторий не выполняет автоматический деплой при изменениях feature-ветки.

## VK Callback API

Укажи адрес `https://ТВОЙ-ДОМЕН/vk/callback`, версию API 5.199 и события `confirmation` и `message_event`. Заполни `VK_CONFIRMATION_CODE`, `VK_SECRET`, `VK_GROUP_TOKEN`, `VK_PEER_ID` и `VK_ADMIN_IDS`. Для безопасности обработка нажатий на кнопки отклоняется, если `VK_SECRET` не настроен или не совпадает. Никогда не публикуй VK-токен и секрет в репозитории.

## Проверки

GitHub Actions проверяет синтаксис Python и JavaScript, установку зависимостей, импорт приложения, наличие критических маршрутов и smoke-тесты проверки изображений и прогресса стажировки.


## Security, audit and database backups

- API traffic is rate-limited per application client: general API requests are capped at 180/minute, login at 8/5 minutes, registration at 4/15 minutes, and VK callbacks at 60/minute. These process-local limits are an application safeguard, not a network-layer DDoS/WAF replacement; use a CDN/WAF such as Cloudflare for volumetric attacks and multi-instance shared limits.
- PostgreSQL connections use a bounded psycopg pool (1–10 connections) instead of opening a fresh TCP connection for every request.
- Management users can inspect the latest 200 audit events in **История действий**. The owner can download a compressed full database export from that page; binary media is included as base64.
- The export endpoint is a manual recovery copy, not an automatic off-site backup schedule. Configure the PostgreSQL provider's managed backups/PITR and an independent encrypted object-storage destination before claiming automated backups. Do not store personnel backups in a public GitHub repository or on Render's ephemeral filesystem.


## Сдача стажировки по разделам

Стажёр открывает раздел, например «Экзамены / 5 БЭ», выбирает сразу все 10 фотографий (2 на каждый экзамен) и отправляет один комплект. Лекции и практики отправляются отдельно тем же способом. Руководитель проверяет раздел целиком: зачёт фиксирует весь раздел, отказ возвращает только этот раздел на пересдачу и не удаляет учётную запись. После зачёта всех разделов руководитель назначает стажёра инструктором.
