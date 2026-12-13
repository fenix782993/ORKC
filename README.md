# ОРЛС — FENIX ONLINE

Закрытый портал отдела по работе с личным составом.

## Функции
- Регистрация: ник, пароль, игровая маска, запрашиваемая должность.
- Доступ к сайту только после одобрения.
- Профиль и загрузка аватара.
- Панель руководства: заявки, смена должностей, снятие с отдела.
- Журнал административных действий и уведомления в VK.
- VK Callback API: кнопки одобрения/отклонения заявок.
- SQLite база создаётся автоматически.

## Локально
Установи Python 3.11+, задай `OWNER_PASSWORD` (не менее 12 символов), затем:
```bash
pip install -r requirements.txt
uvicorn app:app --reload
```
Открой http://127.0.0.1:8000. Владелец создаётся автоматически как `Fenix_Rudcov`.

## Render
`render.yaml` настроен на постоянный диск `/var/data`. Для сохранения SQLite и аватаров после перезапуска нужен Render Persistent Disk (платный тариф). Добавь `OWNER_PASSWORD` в Environment. Без него владелец не создаётся.

## VK
Включи Callback API у сообщества и укажи `https://ТВОЙ-ДОМЕН/vk/callback`, API 5.199, события `confirmation` и `message_event`. В переменные окружения добавь `VK_GROUP_TOKEN`, `VK_PEER_ID`, `VK_CONFIRMATION_CODE`, `VK_SECRET`, `VK_ADMIN_IDS` (VK numeric user IDs allowed to approve/reject). Не публикуй токен в репозитории.

## Важно
SQLite-файл и папка `static/uploads` должны располагаться на постоянном диске в production. Для Render база и аватары настроены на `/var/data`.
