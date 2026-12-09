import json
from http.server import BaseHTTPRequestHandler

from weather_forecast import forecast_response


def _send_json(response, status, body):
    payload = json.dumps(body).encode("utf-8")
    response.send_response(status)
    response.send_header("Content-Type", "application/json; charset=utf-8")
    response.send_header("Content-Length", str(len(payload)))
    response.send_header("X-Content-Type-Options", "nosniff")
    response.end_headers()
    response.wfile.write(payload)


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        _send_json(self, 200, {"status": "healthy", "forecast_source": "Open-Meteo"})

    def do_POST(self):
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            if content_length <= 0 or content_length > 16_384:
                return _send_json(self, 400, {"error": "Invalid request body"})

            data = json.loads(self.rfile.read(content_length))
            body, status = forecast_response(data)
            return _send_json(self, status, body)
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            return _send_json(self, 400, {"error": f"Invalid input: {error}"})
        except Exception as error:
            print(f"Weather forecast request failed: {error}")
            return _send_json(
                self,
                502,
                {"error": "Weather data is temporarily unavailable. Please try again shortly."},
            )
