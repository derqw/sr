# Погода рядом

Учебное веб-приложение на FastAPI для поиска погоды через публичный API Open-Meteo, сохранения наблюдений в SQLite и просмотра локальной аналитики.

## Запуск в Windows

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

Откройте http://127.0.0.1:8000. Интерактивная документация собственного REST API доступна по адресу http://127.0.0.1:8000/docs.

База создаётся при первом запуске в `data/weather.db`. Чтобы выбрать другой путь, задайте переменную `WEATHER_DB_PATH`. Для ручной инициализации также доступно `python database.py`.

## Основной сценарий

1. Введите название города: приложение находит его через Open-Meteo Geocoding API.
2. Просмотрите текущую погоду и прогноз на 7 дней из Forecast API.
3. Сохраните текущее наблюдение в локальную базу SQLite.
4. Ищите записи по городу, стране и заметке, ограничивайте диапазон температуры, изменяйте заметку или удаляйте запись.
5. Сравните температуру сохранённых наблюдений и общую статистику.

## Внешний API

- [Open-Meteo — Forecast API](https://open-meteo.com/en/docs): текущая температура, ощущаемая температура, влажность, осадки, ветер, WMO-код погоды и дневные минимум/максимум.
- [Open-Meteo — Geocoding API](https://open-meteo.com/en/docs/geocoding-api): поиск города, идентификатор места, страна, координаты и часовой пояс.
- Используются `https://geocoding-api.open-meteo.com/v1/search` и `https://api.open-meteo.com/v1/forecast`; ключ API для этого сценария не требуется.

## Структура базы данных

Таблица `weather_records` хранит снимки текущих погодных условий.

| Поле | Тип | Назначение и ограничения |
|---|---|---|
| `id` | INTEGER | Локальный первичный ключ, автоинкремент |
| `external_id` | INTEGER | Идентификатор города Open-Meteo, больше нуля |
| `city`, `country`, `admin1` | TEXT | Название города, страны и региона |
| `latitude`, `longitude` | REAL | Координаты в допустимых географических диапазонах |
| `timezone`, `observed_at` | TEXT | Часовой пояс и время погодного наблюдения |
| `temperature_c`, `feels_like_c` | REAL | Температура и ощущаемая температура, −100…80 °C |
| `humidity_pct` | INTEGER | Влажность, 0…100 % |
| `precipitation_mm`, `wind_kmh` | REAL | Осадки и скорость ветра, неотрицательные значения |
| `weather_code` | INTEGER | Неотрицательный WMO-код погоды |
| `description` | TEXT | Человекочитаемое описание WMO-кода |
| `note` | TEXT | Редактируемая заметка, до 500 символов |
| `saved_at` | TEXT | Время сохранения в UTC |

Пара `external_id + observed_at` уникальна, чтобы один снимок нельзя было сохранить повторно. Целостность дополнительно обеспечивается `NOT NULL`, `CHECK` и уникальным ограничением SQLite.

## REST API

| Метод | Путь | Назначение |
|---|---|---|
| `GET` | `/api/weather?city=Kyiv` | Найти город и получить текущую погоду с прогнозом |
| `POST` | `/api/saved` | Сохранить снимок; тело — объект погоды из `GET /api/weather` |
| `GET` | `/api/saved?search=Киев&min_temperature=0&max_temperature=20` | Найти и отфильтровать сохранённые снимки |
| `GET` | `/api/saved/{id}` | Получить локальную запись |
| `PATCH` | `/api/saved/{id}` | Изменить заметку: `{"note": "Прогулка после работы"}` |
| `DELETE` | `/api/saved/{id}` | Удалить локальную запись |
| `GET` | `/api/analysis` | Получить число записей, среднюю, минимальную и максимальную температуру |

Пример тела для `POST /api/saved`:

```json
{
  "external_id": 703448,
  "city": "Киев",
  "country": "Украина",
  "admin1": "Киев",
  "latitude": 50.42,
  "longitude": 30.49,
  "timezone": "Europe/Kyiv",
  "observed_at": "2026-10-27T11:15",
  "temperature_c": 10.6,
  "feels_like_c": 8.5,
  "humidity_pct": 69,
  "precipitation_mm": 0,
  "wind_kmh": 6.4,
  "weather_code": 3,
  "description": "Пасмурно"
}
```

Проверять запросы можно в Swagger UI `/docs` или в Postman. В Postman задайте базовый URL `http://127.0.0.1:8000`, отправьте запрос поиска `GET /api/weather?city=Kyiv`, а его ответ используйте как JSON для `POST /api/saved`.

## Обработка ошибочных сценариев

- Пустые или неверные параметры: `422 Unprocessable Entity`.
- Город не найден: `404 Not Found`.
- Внешний сервис недоступен или вернул некорректный ответ: `502 Bad Gateway`.
- Повторное сохранение того же снимка: `409 Conflict`.
- Несуществующая локальная запись для получения, редактирования или удаления: `404 Not Found`.
- Обратный диапазон температур: `422 Unprocessable Entity`.

## Проверки

```powershell
python -m unittest discover -s tests -v
```
