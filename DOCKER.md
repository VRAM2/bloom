# Bloom — запуск в Docker

## Обновление с предыдущей версии

Если сайт уже работает, сохраните ваш корневой .env и распакованные файлы новой версии с заменой файлов проекта в той же папке bloom-main. Запустите `docker compose up -d --build` и обновите страницу (Ctrl+F5). Имя проекта Compose и томов не изменилось. Не удаляйте тома. При желании предварительно создайте резервную копию (раздел 6).

В этой версии proxy_pass сохраняет полный /api-путь, поэтому ранее загруженные аватары снова должны открываться. Для проверки ссылки на собственный аватар откройте его URL /api/uploads/plants/… в браузере.

## 1. Что входит в архив

```text
bloom-main/
  compose.yaml
  .env.example
  README.md
  DOCKER.md
  API.md
  bloombackend/
    Dockerfile
    .dockerignore
    app/
    requirements.txt
  bloomwebsite/
    Dockerfile
    .dockerignore
    nginx.conf
    src/
    package.json
    package-lock.json
```

Docker Compose собирает два образа: bloom-backend:local (FastAPI + Python 3.12) и bloom-frontend:local (сборка Node 24, затем статический сайт в Nginx). Backend внутри сети Docker не публикует отдельный порт. Nginx проксирует /api/* на backend. Адрес API задаётся на этапе сборки frontend как /api, поэтому сайт не пытается обращаться к localhost:8000 компьютера посетителя.

База и файлы сохраняются:
- bloom_data — /data/greenhouse.db и /data/photos (снимки контроллера);
- bloom_uploads — /app/uploads (аватары растений).

Обычные остановка, перезапуск, пересборка и удаление контейнеров без удаления томов не уничтожают данные.

## 2. Запуск на своём компьютере

### Windows

1. Установите Docker Desktop и запустите его.
2. Распакуйте bloom-docker-fix.zip и откройте PowerShell в папке bloom-main (где compose.yaml).

```powershell
docker --version
docker compose version
Copy-Item .env.example .env
notepad .env
```

Укажите длинный случайный SECRET_KEY; один из способов получить его (Docker должен быть запущен):

```powershell
docker run --rm python:3.12-slim python -c "import secrets; print(secrets.token_hex(32))"
```

Скопируйте выведенное значение в .env. Не публикуйте его, не меняйте при обычных обновлениях (иначе старые JWT перестанут работать). GOOGLE_API_KEY нужен для живой генерации рекомендаций и чат-функций; оставьте пустым, если только проверяете сервер. Для Web Push можно дополнительно настроить VAPID.

```powershell
docker compose up -d --build
docker compose ps
docker compose logs -f
```

Ctrl+C прекращает просмотр логов, а контейнеры остаются запущенными. Первый запуск скачивает базовые образы и зависимости из интернета.

### Linux/macOS

Из папки bloom-main:

```bash
cp .env.example .env
nano .env
docker compose up -d --build
docker compose ps
```

Результат при стандартных настройках:
- Сайт: http://localhost:8080
- Swagger: http://localhost:8080/api/docs
- ReDoc: http://localhost:8080/api/redoc
- Проверка сервера: http://localhost:8080/api/health — должно вернуть {"status":"ok"}.

Если 8080 занят, измените BLOOM_PORT в .env и снова выполните docker compose up -d.

### Телефон или ESP32 в локальной сети

По умолчанию порт доступен только на компьютере (127.0.0.1). В доверенной локальной сети измените в корневом .env:

```dotenv
BLOOM_BIND=0.0.0.0
BLOOM_PORT=8080
```

Пересоздайте контейнеры командой docker compose up -d. В настройках firewall хоста разрешите порт 8080 только нужной подсети/контроллерам, не пробрасывайте его из интернета.

Узнайте IP компьютера (Windows: ipconfig, Linux: ip addr). Если это 192.168.1.10, открывайте сайт http://192.168.1.10:8080 с телефона, а устройство отправляет телеметрию:

```bash
curl -X POST 'http://192.168.1.10:8080/api/sensors/readings?plant_id=1' \
  -H 'Content-Type: application/json' \
  -d '{"air_temp_c":24,"air_humidity_pct":60}'
```

plant_id — реальный ID растения. Все запросы устройств в Docker начинаются с /api. Роуты для контроллеров не проверяют ключ устройства.

## 3. Запуск на сервере (Linux/VPS)

На сервере установите Docker Engine + Compose v2 для вашей ОС. Проверьте docker compose version и работоспособность docker info (при требовании прав используйте sudo согласно конфигурации сервера).

На компьютере (в каталоге, где архив):

```bash
scp bloom-docker-fix.zip USER@SERVER_IP:~/
ssh USER@SERVER_IP
```

Далее на сервере:

```bash
unzip bloom-docker-fix.zip
cd bloom-main
cp .env.example .env
nano .env
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8080/api/health
```

SECRET_KEY замените на случайный длинный секрет, GOOGLE_API_KEY задайте при наличии. По умолчанию сервис слушает только 127.0.0.1, а значит не открыт напрямую в интернет.

### Без домена: безопасная проверка через SSH

Откройте на своём компьютере новый терминал:

```bash
ssh -N -L 8080:127.0.0.1:8080 USER@SERVER_IP
```

После этого на компьютере откройте http://localhost:8080. При закрытии SSH-туннеля сайт перестанет быть доступен через него; сами контейнеры останутся работать.

### С доменом: HTTPS и внешний reverse proxy

Оставьте BLOOM_BIND=127.0.0.1. Если на сервере уже есть Nginx/Caddy, направьте домен на http://127.0.0.1:8080. Настройте TLS-сертификат и HTTPS. Сайт делает запросы к /api того же домена; менять VITE_API_URL или пересобирать frontend ради домена не нужно.

**Важное ограничение:** на публичном reverse proxy нельзя оставлять открытые методы телеметрии и управления без защиты. Разрешайте их только из доверенной VPN/подсети либо закрывайте извне. Это касается:
- /api/sensors/readings
- /api/device/*
- /api/plants/{plant_id}/device/*

Пример ограничений для существующего HTTPS server-блока Nginx на хосте (подсеть 10.8.0.0/24 — пример, замените на фактическую подсеть VPN; это не полный конфиг TLS):

```nginx
location ~ ^/api/(sensors/readings(/|$)|device(/|$)|plants/[0-9]+/device(/|$)) {
    allow 127.0.0.1;
    allow 10.8.0.0/24;
    deny all;
    proxy_pass http://127.0.0.1:8080;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_read_timeout 100s;
}
location / {
    proxy_pass http://127.0.0.1:8080;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_read_timeout 100s;
}
```

Проверяйте правила снаружи доверенной сети; при сложной схеме проксирования учтите реальные IP и доверенные прокси. Настройте client_max_body_size не меньше 16m во внешнем server-блоке для загрузки аватаров. Для публичного HTTPS доступа по домену потребуется работающий reverse proxy, DNS и сертификат. Не открывайте порт 8080 напрямую всему интернету.

## 4. Перенос уже собранных Docker-образов на сервер

Архив содержит Dockerfiles и Compose, а не многогигабайтный образ. Если хотите именно импортировать ранее собранные образы без скачивания зависимостей на сервере, выполните локально:

```bash
docker compose build
docker save -o bloom-images.tar bloom-backend:local bloom-frontend:local
scp bloom-images.tar bloom-docker-fix.zip USER@SERVER_IP:~/
```

На сервере:

```bash
docker load -i bloom-images.tar
unzip bloom-docker-fix.zip
cd bloom-main
cp .env.example .env
nano .env
docker compose up -d --no-build
docker compose ps
```

Секреты и база в образах не переносятся. Архитектуры CPU должны совпадать (например, amd64 → amd64). Если собираете на ARM, а сервер x86_64, заранее соберите образы для linux/amd64 или соберите их на самом сервере. Docker Engine всё равно требуется на сервере.

## 5. Полезные команды

| Команда | Действие |
|---|---|
| docker compose up -d | Запустить |
| docker compose up -d --build | Пересобрать и запустить |
| docker compose ps | Состояние/healthcheck контейнеров |
| docker compose logs -f backend | Логи API |
| docker compose logs -f frontend | Логи frontend |
| docker compose restart | Перезапустить |
| docker compose stop | Остановить |
| docker compose down | Удалить контейнеры, данные в томах сохраняются |
| docker compose config | Проверить итоговый Compose (вывод может содержать секреты) |

Не выполняйте docker compose down -v, если нужно сохранить БД и фотографии. Команда удаляет тома.

## 6. Резервное копирование

В Compose именованные тома имеют имена bloom_bloom_data и bloom_bloom_uploads (project name bloom). Убедитесь через docker volume ls, если изменяли имя проекта.

Сначала остановите backend для согласованной копии SQLite. На Linux/macOS из корневого каталога:

```bash
mkdir -p backup
docker compose stop backend
docker run --rm -v bloom_bloom_data:/src:ro -v "$PWD/backup:/backup" alpine tar -czf /backup/bloom-data.tgz -C /src .
docker run --rm -v bloom_bloom_uploads:/src:ro -v "$PWD/backup:/backup" alpine tar -czf /backup/bloom-uploads.tgz -C /src .
docker compose start backend
```

Сохраните .env отдельно в защищённом месте. При переносе ранее существующей локальной SQLite и фотографий не подменяйте БД на работающем backend; сначала убедитесь, что есть резервная копия, остановите backend и перенесите данные в соответствующие тома. При восстановлении сохраняйте права владельца пользователя контейнера. Новое развёртывание без переноса создаст чистую БД.

## 7. Диагностика

Если сайт не открывается — docker compose ps и docker compose logs frontend.
Если API недоступен — docker compose logs backend; проверьте .env и curl http://localhost:8080/api/health.
Если отсутствуют рекомендации — проверьте GOOGLE_API_KEY, доступность Gemini и список моделей.
Если датчики не подключаются — проверьте IP, порт, /api в URL, BLOOM_BIND и firewall.

Сборка образов требует работающего Docker и доступа к registry образов/зависимостей; архив готов к сборке. В среде подготовки Docker Engine не установлен, поэтому проверка реального запуска и healthcheck обоих контейнеров выполняется после распаковки на вашей машине.
