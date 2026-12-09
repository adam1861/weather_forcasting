"""Start the local API and website with dependencies already installed."""
import subprocess
import sys
import time
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    processes = []
    try:
        processes.append(subprocess.Popen([sys.executable, 'weather_model_server.py'], cwd=root))
        processes.append(subprocess.Popen([
            sys.executable, '-m', 'http.server', '8080', '--bind', '127.0.0.1',
            '--directory', 'weaza nasa',
        ], cwd=root))
        print('Website: http://localhost:8080 | Open-Meteo API: http://localhost:5000', flush=True)
        while all(p.poll() is None for p in processes):
            time.sleep(0.5)
        raise SystemExit('A server stopped. Check the output above (ports 5000 and 8080 must be free).')
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            process.wait()


if __name__ == '__main__':
    main()
