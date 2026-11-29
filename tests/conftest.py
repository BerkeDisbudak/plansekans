"""Every test runs against a throwaway SQLite file; no network, no model weights."""
import os
import sys
import tempfile
from pathlib import Path

# Must happen before any studio module imports runtime_paths.
_SESSION_HOME = tempfile.mkdtemp(prefix="plansekans-test-")
os.environ["ATOLYE_WORK_HOME"] = _SESSION_HOME
os.environ.pop("ATOLYE_DATA", None)
for key in ("ATOLYE_AZURE_SPEECH_KEY", "ATOLYE_ELEVENLABS_KEY"):
    os.environ.pop(key, None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest  # noqa: E402
import store  # noqa: E402


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DATA", tmp_path)
    # Modules that did `from store import DATA` keep their own binding; point them here too.
    for name in ("jobs", "voice_engines"):
        module = sys.modules.get(name)
        if module is not None and hasattr(module, "DATA"):
            monkeypatch.setattr(module, "DATA", tmp_path)
    store.initialize()
    return tmp_path


@pytest.fixture
def make_app(data):
    import app as studio

    def factory(local=True):
        flask_app = studio.application(local)
        flask_app.config["TESTING"] = True
        return flask_app

    return factory


@pytest.fixture
def owner(make_app):
    client = make_app(True).test_client()
    response = client.post("/api/session", json={})
    assert response.status_code == 200
    return client
