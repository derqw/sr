import unittest
from unittest.mock import patch

from weather_service import ExternalAPIError, get_weather


LOCATION = {
    "results": [
        {
            "id": 703448,
            "name": "Киев",
            "country": "Украина",
            "admin1": "Киев",
            "latitude": 50.45,
            "longitude": 30.52,
        }
    ]
}
FORECAST = {
    "latitude": 50.42,
    "longitude": 30.49,
    "timezone": "Europe/Kyiv",
    "current": {
        "time": "2026-10-27T11:15",
        "temperature_2m": 10.6,
        "apparent_temperature": 8.5,
        "relative_humidity_2m": 69,
        "precipitation": 0.0,
        "wind_speed_10m": 6.4,
        "weather_code": 3,
        "is_day": 1,
    },
    "daily": {
        "time": ["2026-10-27"],
        "weather_code": [61],
        "temperature_2m_min": [8.1],
        "temperature_2m_max": [12.3],
    },
}


class WeatherServiceTests(unittest.TestCase):
    @patch("weather_service._fetch_json", side_effect=[LOCATION, FORECAST])
    def test_maps_external_location_and_forecast(self, fetch):
        result = get_weather("Киев")
        self.assertEqual(result["external_id"], 703448)
        self.assertEqual(result["temperature_c"], 10.6)
        self.assertEqual(result["description"], "Пасмурно")
        self.assertEqual(result["forecast"][0]["description"], "Слабый дождь")
        self.assertEqual(fetch.call_count, 2)

    @patch("weather_service._fetch_json", return_value={"results": []})
    def test_returns_none_for_unknown_city(self, _fetch):
        self.assertIsNone(get_weather("Несуществующий город"))

    @patch("weather_service._fetch_json", side_effect=ExternalAPIError("offline"))
    def test_external_failure_is_not_hidden(self, _fetch):
        with self.assertRaisesRegex(ExternalAPIError, "offline"):
            get_weather("Киев")


if __name__ == "__main__":
    unittest.main()
