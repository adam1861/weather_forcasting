"""Location-aware hourly forecasts from the Open-Meteo Forecast API."""

from datetime import date, datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import math
import re
import logging

import requests


API_URL = "https://api.open-meteo.com/v1/forecast"
HOURLY_FIELDS = ",".join(
    (
        "temperature_2m",
        "apparent_temperature",
        "relative_humidity_2m",
        "precipitation_probability",
        "rain",
        "weather_code",
        "wind_speed_10m",
        "wind_gusts_10m",
        "pressure_msl",
        "visibility",
    )
)

SNOW_CODES = {71, 73, 75, 77, 85, 86}
FREEZING_CODES = {56, 57, 66, 67}
RAIN_CODES = {51, 53, 55, 61, 63, 65, 80, 81, 82}
STORM_CODES = {95, 96, 99}


class InvalidInput(ValueError):
    """Client validation failure, distinct from malformed upstream data."""


def validate_input(data):
    if not isinstance(data, dict) or not all(k in data for k in ('date', 'latitude', 'longitude')):
        raise InvalidInput('Missing required fields: date, latitude, longitude')
    day = data['date']
    if not isinstance(day, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day):
        raise InvalidInput('Invalid date format. Use YYYY-MM-DD')
    try:
        date.fromisoformat(day)
        coords = []
        for key, limit in (('latitude', 90), ('longitude', 180)):
            value = data[key]
            if isinstance(value, bool) or not isinstance(value, (int, float, str)):
                raise ValueError()
            value = float(value)
            if not math.isfinite(value) or not -limit <= value <= limit:
                raise ValueError()
            coords.append(value)
    except (TypeError, ValueError, OverflowError):
        raise InvalidInput('Invalid date or coordinates (latitude -90..90, longitude -180..180)') from None
    return day, *coords


def _value(hourly, field, index):
    values = hourly.get(field)
    if not isinstance(values, list) or index >= len(values):
        raise RuntimeError(f'Missing upstream field: {field}')
    value = values[index]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise RuntimeError(f'Invalid upstream field: {field}')
    return value


def forecast_response(data):
    """Shared status/error contract for Flask and Vercel; never substitutes mock data."""
    try:
        day, lat, lon = validate_input(data)
        return {'success': True, 'data': forecast_for_location(day, lat, lon)}, 200
    except InvalidInput as error:
        return {'error': str(error)}, 400
    except Exception:
        logging.exception('Open-Meteo forecast failed')
        return {'error': 'Weather data is temporarily unavailable. Please try again shortly.'}, 502


def _primary_condition(code, temperature):
    if code in SNOW_CODES:
        return "Snow"
    if code in FREEZING_CODES:
        return "Freezing"
    if code in RAIN_CODES or code in STORM_CODES:
        return "Rain"
    if code == 0:
        if temperature >= 30:
            return "Hot"
        if temperature >= 24:
            return "Warm"
        if temperature <= 8:
            return "Cool"
        return "Sun"
    if temperature >= 30:
        return "Hot"
    if temperature >= 24:
        return "Warm"
    if temperature <= 8:
        return "Cool"
    return "Mild"


def forecast_for_location(forecast_date, latitude, longitude, *, now=None):
    """Return the selected day's local-noon forecast in the app's data shape."""
    day, latitude, longitude = validate_input({
        'date': forecast_date, 'latitude': latitude, 'longitude': longitude,
    })
    response = requests.get(
        API_URL,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "hourly": HOURLY_FIELDS,
            "forecast_days": 9,
            "timezone": "auto",
            "wind_speed_unit": "ms",
        },
        timeout=(5, 15),
    )
    response.raise_for_status()
    payload = response.json()
    location_zone = ZoneInfo(payload['timezone'])
    issued_at = now if now is not None else datetime.now(timezone.utc)
    if issued_at.tzinfo is None:
        raise ValueError('now must be timezone-aware')
    local_today = issued_at.astimezone(location_zone).date()
    if not local_today <= date.fromisoformat(day) <= local_today + timedelta(days=7):
        raise InvalidInput('Select today through 7 days ahead in the selected location timezone')
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    if not times:
        raise RuntimeError("No forecast data is available for this location and date")

    target_time = f"{day}T12:00"
    index = next((i for i, value in enumerate(times) if value == target_time), None)
    if index is None:
        raise RuntimeError("No forecast data is available for the selected date")

    temperature = float(_value(hourly, "temperature_2m", index))
    feels_like = float(_value(hourly, "apparent_temperature", index))
    humidity = float(_value(hourly, "relative_humidity_2m", index))
    rain_probability = int(_value(hourly, "precipitation_probability", index))
    rain_rate = float(_value(hourly, "rain", index))
    weather_code = int(_value(hourly, "weather_code", index))
    wind_speed = float(_value(hourly, "wind_speed_10m", index))
    wind_gusts = float(_value(hourly, "wind_gusts_10m", index))
    pressure = float(_value(hourly, "pressure_msl", index))
    visibility_m = float(_value(hourly, "visibility", index))

    if weather_code in STORM_CODES:
        storm_probability = rain_probability or 100
    else:
        storm_probability = 0
    if weather_code in SNOW_CODES:
        snow_probability = rain_probability or 100
    else:
        snow_probability = 0
    visibility = "Good" if visibility_m >= 10000 else "Fair" if visibility_m >= 4000 else "Poor"
    comfort_level = (
        "Cold" if feels_like < 10 else
        "Hot" if feels_like >= 30 else
        "Pleasant" if 18 <= feels_like < 26 and humidity < 70 else
        "Comfortable"
    )

    return {
        "source": "Open-Meteo",
        "source_url": "https://open-meteo.com/",
        "requested_location": {"latitude": latitude, "longitude": longitude},
        "retrieved_at": issued_at.astimezone(timezone.utc).isoformat(),
        "field_sources": {
            "hourly": "Open-Meteo at forecast_time; precipitation_probability covers any precipitation",
            "condition_visibility_comfort": "App rules from weather_code, visibility metres, apparent temperature and humidity",
            "snow_storm": "App heuristics from weather_code and precipitation_probability; not calibrated probabilities",
        },
        "temperature": {"air_temperature": temperature, "feels_like": feels_like},
        "humidity": {"percentage": humidity},
        "weather_conditions": {
            "primary": _primary_condition(weather_code, temperature),
            "visibility": visibility,
            "storm_probability": storm_probability,
        },
        "precipitation": {
            "rain_rate": rain_rate,
            "rain_probability": rain_probability,
            "snow_probability": snow_probability,
        },
        "wind": {"speed": wind_speed, "gusts": wind_gusts},
        "pressure": {"value": pressure},
        "comfort_index": {"comfort_level": comfort_level},
        "forecast_time": times[index],
        "timezone": payload["timezone"],
    }
