"""Exercise the real REST boundary from Streamlit AppTest without a TCP server."""
import pytest
from fastapi.testclient import TestClient
from app import api, client

@pytest.fixture(autouse=True)
def isolated_admin(monkeypatch, request):
    if request.node.path.name != "test_admin_cutover.py":
        from app.database import DEMO_ACCOUNTS
        monkeypatch.setitem(DEMO_ACCOUNTS, "testadmin", ("Test Admin", "ADMIN"))


@pytest.fixture(autouse=True)
def ui_http_transport(request, monkeypatch):
    if request.node.path.name not in {"test_auth_ui.py", "test_accessibility_usability.py"}:
        yield
        return
    transport = TestClient(api.app)
    def send(method, url, **kw):
        kw.pop("timeout", None)
        return transport.request(method, url, **kw)
    monkeypatch.setattr(client, "_send", send)
    yield
    transport.close()
