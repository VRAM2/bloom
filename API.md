# Bloom — руководство по HTTP API

Базовый адрес в примерах: `http://localhost:8000`. Для ESP32/ESP8266 замените localhost на доступный контроллеру адрес сервера (например, http://192.168.1.10:8000).

Все запросы с JSON используют `Content-Type: application/json`. Значения ID ниже (1, 5) — примеры: используйте ID, возвращённые вашим сервером.

Swagger с полными JSON-схемами запросов и ответов: `/api/docs`.
OpenAPI: `/api/openapi.json`; ReDoc: `/api/redoc`.

## Адрес API при запуске в Docker

При запуске через Docker Compose базовый адрес — `http://localhost:8080/api`. В каждом примере ниже замените `http://localhost:8000` на `http://localhost:8080/api`. Для ESP32 используйте IP хоста и доступный порт, например `http://192.168.1.10:8080/api`. Префикс `/api` добавляется один раз; Swagger в Docker доступен по `http://localhost:8080/api/docs`.

## 1. Пользователь, растение, устройство

Пользовательские методы требуют `Authorization: Bearer <access_token>`, кроме регистрации и входа.

### Регистрация / вход

```bash
curl -X POST http://localhost:8000/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"username":"gardener","password":"example123","password_confirm":"example123"}'

curl -X POST http://localhost:8000/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"gardener","password":"example123"}'
```

Ответ: `{"access_token":"...","token_type":"bearer"}`. Скопируйте токен:

```bash
TOKEN='ваш access_token'
curl http://localhost:8000/auth/me -H "Authorization: Bearer $TOKEN"
```

### Создать растение

```bash
curl -X POST http://localhost:8000/plants \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"Базилик","species":"Ocimum basilicum","planted_at":"2025-03-25"}'
```

Дата: ISO YYYY-MM-DD либо прежний MM/DD/YYYY, не позже сегодня. Ответ 201 содержит id, name, species, planted_at, ai_normalized, photo_url и другие поля. Получить все свои растения:

```bash
curl http://localhost:8000/plants -H "Authorization: Bearer $TOKEN"
```

### Привязать контроллер

Для отправки обычной телеметрии регистрация контроллера не обязательна. Для исполняющих устройств, опроса команд, отчётов и снимков нужен device_id. Один раз создайте устройство через свой пользовательский JWT:

```bash
curl -X POST http://localhost:8000/plants/1/devices \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"ESP32 Greenhouse"}'
```

Ответ 201: `{"id":5,"plant_id":1,"name":"ESP32 Greenhouse","created_at":"...","last_seen_at":null}`.
Запишите plant_id и device_id в прошивку. X-Device-Key не нужен и проверяться не будет. Поле api_key больше не возвращается. Старый внутренний key_hash сохранён в таблице для совместимости БД, не является рабочим ключом.

## 2. Запросы контроллера без авторизации

| Метод | URL | Назначение |
|---|---|---|
| POST | /sensors/readings?plant_id=1 | Отправка показаний, device_id необязателен |
| GET | /plants/1/device/sensors/latest | Последнее измерение (JSON) |
| GET | /plants/1/device/sensors/history?hours=24 | История за 1–168 часов, до 10 000 точек |
| GET | /plants/1/device/care | Благоприятные условия (диапазоны) |
| POST | /device/commands/poll?plant_id=1&device_id=5 | Получить и забрать ожидающие команды (до 10) |
| POST | /device/commands/7/result?plant_id=1&device_id=5 | Результат команды №7 |
| POST | /device/actuators/state?plant_id=1&device_id=5 | Передать состояние оборудования |
| POST | /device/photos?plant_id=1&device_id=5 | Передать бинарный JPEG |

### Отправка показаний

```bash
curl -X POST 'http://localhost:8000/sensors/readings?plant_id=1&device_id=5' \
 -H 'Content-Type: application/json' \
 -d '{"air_temp_c":24.2,"air_humidity_pct":61,"soil_temp_c":21,"soil_moisture_pct":58,"light_lux":9500,"water_level_pct":75,"water_flow_l_min":0}'
```

Все параметры датчиков необязательные, но передайте хотя бы один не-null. Если не передали recorded_at, ставится время сервера (UTC). Можно передать recorded_at в ISO 8601, например 2025-03-25T10:30:00Z; время более чем на 5 минут в будущем отклоняется. Переданное device_id проверяется на принадлежность к растению и обновляет last_seen_at.

| Поле | Единицы | Допустимо |
|---|---|---|
| air_temp_c | °C | -40…85 |
| air_humidity_pct | % | 0…100 |
| soil_temp_c | °C | -20…80 |
| soil_moisture_pct | % | 0…100 |
| light_lux | лк | 0…200000 |
| water_level_pct | % | 0…100 |
| water_flow_l_min | л/мин | 0…1000 |

Ответ 201: id, plant_id, recorded_at и все поля измерения; отсутствующие — null.
Чтение:

```bash
curl http://localhost:8000/plants/1/device/sensors/latest
curl 'http://localhost:8000/plants/1/device/sensors/history?hours=24'
curl http://localhost:8000/plants/1/device/care
```

Care содержит growth_stage, for_date, notes, air_temp_min_c/max_c, air_humidity_min_pct/max_pct, soil_temp_min_c/max_c, soil_moisture_min_pct/max_pct, light_lux_min/max.
Карточка сайта использует середину диапазонов; дополнительно показывает условный уровень воды 75% и расход 0 л/мин. Контроллер и история работают с настоящей телеметрией. Если измерений нет — latest ответит 404, history — []. Если рекомендаций нет и AI недоступен — 503.

### Команды и отчёты

Чтобы испытать очередь, пользователь сначала создаёт команду с JWT:

```bash
curl -X POST http://localhost:8000/plants/1/commands \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"type":"fan","action":"on","fans":[1]}'
```

Контроллер опрашивает очередь периодически, без заголовков авторизации:

```bash
curl -X POST 'http://localhost:8000/device/commands/poll?plant_id=1&device_id=5'
```

Ответ: массив объектов `{"id":7,"type":"fan","params":{"action":"on","fans":[1]}}` или [].
Опциональный query types=fan,pump фильтрует типы команд. После выполнения отправьте:

```bash
curl -X POST 'http://localhost:8000/device/commands/7/result?plant_id=1&device_id=5' \
  -H 'Content-Type: application/json' -d '{"status":"done","message":"OK"}'
```

status — done или failed; message опционален (до 200 символов). Команду может завершить только назначенное device_id по проверке принадлежности (это не аутентификация). По умолчанию не взятую 120 сек команду помечают expired, не завершённую 300 сек — failed при очередной обработке очереди.

Поддерживаемые тела команд (для создания с JWT):
- pump: {"type":"pump","action":"on","duration_sec":10}, либо action off без duration_sec. Длительность 1–3600 сек.
- fan: {"type":"fan","action":"on","fans":[1,2,3]}, action on/off; уникальные номера 1–3.
- lamp: {"type":"lamp","action":"on","color":"red","brightness":50}; цвета blue, dark_red, red (яркость 1–100), strip (без brightness); off без brightness.
- humidifier: {"type":"humidifier","action":"on"} (on/off).
- curtain: {"type":"curtain","action":"open"} (open/close).
- camera: {"type":"camera"}.

Состояния исполнительных устройств:

```bash
curl -X POST 'http://localhost:8000/device/actuators/state?plant_id=1&device_id=5' \
 -H 'Content-Type: application/json' \
 -d '{"reason":"sync","pump":{"is_on":false},"fans":[{"number":1,"is_on":true}],"lamps":[{"color":"red","is_on":true,"brightness":50}],"humidifier":{"is_on":false},"curtain":{"state":"open"}}'
```

reason: sync/manual/auto. Допустимо отправлять только изменившиеся компоненты. Ответ recorded — число новых изменений, state — текущее серверное состояние.

### Передать фото

Вкладка снимков камеры в истории отключена, приём JPEG по API сохранён. Аватар растения и его загрузка работают как прежде. Лимит по умолчанию 2 000 000 байт и 50 снимков на растение.

```bash
curl -X POST 'http://localhost:8000/device/photos?plant_id=1&device_id=5' \
  -H 'Content-Type: image/jpeg' --data-binary @photo.jpg
```

Это сырое тело JPEG, не multipart. При связи с командой camera добавьте &command_id=7 (валидный ID команды). Сервер проверяет принадлежность и декодирование JPEG. Ответ 201 содержит id, plant_id, command_id, size_bytes, created_at. Получить снимки можно только с пользовательским токеном через /plants/1/photos и /plants/1/photos/{photo_id}/image.

## 3. Остальные маршруты сайта

Требуют пользовательский JWT, если не указано иначе.

| Метод | URL | Назначение/тело |
|---|---|---|
| GET | /health | Проверка сервера, без токена |
| GET | /auth/me | Профиль |
| DELETE | /auth/me | Удалить аккаунт, JSON password |
| POST | /plants/normalize | JSON name, species; AI |
| POST | /plants | Создать растение |
| GET | /plants | Список своих растений |
| DELETE | /plants/{id} | Удалить растение |
| POST | /plants/{id}/photo | multipart, поле file (аватар растения) |
| GET | /plants/{id}/care | Рекомендации |
| POST | /plants/{id}/devices | JSON name |
| GET | /plants/{id}/devices | Список устройств |
| DELETE | /plants/{id}/devices/{device_id} | Удаление |
| GET | /plants/{id}/sensors/latest | Последнее реальное измерение |
| GET | /plants/{id}/sensors/history?hours=24 | Реальная история |
| POST | /plants/{id}/commands | Поставить команду |
| GET | /plants/{id}/commands?limit=50 | Команды |
| GET | /plants/{id}/commands/{command_id} | Одна команда |
| GET | /plants/{id}/actuators/state | Состояние оборудования |
| GET | /plants/{id}/photos?limit=20 | Список снимков |
| GET | /plants/{id}/photos/{photo_id}/image | JPEG |
| GET | /plants/{id}/chat?limit=50 | История чата; before_id для пагинации |
| POST | /plants/{id}/chat | JSON message |
| POST | /plants/{id}/chat/retry | Повтор ответа AI |
| GET | /notifications?limit=50 | Уведомления; фильтры unread_only, plant_id, type, before_id, after_id |
| GET | /notifications/unread-count | Число непрочитанных |
| POST | /notifications/read-all | Отметить все; plant_id необязателен |
| POST | /notifications/{id}/read | Отметить одно |
| DELETE | /notifications/{id} | Удалить |
| POST | /notifications/test | Тестовое уведомление |
| GET | /push/public-key | VAPID public key, без токена |
| POST | /push/subscribe | JSON endpoint, keys (p256dh и auth) |
| POST | /push/unsubscribe | JSON endpoint |
| POST | /push/test | Проверить отправку push |

Старый GET /device/care возвращает 410 — используйте GET /plants/{id}/device/care.

Типичные коды: 200 — успешно, 201 — создано, 204 — без тела, 401/403 — персональная авторизация/доступ, 404 — объект или данные отсутствуют, 409 — конфликт состояния/регистрации, 413 — размер, 415 — формат, 422 — валидация, 429 — лимит, 503 — внешний сервис недоступен. Ошибка обычно имеет поле detail.

## 4. Безопасность

Открытые device/sensors методы намеренно не аутентифицируют контроллер. Идентификаторы не доказывают подлинность отправителя. Не публикуйте эти маршруты напрямую в интернете: ограничьте сетевой доступ контроллеров LAN, VPN или IP-allowlist, включите rate limiting. Прототип не защищает от подделки измерений/отчётов, захвата команд и заполнения БД запросами. Данные и управление личного профиля по-прежнему проверяют JWT. Для физических устройств используйте собственные аппаратные ограничения и безопасный режим при потере связи; статус карточки не является сигналом управления.
