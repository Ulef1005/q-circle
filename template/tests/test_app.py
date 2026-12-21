from fastapi.testclient import TestClient

from __APP_PKG__ import __version__
from __APP_PKG__.app import app


def test_health_requires_token():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 401
        assert client.get("/health", headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_health_with_token():
    with TestClient(app) as client:
        response = client.get("/health", headers={"Authorization": "Bearer test-token"})
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "version": __version__, "store": 0}


def test_static_shell():
    with TestClient(app) as client:
        for path in ("/", "/design/tokens/tokens.css", "/design/tokens/__APP_SLUG__-tokens.css", "/vendor/htm-preact-3.1.1.module.js"):
            assert client.get(path).status_code == 200
        for path in ("/design/APPROVALS.md", "/design/screens/manifest.json", "/design/tokens/../APPROVALS.md"):
            assert client.get(path).status_code == 404
