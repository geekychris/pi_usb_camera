import base64
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402  (needs: pip install flask pytest)


@pytest.fixture
def run_main(monkeypatch):
    """Run server.main() with argv, without ffmpeg or a real listener.

    Returns a function giving the host app.run was called with (None if never)."""
    for var in ("CAMERA_USER", "CAMERA_PASSWORD", "CAMERA_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(server.CameraBroker, "start", lambda self: None)
    monkeypatch.setattr(server.CameraBroker, "stop", lambda self: None)

    def run(*argv):
        calls = []
        monkeypatch.setattr(server.app, "run", lambda **kw: calls.append(kw))
        monkeypatch.setattr(sys, "argv", ["server.py", *argv])
        try:
            server.main()
        except SystemExit:
            pass
        return calls[0]["host"] if calls else None

    return run


def test_default_bind_is_loopback(run_main):
    assert run_main() == "127.0.0.1"


def test_non_loopback_bind_without_credentials_is_refused(run_main):
    assert run_main("--host", "0.0.0.0") is None


def test_non_loopback_bind_with_token_is_allowed(run_main, monkeypatch):
    monkeypatch.setenv("CAMERA_TOKEN", "s3cret")
    assert run_main("--host", "0.0.0.0") == "0.0.0.0"


def test_auth_enforced_when_credentials_set(monkeypatch):
    class FakeBroker:
        def latest(self):
            return b"jpeg"

    monkeypatch.setattr(server, "broker", FakeBroker())
    monkeypatch.setenv("CAMERA_TOKEN", "s3cret")
    monkeypatch.setenv("CAMERA_USER", "u")
    monkeypatch.setenv("CAMERA_PASSWORD", "p")
    c = server.app.test_client()
    assert c.get("/snapshot.jpg").status_code == 401
    assert c.get("/snapshot.jpg", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert c.get("/snapshot.jpg", headers={"Authorization": "Bearer s3cret"}).status_code == 200
    basic = "Basic " + base64.b64encode(b"u:p").decode()
    assert c.get("/snapshot.jpg", headers={"Authorization": basic}).status_code == 200
