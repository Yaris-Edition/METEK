@echo off
rem МЕТЭК Сочи: локальный запуск FastAPI. PostgreSQL должен быть запущен.
cd /d "%~dp0backend"
if not exist venv\Scripts\python.exe (
  echo Создаю виртуальное окружение и устанавливаю зависимости...
  python -m venv venv
  venv\Scripts\python -m pip install -r requirements.txt
  if errorlevel 1 (echo Не удалось установить зависимости. & exit /b 1)
)
if not exist config.env (
  echo Нет backend\config.env. Скопируйте config.env.example, заполните DATABASE_URL и параметры админки.
  exit /b 1
)
set TRUST_PROXY=0
set COOKIE_SECURE=0
venv\Scripts\python -m uvicorn app:app --host 127.0.0.1 --port 8100 --no-server-header
