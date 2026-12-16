> **Актуальная архитектура:** PostgreSQL 16 хранит каталог и заявки; перед запуском выполните `alembic -c alembic.ini upgrade head` из `backend/`. Интерфейс `/upload` поддерживает предпросмотр, публикацию и восстановление версий. Полный порядок проверки — в [`SPRINT2_RELEASE.md`](../SPRINT2_RELEASE.md). Инструкция ниже — базовый шаблон настройки VPS, а не отчёт о реально выполненном развёртывании.

# Деплой МЕТЭК Сочи: фронт + бэкенд на одном домене, порт 443

Часть сайта — статические страницы, каталог серверный (FastAPI/Jinja2), бэкенд — Python (FastAPI). Бэкенд нужен для формы заявок и загрузки прайса
(`/upload`). Оба живут за nginx на одном домене: `https://домен/` — сайт, `https://домен/upload`
и `https://домен/api/...` — прокси на бэкенд, который слушает только `127.0.0.1:8100`.

> **Важно про виртуальный хостинг рег.ру.** Если сайт сейчас лежит на обычном shared-хостинге
> (папка `www/`, PHP), Python-бэкенд там не запустить как службу — поэтому `/upload` и недоступен.
> Нужен VPS (у рег.ру это «Облачные серверы»/VPS, подойдёт минимальный, 1 vCPU / 1 ГБ, Ubuntu 24.04).
> Домен при этом остаётся на рег.ру — меняется только A-запись на IP VPS.

Ниже — полный путь с нуля. Команды — от root на Ubuntu 24.04 (или через `sudo`).

---

## 0. Что нужно на руках

- IP VPS (ниже `1.2.3.4`), root-доступ по SSH.
- Домен (ниже `meteksochi.ru`), доступ в DNS-панель рег.ру.
- Архив проекта `metek-sochi.zip`.
- Пароль приложения от ящика `info@meteksochi.ru` в Яндекс 360 (раздел 6).

## 1. DNS

В панели рег.ру → домен → DNS-серверы и управление зоной:

| Тип | Имя  | Значение | TTL |
|-----|------|----------|-----|
| A   | @    | 1.2.3.4  | 600 |
| A   | www  | 1.2.3.4  | 600 |

MX-записи **не трогаем** — почта остаётся там, где была (Яндекс 360). Проверка через
5–15 минут: `nslookup meteksochi.ru` должен вернуть IP VPS.

## 2. Сервер: базовая подготовка

```bash
apt update && apt upgrade -y
apt install -y nginx python3 python3-venv python3-pip certbot python3-certbot-nginx ufw unzip

# файрвол: только SSH и веб
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw --force enable

# отдельный пользователь без shell для бэкенда
useradd --system --home /srv/metek --shell /usr/sbin/nologin metek
mkdir -p /srv/metek && chown metek:metek /srv/metek
```

## 3. Файлы проекта

```bash
cd /tmp && unzip metek-sochi.zip
mkdir -p /srv/metek/site /srv/metek/backend
cp -r metek-sochi/site/.    /srv/metek/site/
cp -r metek-sochi/backend/. /srv/metek/backend/
rm -rf /srv/metek/backend/venv /srv/metek/backend/__pycache__

# Python-окружение
python3 -m venv /srv/metek/venv
/srv/metek/venv/bin/pip install --upgrade pip
/srv/metek/venv/bin/pip install -r /srv/metek/backend/requirements.txt
```

## 4. Конфиг бэкенда: пароль, TOTP, почта

```bash
cd /srv/metek/backend
cp config.env.example config.env

/srv/metek/venv/bin/python admin_tools.py password   # → ADMIN_PASS_HASH=...
/srv/metek/venv/bin/python admin_tools.py totp       # → ADMIN_TOTP_SECRET=... + QR
nano config.env      # вписать обе строки и SMTP_PASS (пароль приложения Яндекса)
rm -f data/totp-qr.png   # после того, как QR отсканирован в телефон
```

В `config.env` для прода: `TRUST_PROXY=1`, `COOKIE_SECURE=auto`, `SITE_DIR=/srv/metek/site`.

```bash
# права: секреты читает только metek, prices.json бэкенд должен уметь перезаписать
chown -R metek:metek /srv/metek
chmod 600 /srv/metek/backend/config.env
chmod 750 /srv/metek/backend/data
```

## 5. Службы

**Бэкенд (systemd):**
```bash
cp /srv/metek/backend/../deploy/metek-backend.service /etc/systemd/system/ 2>/dev/null \
  || cp /tmp/metek-sochi/deploy/metek-backend.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now metek-backend
systemctl status metek-backend --no-pager     # active (running)
curl -s http://127.0.0.1:8100/healthz          # {"ok":true,"database":"ok"}; перед запуском примените Alembic
```
Логи: `journalctl -u metek-backend -f`.

**nginx:**
```bash
cp /tmp/metek-sochi/deploy/nginx.conf /etc/nginx/sites-available/meteksochi
sed -i 's/example\.ru/meteksochi.ru/g' /etc/nginx/sites-available/meteksochi
ln -s /etc/nginx/sites-available/meteksochi /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
```
В `/etc/nginx/nginx.conf` внутри блока `http { ... }` добавить (rate-limit и без версии сервера):
```nginx
    server_tokens off;
    limit_req_zone $binary_remote_addr zone=api:10m   rate=10r/m;
    limit_req_zone $binary_remote_addr zone=login:10m rate=5r/m;
```
```bash
nginx -t && systemctl reload nginx
curl -I http://meteksochi.ru/            # 200
curl -I http://meteksochi.ru/katalog     # 200 (чистые URL)
curl -I http://meteksochi.ru/upload      # 200 — страница входа проксируется с бэкенда
```

## 6. HTTPS (443)

```bash
certbot --nginx -d meteksochi.ru -d www.meteksochi.ru
```
Certbot сам допишет `listen 443 ssl`, сертификаты и редирект 80 → 443, продление — автоматически
(`systemctl list-timers | grep certbot`). После этого:

1. В `/etc/nginx/sites-available/meteksochi` раскомментировать строку `Strict-Transport-Security`.
2. `nginx -t && systemctl reload nginx`.
3. Проверить: `https://meteksochi.ru/upload` открывает вход, в браузере cookie `__Host-metek_session`
   появляется после логина (F12 → Application → Cookies).

Итог: и сайт, и `/upload`, и `/api/callback` — на 443, бэкенд снаружи не виден вообще
(`ss -lntp | grep 8100` → только `127.0.0.1`).

## 7. Почта заявок: Яндекс 360 (текущая схема)

Письма уходят **через SMTP Яндекса** от имени `info@meteksochi.ru` на него же. VPS сам
почту не отправляет — это важно для SPF (раздел 8).

1. Ящик `info@meteksochi.ru` → Настройки → Все настройки → Почтовые программы →
   включить «С сервера imap.yandex.ru по протоколу IMAP» (без этого SMTP отвечает `535`).
2. Яндекс ID (id.yandex.ru) → Безопасность → Пароли приложений → создать для «Почта» →
   это значение в `SMTP_PASS`. Обычный пароль ящика не подойдёт, если включена 2FA.
3. `config.env`: `SMTP_HOST=smtp.yandex.ru`, `SMTP_PORT=465`, `SMTP_USER=info@meteksochi.ru`,
   `MAIL_FROM=info@meteksochi.ru`, `MAIL_TO=info@meteksochi.ru`.
4. `systemctl restart metek-backend`, оставить тестовую заявку на сайте → письмо
   «Заказ на обратный звонок №1». Если нет — `journalctl -u metek-backend -n 50`.

## 8. DNS для почты: SPF, DKIM, DMARC

**Про SPF от рег.ру.** Прислали:
`v=spf1 ip4:37.140.192.245 a mx include:_spf.hosting.reg.ru include:_spf.yandex.net ~all`
Это переходная запись: разрешает слать и хостингу рег.ру (`ip4:…`, `include:_spf.hosting.reg.ru`),
и Яндексу (`include:_spf.yandex.net`). Пока письма идут через `smtp.yandex.ru`, работает
**только** `include:_spf.yandex.net` — остальное лишнее, но не вредит. Ставить её можно.
Если бы VPS слал почту сам (не наш случай), пришлось бы добавить `ip4:<IP VPS>`.

Минимально корректный набор для Яндекс 360 (Яндекс 360 → Админка → Домены → покажет готовые значения):

| Тип | Имя               | Значение |
|-----|-------------------|----------|
| TXT | @                 | `v=spf1 include:_spf.yandex.net ~all` (или вариант рег.ру выше) |
| TXT | mail._domainkey   | DKIM-ключ из админки Яндекс 360 (`v=DKIM1; k=rsa; p=MIIB…`) |
| TXT | _dmarc            | `v=DMARC1; p=quarantine; rua=mailto:info@meteksochi.ru` |

Проверка: отправить заявку, открыть письмо → «Показать оригинал» → должно быть
`spf=pass`, `dkim=pass`, `dmarc=pass`.

## 9. Миграция почты на рег.ру — по шагам, без потери писем

Сайт при переезде трогается в одном месте: `config.env`. Порядок:

1. **Заранее** в панели рег.ру создать почту на домене и ящик `info@meteksochi.ru`.
   Не переключать MX, пока ящик не создан.
2. Экспортировать/перенести письма из Яндекса (рег.ру умеет импорт по IMAP из старого ящика,
   либо почтовый клиент с двумя аккаунтами). Сделать до смены MX, чтобы ничего не потерялось.
3. В DNS **сначала** добавить записи рег.ру рядом с яндексовыми, не удаляя старые:
   - SPF — та самая запись от рег.ру (она уже содержит оба include, поэтому и выглядит длинно);
   - DKIM рег.ру (селектор и ключ дадут в панели) — второй TXT, другой селектор, Яндексу не мешает.
4. Понизить TTL MX-записей до 300 за сутки до переключения.
5. Переключить MX на серверы рег.ру (значения из их панели). С этого момента новые письма
   приходят в ящик рег.ру; Яндекс ещё ~сутки может получать «хвост» — заглядывать туда.
6. На VPS в `config.env`:
   ```
   SMTP_HOST=mail.hosting.reg.ru
   SMTP_PORT=465
   SMTP_USER=info@meteksochi.ru
   SMTP_PASS=<пароль ящика на рег.ру>
   ```
   (точное имя SMTP-сервера — в панели рег.ру у ящика; для STARTTLS поставить `SMTP_PORT=587`,
   бэкенд сам выберет режим по порту). `systemctl restart metek-backend` → тестовая заявка →
   в письме `spf=pass dkim=pass`.
7. Через неделю чистого прогона: убрать `include:_spf.yandex.net` из SPF и DKIM Яндекса из DNS,
   отключить домен в Яндекс 360.

Откат на любом шаге до 7 — вернуть MX и `SMTP_HOST`, всё продолжит работать.

## 10. Обновление сайта после правок

```bash
# статика (страницы, css, js) — prices.json НЕ перезаписывать, его ведёт бэкенд
rsync -av --exclude prices.json site/ root@1.2.3.4:/srv/metek/site/
# бэкенд
rsync -av --exclude venv --exclude config.env --exclude data backend/ root@1.2.3.4:/srv/metek/backend/
ssh root@1.2.3.4 'chown -R metek:metek /srv/metek && systemctl restart metek-backend'
```

## 11. Что проверить после деплоя (чеклист)

- `https://meteksochi.ru` — замок в браузере, `http://` редиректит на `https://`.
- `/katalog` открывается, цены грузятся (`/prices.json` → 200).
- `/katalog.html` → 301 на `/katalog`.
- `/upload` → страница входа; вход логин/пароль → экран кода → ЛК; загрузка прайса → цены обновились.
- Заявка с сайта → письмо «Заказ на обратный звонок №N» с `spf/dkim/dmarc=pass`.
- `curl -I https://meteksochi.ru/backend/config.env` → 404/403 (служебные файлы закрыты).
- `ss -lntp` — 8100 только на 127.0.0.1.
- Бэкапы: `/srv/metek/backend/data/` (прайсы, счётчик заявок) — включить в бэкап VPS.
