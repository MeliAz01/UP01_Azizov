# Электронный каталог библиотеки — УП.01, вариант 1

## Быстрый запуск Windows (PowerShell)
Из корневой папки проекта:
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn server.main:app --host 127.0.0.1 --port 8000
```
Открыть http://127.0.0.1:8000 — клиент; http://127.0.0.1:8000/docs — Swagger.
Без .env используется SQLite (демонстрация). Для практики с PostgreSQL создайте пустую БД `library` в pgAdmin, скопируйте `.env.example` в `.env` и подставьте пароль (спецсимволы URL-кодировать). Таблицы создаются при запуске. SQLite и PostgreSQL не обмениваются данными автоматически. Для заполнения демонстрационными данными остановите сервер и выполните `python seed.py` (на пустой БД). Или импортируйте `imports/books.xlsx` из интерфейса.

## Тестирование
Проверка Chromium выполнена с загрузкой HTML и передачей запросов через TestClient, поскольку прямой переход в браузере заблокирован в среде проверки. Результаты: tests/results.txt. Скрипт browser_check.py требует Playwright, Chromium и предварительное заполнение демонстрационной БД.
`python -m pytest -q` — изолированная SQLite; рабочая БД не изменяется. PostgreSQL необходимо отдельно проверить после настройки .env.

## Структура
- server/database.py — подключение и сессии SQLAlchemy; models.py — ORM; schemas.py — Pydantic.
- server/routers — API каталога, читателей, выдач, печати и импорта.
- server/services — формирование документов и импорт с SAVEPOINT.
- client — HTML/CSS/JS, веб-интерфейс для компьютера.
- reports/catalog_template.docx — шаблон; imports/books.xlsx — пример импорта.
- tests — тесты API и функций; sql — проверка схемы PostgreSQL; screenshots — реальные снимки браузера.

## GitHub
Исходный архив содержал локальную историю Git и origin https://github.com/MeliAz01/UP01_Azizov.git. Обновлённая версия не опубликована. Скопируйте изменённые файлы в исходный локальный репозиторий (не заменяйте .git и .env), выполните `git add .`, `git commit -m "Доработка этапов 4–5"`, `git push origin main`. Не отправляйте .env и базы данных. 
