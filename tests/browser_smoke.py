"""Optional live browser check; start local servers first. Requires internet."""
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright, expect


def main():
    day = datetime.now(ZoneInfo('Africa/Casablanca')).date().isoformat()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width': 1440, 'height': 1050}, service_workers='block')
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto('http://localhost:8080', wait_until='networkidle')
        page.locator('#lat').fill('33.5731')
        page.locator('#lng').fill('-7.5898')
        page.locator('#datePicker').fill(day)
        with page.expect_response(lambda r: r.url.endswith('/predict')) as response:
            page.get_by_role('button', name='Get Forecast', exact=True).click()
        result = response.value
        assert result.status == 200, result.text()
        data = result.json()['data']
        expect(page.locator('#forecastSource')).to_contain_text('Valid at', timeout=30000)
        assert data['source'] == 'Open-Meteo'
        assert data['forecast_time'] == f'{day}T12:00'
        assert data['timezone'] == 'Africa/Casablanca'
        assert 'Africa/Casablanca' in page.locator('#currentTime').inner_text()
        assert page.locator('#currentTemp').inner_text() == str(int(data['temperature']['air_temperature'] + 0.5))
        root = Path(__file__).resolve().parents[1]
        page.screenshot(path=str(root / 'docs/weather-dashboard.png'), full_page=True)
        # A failed request must keep the successful forecast's date/location visible.
        page.route('http://localhost:5000/predict', lambda route: route.fulfill(
            status=502, content_type='application/json', body='{"error":"Weather data is temporarily unavailable"}'))
        page.get_by_role('button', name='Get Forecast', exact=True).click()
        expect(page.locator('#forecastSource')).to_contain_text('Request failed.', timeout=10000)
        assert f'Valid at {day}' in page.locator('#forecastSource').inner_text()
        page.locator('#lat').fill('91')
        page.get_by_role('button', name='Get Forecast', exact=True).click()
        assert 'valid coordinates' in page.locator('#apiError').inner_text()
        page.set_viewport_size({'width': 390, 'height': 844})
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), 'Mobile overflow'
        assert not errors, errors
        print(f'PASS: real Open-Meteo → local API → UI, {day}, Casablanca; validation, error UI, mobile width; no JS errors')
        browser.close()


if __name__ == '__main__':
    main()
