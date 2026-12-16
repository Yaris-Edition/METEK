# МЕТЭК Сочи

Корпоративный сайт компании «МЕТЭК Сочи» с каталогом металлопроката, актуальными ценами, формой обратного звонка и защищённым интерфейсом для обновления прайса.

## Возможности

- Каталог по видам металлопроката и поиск по товарам.
- Отображение цен за тонну и пометка «Уточняйте у менеджера» для позиций без цены.
- Загрузка XLSX/ODS через админку: **предпросмотр → публикация**, история до пяти файлов и восстановление версии.
- Хранение категорий, товаров, цен и заявок в PostgreSQL.
- Заявки сохраняются в БД независимо от доступности SMTP; администратор видит их статус.
- Защищённая админка с паролем, двухфакторной авторизацией (TOTP) и ограничениями запросов.
- Адаптивные страницы компании, услуг, производства и контактов.

## Технологии

Python · FastAPI · PostgreSQL 16 · SQLAlchemy 2 · Alembic · Jinja2 · HTML/CSS/JavaScript · Nginx.

## Структура

- `site/` — публичные страницы, стили, скрипты и изображения.
- `backend/` — FastAPI, модели, импорт прайса, миграции и тесты.
- `deploy/` — шаблоны Nginx/systemd и инструкции для сервера.
- `serve_local.py` — локальный сервер сайта с проксированием к FastAPI.

## Быстрый запуск

Требуется Python 3.11+ и работающий PostgreSQL 16.

```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate
# Linux: source venv/bin/activate
python -m pip install -r requirements.txt
```

Скопируйте `backend/config.env.example` в `backend/config.env` и настройте `DATABASE_URL`, `ADMIN_USER`, `ADMIN_PASS_HASH`, `ADMIN_TOTP_SECRET`, при необходимости SMTP. Реальные секреты не добавляйте в Git.

```bash
# Из backend/
alembic -c alembic.ini upgrade head
python seed_catalog.py
uvicorn app:app --host 127.0.0.1 --port 8100
```

В другом терминале из корня проекта:

```bash
python serve_local.py
```

Сайт: `http://localhost:8080` · Каталог: `/katalog` · Админка: `/upload`.

**Важно:** `seed_catalog.py` выполняется только при первом заполнении пустой базы. При повторном запуске без флага `--replace` он не перезаписывает существующий каталог. Для обновлений используйте админку.

Пароль и TOTP настраиваются утилитой `backend/admin_tools.py` (команды `password` и `totp`). При загрузке нового прайса сначала выполните предпросмотр, затем публикацию.

## Тесты

```bash
cd backend
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Изолированные автоматические тесты используют SQLite. Для сдачи и развёртывания отдельно выполните проверки на PostgreSQL 16.

**Подробные инструкции:** [SPRINT2_RELEASE.md](SPRINT2_RELEASE.md) · [DEPLOY.md](deploy/DEPLOY.md).
