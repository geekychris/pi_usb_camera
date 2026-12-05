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
