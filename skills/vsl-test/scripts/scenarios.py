"""Opt-in local measurements and browser tests. Run via run_tests.py."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time

import pytest

sys.path.insert(0, str(Path.cwd() / 'tests'))
from test_backend import app, client
from test_rooms import PASSWORD


def test_baseline(client):
    # Timings include ASGI, TestClient and fixture database, not internet latency.
    routes = ['/health', '/health/ready', '/api/v1/courses', '/api/v1/signs?q=Xin']
    summary = {}
    for route in routes:
        assert client.get(route).status_code == 200
        samples = []
        for _ in range(30):
            start = time.perf_counter_ns()
            response = client.get(route)
            samples.append((time.perf_counter_ns() - start) / 1e6)
            assert response.status_code == 200
        samples.sort()
        summary[route] = {'n': len(samples), 'p50_ms': round(samples[14], 3),
                          'p95_ms': round(samples[28], 3), 'max_ms': round(samples[-1], 3)}
    Path(os.environ['VSL_QA_TIMES']).write_text(json.dumps(summary), encoding='utf8')


@pytest.fixture
def web_origin(client):
    import uvicorn
    from starlette.applications import Starlette
    from starlette.responses import FileResponse
    from starlette.routing import Mount, Route
    from starlette.staticfiles import StaticFiles

    dist = Path(os.environ['VSL_QA_DIST'])

    async def index(request):
        return FileResponse(dist / 'index.html')

    site = Starlette(routes=[
        Mount('/assets', app=StaticFiles(directory=dist / 'assets')),
        *[Route(path, index) for path in ('/', '/tu-dien-ky-hieu', '/dang-nhap',
                                          '/lo-trinh-hoc-tap', '/lo-trinh-hoc-tap/public')],
        Mount('/', app=app),
    ])
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(site, log_level='error', access_log=False,
                                               ws='none', lifespan='off'))
        thread = threading.Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                assert thread.is_alive() and time.monotonic() < deadline, 'Local test site unavailable'
                time.sleep(.05)
            # The React router uses 127.0.0.1 for the admin site.
            yield f'http://localhost:{port}'
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive()


@pytest.mark.parametrize('flow', ['dictionary-desktop', 'dictionary-mobile', 'learner'])
def test_browser(web_origin, flow):
    script = Path(__file__).with_name('browser.cjs')
    result = subprocess.run(['node', str(script), web_origin, flow], input=PASSWORD,
                            encoding='utf8', timeout=70)
    assert result.returncode == 0, f'Browser flow failed: {flow}'
