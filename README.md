# Bloom — умная оранжерея

## Изменения

- Восстановлен исходный дизайн из первого архива: чёрный фон, исходные CSS, фотографии, карточки, меню, регистрация и вход.
- В разделе управления осталась надпись «Раздел в разработке». В истории → «Фото» — «Раздел фото в разработке». Обложка растения и кнопка изменения фото сохранены.
- Сохранены предыдущие функциональные изменения: контроллеры работают без X-Device-Key, показания карточки вычисляются из благоприятных диапазонов (середина), условное время — загрузка страницы минус 3 минуты. История содержит реальные данные; в карточке отображаются условные значения для воды: 75% и 0 л/мин (помечены как расчётные).
- Приложение упаковано для Docker Compose. Frontend (Nginx) и backend (FastAPI) собираются в отдельные контейнеры; база SQLite и фотографии находятся в постоянных томах.

## Обновление предыдущего Docker-развёртывания

В этой версии исправлена выдача аватаров: Nginx сохраняет префикс /api при передаче запросов FastAPI, включая /api/uploads/plants/*.jpg. Сохранённые раньше фото, если они находятся в Docker-томе, снова доступны. При ошибке загрузки браузер показывает причину. Форматы JPEG, PNG и WebP поддерживаются, исходное фото не больше 15 МБ.

Распакуйте bloom-docker-fix.zip поверх предыдущего каталога bloom-main (с заменой исходных файлов, но сохранением своего .env). Из той же папки выполните:

```bash
docker compose up -d --build
docker compose ps
```

Не используйте docker compose down -v: оно удаляет базу и фото. Затем обновите страницу сайта (Ctrl+F5).

## Быстрый запуск через Docker

Установите Docker Desktop (Windows/macOS) или Docker Engine и Docker Compose v2 (Linux).

Из корневого каталога, где лежит compose.yaml:

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Linux/macOS:

```bash
cp .env.example .env
```

Откройте .env, замените SECRET_KEY на случайный длинный секрет. При желании сгенерируйте:
```bash
docker run --rm python:3.12-slim python -c "import secrets; print(secrets.token_hex(32))"
```

В GOOGLE_API_KEY при необходимости вставьте действующий ключ Gemini (сайт запускается без AI, но анализ и чат могут быть недоступны).

```bash
docker compose up -d --build
docker compose ps
```

Откройте http://localhost:8080 — сайт, http://localhost:8080/api/docs — Swagger, http://localhost:8080/api/health — проверка backend. Python и Node на компьютере устанавливать не требуется.

Полная инструкция по запуску на ПК и сервере, переносу готовых образов, резервному копированию: [DOCKER.md](DOCKER.md). Документация запросов: [API.md](API.md).

## Запуск без Docker (для разработки)

Backend, из bloombackend: создайте venv, установите requirements.txt и скопируйте .env.example в .env **именно в этом каталоге**, задайте SECRET_KEY:

```bash
python -m venv .venv
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend, из bloomwebsite:

```bash
npm ci
npm run dev
```

Откройте http://localhost:5173. API при прямом запуске: http://localhost:8000. При изменении адреса укажите VITE_API_URL в bloomwebsite/.env.local. Для локальных устройств используйте инструкции в DOCKER.md.

## Тесты

В backend:
```bash
python -m unittest discover -s tests -v
```

В frontend:
```bash
npm ci
npm run build
npm run lint
python -m pip install playwright
python -m playwright install chromium
python tests/smoke_browser.py
```

Тесты API используют временную БД и отключённый AI. Браузерные тесты используют фикстуры и проверяют навигацию, оригинальный чёрный фон, фото и заглушки, целевое показание и регистрацию/вход. Docker Engine в среде подготовки архива отсутствовал: реальную сборку и запуск контейнеров нужно выполнить на вашей машине. Проверены production build, API, YAML Compose и работа Swagger с префиксом /api. Живые ESP, Gemini и Web Push не проверялись.

### Результаты проверок этой версии

- 18 файлов CSS исходного дизайна совпадают с первым архивом побайтно; отдельно заменён CSS удалённой страницы управления.
- Frontend: TypeScript + Vite build успешно в прямом режиме и с VITE_API_URL=/api; oxlint без ошибок (7 предупреждений React hooks/purity из исходных компонентов).
- Chromium/Playwright: 6/6 групп smoke-тестов на 320×568, 390×844 и 1280×800. Проверены чёрный фон, аватар и запрос загрузки фото, отсутствие заглушки на аватаре, заглушки управления и вкладки фото, расчётное показание и вход.
- Backend: 9/9 интеграционных тестов успешно, включая реальную загрузку, открытие и замену аватара с Docker-префиксом; Swagger, OpenAPI и health дополнительно проверены с API_ROOT_PATH=/api. YAML Compose проверен парсером и проверками основных параметров. Docker-образы не собраны и не запускались: Docker Engine отсутствует в среде подготовки архива.
