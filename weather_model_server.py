"""Local Open-Meteo API (historical filename retained for compatibility)."""
from flask import Flask, request, jsonify
from flask_cors import CORS
from weather_forecast import forecast_response

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16_384
CORS(app, origins=['http://localhost:8080', 'http://127.0.0.1:8080'])

@app.route('/predict', methods=['POST'])
def predict():
    body, status = forecast_response(request.get_json(silent=True))
    return jsonify(body), status

@app.route('/health')
def health():
    return jsonify(status='healthy', forecast_source='Open-Meteo')

if __name__ == '__main__':
    app.run(debug=False, host='127.0.0.1', port=5000)
