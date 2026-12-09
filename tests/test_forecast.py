"""Focused offline checks. No model files, credentials or network required."""
from datetime import datetime, timezone
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import threading
import unittest
from unittest.mock import Mock, patch

import requests
from api.predict import handler
from weather_model_server import app
from weather_forecast import forecast_for_location, forecast_response, InvalidInput, HOURLY_FIELDS

NOW = datetime(2026, 3, 8, 0, 30, tzinfo=timezone.utc)


def payload(zone='UTC', day='2026-03-08'):
    hourly = {field: [0, 0] for field in HOURLY_FIELDS.split(',')}
    hourly.update({
        'time': [f'{day}T11:00', f'{day}T12:00'],
        'temperature_2m': [99, 18.5], 'apparent_temperature': [99, 17.2],
        'relative_humidity_2m': [99, 60], 'precipitation_probability': [99, 40],
        'rain': [99, 0.2], 'weather_code': [99, 61],
        'wind_speed_10m': [99, 2.5], 'wind_gusts_10m': [99, 4],
        'pressure_msl': [99, 1015], 'visibility': [99, 9000],
    })
    return {'timezone': zone, 'hourly': hourly}


class FixedDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW.astimezone(tz) if tz else NOW.replace(tzinfo=None)


class ForecastTests(unittest.TestCase):
    def setUp(self):
        self.response = Mock()
        self.response.json.return_value = payload()
        self.upstream = patch('weather_forecast.requests.get', return_value=self.response).start()
        patch('weather_forecast.datetime', FixedDatetime).start()
        # Expected upstream exceptions should not flood test output.
        patch('weather_forecast.logging.exception').start()
        self.addCleanup(patch.stopall)

    def test_noon_source_and_units(self):
        result = forecast_for_location('2026-03-08', 33.57, -7.59)
        self.assertEqual(result['temperature']['air_temperature'], 18.5)
        self.assertEqual(result['forecast_time'], '2026-03-08T12:00')
        self.assertEqual(result['source'], 'Open-Meteo')
        self.assertEqual(result['timezone'], 'UTC')
        self.assertEqual(result['requested_location']['longitude'], -7.59)
        self.assertEqual(result['precipitation']['rain_probability'], 40)
        self.response.raise_for_status.assert_called_once()
        params = self.upstream.call_args.kwargs
        self.assertEqual(params['params']['timezone'], 'auto')
        self.assertEqual(params['params']['wind_speed_unit'], 'ms')
        self.assertEqual(params['timeout'], (5, 15))

    def test_invalid_coordinates_before_network(self):
        for lat, lon in [(91, 0), (0, -181), ('NaN', 0), (0, 'inf'), (None, 0), (True, 0), ([], 0), ('', 0)]:
            with self.subTest(lat=lat, lon=lon):
                self.assertEqual(forecast_response({'date': '2026-03-08', 'latitude': lat, 'longitude': lon})[1], 400)
        self.upstream.assert_not_called()

    def test_strict_dates_and_missing_body(self):
        for day in ['2026-02-30', '2026-3-08', '2026-03-08T12:00', '', None, 20260308]:
            self.assertEqual(forecast_response({'date': day, 'latitude': 0, 'longitude': 0})[1], 400)
        for body in [None, [], {}, 'text']:
            self.assertEqual(forecast_response(body)[1], 400)
        self.upstream.assert_not_called()

    def test_location_date_ahead_of_utc(self):
        self.response.json.return_value = payload('Pacific/Kiritimati', '2026-03-09')
        # UTC March 8, local March 9 (+14).
        instant = datetime(2026, 3, 8, 11, tzinfo=timezone.utc)
        self.assertEqual(forecast_for_location('2026-03-09', 1.87, -157.4, now=instant)['forecast_time'], '2026-03-09T12:00')
        with self.assertRaises(InvalidInput):
            forecast_for_location('2026-03-08', 1.87, -157.4, now=instant)

    def test_location_date_behind_utc(self):
        self.response.json.return_value = payload('Pacific/Honolulu', '2026-03-07')
        self.assertEqual(forecast_for_location('2026-03-07', 21.3, -157.8, now=NOW)['forecast_time'], '2026-03-07T12:00')

    def test_dst_and_seven_day_boundary(self):
        for day in ['2026-03-08', '2026-03-15']:
            self.response.json.return_value = payload('America/New_York', day)
            # After spring DST transition; local March 8.
            result = forecast_for_location(day, 40.7, -74, now=datetime(2026, 3, 8, 16, tzinfo=timezone.utc))
            self.assertEqual(result['forecast_time'], f'{day}T12:00')
        for day in ['2026-03-07', '2026-03-16']:
            with self.assertRaises(InvalidInput):
                forecast_for_location(day, 40.7, -74, now=datetime(2026, 3, 8, 16, tzinfo=timezone.utc))

    def test_upstream_failures_are_502(self):
        for error in [requests.Timeout('timeout'), requests.ConnectionError('offline'), requests.HTTPError('429'), requests.HTTPError('500')]:
            with self.subTest(error=error):
                self.upstream.side_effect = error
                body, status = forecast_response({'date': '2026-03-08', 'latitude': 0, 'longitude': 0})
                self.assertEqual(status, 502)
                self.assertNotIn(str(error), body['error'])
        self.upstream.side_effect = None
        self.response.json.side_effect = ValueError('invalid JSON')
        self.assertEqual(forecast_response({'date': '2026-03-08', 'latitude': 0, 'longitude': 0})[1], 502)

    def test_missing_null_nonfinite_or_short_data_is_not_zero_weather(self):
        broken = []
        for bad_value in [None, float('nan'), '18', True]:
            item = payload()
            item['hourly']['temperature_2m'][1] = bad_value
            broken.append(item)
        for mutation in ['missing_noon', 'missing_field', 'short_array', 'missing_timezone']:
            item = payload()
            if mutation == 'missing_noon': item['hourly']['time'] = []
            if mutation == 'missing_field': del item['hourly']['rain']
            if mutation == 'short_array': item['hourly']['wind_speed_10m'] = [0]
            if mutation == 'missing_timezone': del item['timezone']
            broken.append(item)
        for item in broken:
            self.response.json.return_value = item
            self.assertEqual(forecast_response({'date': '2026-03-08', 'latitude': 0, 'longitude': 0})[1], 502)


class QuietHandler(handler):
    def log_message(self, *args):
        pass


class TransportTests(unittest.TestCase):
    setUp = ForecastTests.setUp

    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), QuietHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def test_flask_and_vercel_contract(self):
        valid = {'date': '2026-03-08', 'latitude': 0, 'longitude': 0}
        for data, expected in [(valid, 200), ({**valid, 'latitude': 91}, 400), ({**valid, 'date': '2026-03-08T12:00'}, 400), ([], 400), (None, 400)]:
            flask = app.test_client().post('/predict', json=data)
            conn = HTTPConnection('127.0.0.1', self.server.server_port)
            conn.request('POST', '/api/predict', json.dumps(data), {'Content-Type': 'application/json'})
            response = conn.getresponse()
            self.assertEqual(response.status, expected)
            self.assertEqual(flask.status_code, expected)
            self.assertEqual(json.loads(response.read()), flask.get_json())
            conn.close()
        self.upstream.side_effect = requests.Timeout()
        self.assertEqual(app.test_client().post('/predict', json=valid).status_code, 502)
        conn = HTTPConnection('127.0.0.1', self.server.server_port)
        conn.request('POST', '/api/predict', json.dumps(valid))
        self.assertEqual(conn.getresponse().status, 502)
        conn.close()

    def test_invalid_json(self):
        self.assertEqual(app.test_client().post('/predict', data='{', content_type='application/json').status_code, 400)
        conn = HTTPConnection('127.0.0.1', self.server.server_port)
        conn.request('POST', '/api/predict', '{')
        self.assertEqual(conn.getresponse().status, 400)
        conn.close()
        self.upstream.assert_not_called()


if __name__ == '__main__':
    unittest.main()
