"""Store setup credentials under the current Windows user's DPAPI protection."""
import json
import os
from tempfile import NamedTemporaryFile

from runtime_paths import DATA

SERVICES = {"azure", "elevenlabs", "youtube-studio", "youtube-data"}


def credential_path(service):
    if service not in SERVICES:
        raise ValueError("Bilinmeyen bağlantı.")
    return DATA / "credentials" / (service + ".dpapi")


def read_credentials(service):
    path = credential_path(service)
    if not path.is_file():
        return {}
    try:
        import win32crypt
        _, plain = win32crypt.CryptUnprotectData(path.read_bytes(), None, None, None, 1)
        values=json.loads(plain)
        return values if isinstance(values,dict) else {}
    except Exception:
        # A file from a different Windows user is unusable for this session.
        return {}


def save_credentials(service, values):
    import win32crypt
    path = credential_path(service)
    path.parent.mkdir(parents=True, exist_ok=True)
    protected = win32crypt.CryptProtectData(json.dumps(values).encode("utf-8"), "Plansekans", None, None, None, 1)
    with NamedTemporaryFile(dir=path.parent, suffix=".pending", delete=False) as temporary:
        staging = temporary.name
        temporary.write(protected)
    try:
        os.replace(staging, path)
    finally:
        if os.path.exists(staging):
            os.unlink(staging)
