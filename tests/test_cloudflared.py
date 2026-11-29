"""cloudflared download is pinned and checked; no network (urlretrieve is faked)."""
import hashlib
import sys

import pytest

import launch

PAYLOAD = b"pretend cloudflared binary"


@pytest.fixture
def fake_download(tmp_path, monkeypatch):
    monkeypatch.setattr(launch, "WORK", tmp_path)
    monkeypatch.setattr(launch.platform, "machine", lambda: "x86_64")
    calls = []

    def retrieve(url, target):
        calls.append(url)
        target.write_bytes(PAYLOAD)

    monkeypatch.setattr(launch.urllib.request, "urlretrieve", retrieve)
    return calls


def test_pinned_url_and_hash_accepted(fake_download):
    good = {sys.platform: ("asset-name", hashlib.sha256(PAYLOAD).hexdigest())}
    exe = launch.cloudflared(good)
    assert exe.read_bytes() == PAYLOAD
    assert fake_download == [f"https://github.com/cloudflare/cloudflared/releases/download/{launch.CLOUDFLARED_VERSION}/asset-name"]
    launch.cloudflared(good)  # cached file is re-verified, not re-downloaded
    assert len(fake_download) == 1


def test_wrong_hash_deletes_and_refuses(fake_download, tmp_path):
    bad = {sys.platform: ("asset-name", "0" * 64)}
    with pytest.raises(RuntimeError, match="özeti eşleşmedi"):
        launch.cloudflared(bad)
    assert not any(tmp_path.iterdir())


def test_tampered_cached_binary_is_refused(fake_download):
    good = {sys.platform: ("asset-name", hashlib.sha256(PAYLOAD).hexdigest())}
    exe = launch.cloudflared(good)
    exe.write_bytes(b"tampered")
    with pytest.raises(RuntimeError):
        launch.cloudflared(good)
    assert not exe.exists()


def test_pinned_hashes_are_real_sha256():
    assert set(launch.CLOUDFLARED_ASSETS) == {"win32", "linux"}
    for asset, digest in launch.CLOUDFLARED_ASSETS.values():
        assert len(digest) == 64 and int(digest, 16) >= 0
