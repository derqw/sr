"""Client for the Open-Meteo geocoding and forecast APIs."""

from __future__ import annotations

import json
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

WEATHER_DESCRIPTIONS = {
    0: "Ясно",
    1: "Преимущественно ясно",
    2: "Переменная облачность",
    3: "Пасмурно",
    45: "Туман",
    48: "Изморозь",
    51: "Слабая морось",
    53: "Морось",
    55: "Сильная морось",
    56: "Слабый ледяной дождь",
    57: "Сильный ледяной дождь",
    61: "Слабый дождь",
    63: "Дождь",
    65: "Сильный дождь",
    66: "Слабый ледяной дождь",
    67: "Сильный ледяной дождь",
    71: "Слабый снег",
    73: "Снег",
    75: "Сильный снег",
    77: "Снежные зёрна",
    80: "Слабый ливень",
    81: "Ливень",
    82: "Сильный ливень",
    85: "Слабый снегопад",
    86: "Сильный снегопад",
    95: "Гроза",
    96: "Гроза с небольшим градом",
    99: "Гроза с сильным градом",
}


class ExternalAPIError(Exception):
    """Raised when Open-Meteo is unavailable or returns invalid data."""


def _fetch_json(url: str) -> dict:
    request = Request(url, headers={"User-Agent": "WeatherNotebook/1.0"})
    try:
        with urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ExternalAPIError("Сервис Open-Meteo временно недоступен.") from exc
    if not isinstance(payload, dict):
        raise ExternalAPIError("Open-Meteo вернул данные неожиданного формата.")
    if payload.get("error"):
        raise ExternalAPIError(
            payload.get("reason", "Open-Meteo отклонил запрос.")
        )
    return payload


def describe_weather(code: int) -> str:
    return WEATHER_DESCRIPTIONS.get(code, "Неизвестные погодные условия")


def get_weather(city: str) -> dict | None:
    """Find a city and return its current weather and seven-day forecast."""
    location_query = urlencode(
        {"name": city, "count": 1, "language": "ru", "format": "json"}
    )
    location_data = _fetch_json(f"{GEOCODING_URL}?{location_query}")
    locations = location_data.get("results") or []
    if not locations:
        return None
    if not isinstance(locations, list) or not isinstance(locations[0], dict):
        raise ExternalAPIError("Open-Meteo вернул данные неожиданного формата.")

    location = locations[0]
    forecast_query = urlencode(
        {
            "latitude": location["latitude"],
            "longitude": location["longitude"],
            "current": (
                "temperature_2m,relative_humidity_2m,apparent_temperature,"
                "is_day,precipitation,weather_code,wind_speed_10m"
            ),
            "daily": "weather_code,temperature_2m_max,temperature_2m_min",
            "forecast_days": 7,
            "timezone": "auto",
        }
    )
    forecast_data = _fetch_json(f"{FORECAST_URL}?{forecast_query}")

    try:
        current = forecast_data["current"]
        daily = forecast_data["daily"]
        weather_code = int(current["weather_code"])
        forecast = [
            {
                "date": daily["time"][index],
                "weather_code": int(daily["weather_code"][index]),
                "description": describe_weather(int(daily["weather_code"][index])),
                "temperature_min_c": daily["temperature_2m_min"][index],
                "temperature_max_c": daily["temperature_2m_max"][index],
            }
            for index in range(min(7, len(daily["time"])))
        ]
        return {
            "external_id": int(location["id"]),
            "city": location["name"],
            "country": location.get("country", ""),
            "admin1": location.get("admin1", ""),
            "latitude": float(forecast_data["latitude"]),
            "longitude": float(forecast_data["longitude"]),
            "timezone": forecast_data.get("timezone", "UTC"),
            "observed_at": current["time"],
            "temperature_c": float(current["temperature_2m"]),
            "feels_like_c": float(current["apparent_temperature"]),
            "humidity_pct": int(current["relative_humidity_2m"]),
            "precipitation_mm": float(current["precipitation"]),
            "wind_kmh": float(current["wind_speed_10m"]),
            "weather_code": weather_code,
            "description": describe_weather(weather_code),
            "is_day": bool(current["is_day"]),
            "forecast": forecast,
        }
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ExternalAPIError("Open-Meteo вернул данные неожиданного формата.") from exc
