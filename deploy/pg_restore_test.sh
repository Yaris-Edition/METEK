#!/usr/bin/env bash
set -euo pipefail
# Выполнять только на отдельной пустой тестовой базе (НЕ на основной).
# PGHOST/PGUSER/PGPASSWORD задаются через окружение / ~/.pgpass.
backup="${1:?Укажите путь к архиву pg_dump}"
test_db="${2:?Укажите ИМЯ отдельной тестовой базы}"
if [[ "$test_db" != *_restore_test ]]; then
  echo 'Для безопасности имя тестовой базы должно заканчиваться _restore_test' >&2
  exit 2
fi
read -r -p "Подтвердите восстановление в $test_db (введите YES): " ok
[[ "$ok" == YES ]] || exit 3
pg_restore --exit-on-error --no-owner --dbname="$test_db" "$backup"
psql --dbname="$test_db" --command='SELECT COUNT(*) AS categories FROM categories;'
psql --dbname="$test_db" --command='SELECT COUNT(*) AS orders FROM callback_orders;'
