"""Start the private studio and its separate invitation-only endpoint."""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path
from runtime_paths import ROOT, WORK, DATA, LEGACY_LAYOUT, venv_python

LOCAL="http://127.0.0.1:"+os.environ.get("ATOLYE_PORT","8741")
SHARED="http://127.0.0.1:"+os.environ.get("ATOLYE_SHARED_PORT","8742")
FLAGS=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0

def hidden(args,log):
    with log.open("ab") as stream:
        return subprocess.Popen(args,cwd=ROOT,stdout=stream,stderr=stream,stdin=subprocess.DEVNULL,creationflags=FLAGS)

def alive():
    try:
        with urllib.request.urlopen(LOCAL+"/static/studio.html",timeout=2) as r:
            return b"Plansekans" in r.read(1200)
    except OSError:
        return False

def configure(python):
    entry=[str(python),str(ROOT/"mcp_server.py")]
    client={"mcpServers":{"plansekans":{"command":entry[0],"args":entry[1:]}}}
    for f in [ROOT/".mcp.json",ROOT/".gemini"/"settings.json"]:
        f.parent.mkdir(exist_ok=True)
        f.write_text(json.dumps(client,indent=2),encoding="utf-8")
    (ROOT/"opencode.json").write_text(json.dumps({"mcp":{"servers":{"plansekans":{"type":"local","command":entry}}}},indent=2),encoding="utf-8")
    (ROOT/".codex").mkdir(exist_ok=True)
    (ROOT/".codex"/"config.toml").write_text("[mcp_servers.plansekans]\ncommand = "+json.dumps(entry[0])+"\nargs = "+json.dumps(entry[1:])+"\n",encoding="utf-8")

# cloudflared is pinned and verified before every start. To upgrade, change the
# version and copy both SHA256 values from the "SHA256 Checksums" section of the
# official release notes: https://github.com/cloudflare/cloudflared/releases/tag/2026.10.7
# (values below were also re-computed from the downloaded files on 2026-11-29).
CLOUDFLARED_VERSION="2026.10.7"
CLOUDFLARED_ASSETS={
    "win32":("cloudflared-windows-amd64.exe","2493dbc168923bb3e59e5e7716f71deced92992eea9acd6e9d74f84ac7751343"),
    "linux":("cloudflared-linux-amd64","1f99fb518b83dec2ba8d870a7cc991d82a77e6196295a3d2754ba17ab9f91872"),
}

def sha256(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1<<20),b""):
            h.update(block)
    return h.hexdigest()

def cloudflared(assets=None):
    """Return a verified cloudflared binary, downloading the pinned release if needed."""
    asset,expected=(assets or CLOUDFLARED_ASSETS).get(sys.platform,(None,None))
    if not asset or platform.machine().lower() not in ("amd64","x86_64"):
        raise RuntimeError(f"Bu platform için sabitlenmiş cloudflared yok ({sys.platform}/{platform.machine()}).")
    exe=WORK/(f"cloudflared-{CLOUDFLARED_VERSION}"+(".exe" if sys.platform=="win32" else ""))
    if not exe.exists():
        temp=exe.with_name(exe.name+".download")
        urllib.request.urlretrieve(f"https://github.com/cloudflare/cloudflared/releases/download/{CLOUDFLARED_VERSION}/{asset}",temp)
        temp.replace(exe)
    actual=sha256(exe)
    if actual!=expected:
        exe.unlink(missing_ok=True)
        raise RuntimeError(f"cloudflared dosya özeti eşleşmedi; dosya silindi ve çalıştırılmadı. Beklenen {expected}, gelen {actual}.")
    if sys.platform!="win32":
        exe.chmod(0o755)
    return exe

def tunnel():
    address=DATA/"remote.txt"
    log=DATA/"tunnel.log"
    if address.exists():
        try:
            with urllib.request.urlopen(address.read_text().strip()+"/static/studio.html",timeout=5) as response:
                if b"Plansekans" in response.read(1200):
                    return
        except OSError:
            pass
    address.unlink(missing_ok=True)
    exe=cloudflared()
    offset=log.stat().st_size if log.exists() else 0
    proc=hidden([str(exe),"tunnel","--no-autoupdate","--protocol","http2","--url",SHARED],log)
    for _ in range(60):
        if proc.poll() is not None:
            break
        with log.open("rb") as f:
            f.seek(offset)
            match=re.search(rb"https://[a-z0-9-]+\.trycloudflare\.com",f.read())
        if match:
            address.write_text(match[0].decode(),encoding="ascii")
            return
        time.sleep(.5)
    raise RuntimeError("Uzak tünel açılamadı. Yerel stüdyo çalışıyor. Ağ bağlantısını kontrol edip başlatıcıyı tekrar açın.")

def ensure_runtime():
    DATA.mkdir(exist_ok=True,parents=True)
    runtime=venv_python(WORK/"runtime")
    deps=ROOT/"requirements.txt"
    stamp=runtime.parent.parent/".plansekans-requirements"
    expected=hashlib.sha256(deps.read_bytes()).hexdigest()
    if not runtime.exists():
        subprocess.run(["uv","venv","--python","3.11",str(WORK/"runtime")],check=True)
    if not stamp.is_file() or stamp.read_text(encoding="ascii")!=expected:
        subprocess.run(["uv","pip","install","--python",str(runtime),"-r",str(deps)],check=True)
        stamp.write_text(expected,encoding="ascii")
    return runtime

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--share",action=argparse.BooleanOptionalAction,default=LEGACY_LAYOUT)
    args=parser.parse_args()
    runtime=ensure_runtime()
    configure(runtime)
    if not alive():
        proc=hidden([str(runtime),"-B",str(ROOT/"app.py")],DATA/"app.log")
        for _ in range(40):
            if alive():
                break
            if proc.poll() is not None:
                raise RuntimeError("Stüdyo başlatılamadı. work/atolye-data/app.log dosyasını kontrol edin.")
            time.sleep(.25)
        else:
            raise RuntimeError("Yerel stüdyo yanıt vermedi.")
    if not args.no_browser:
        webbrowser.open(LOCAL)
    print(LOCAL)
    if args.share:
        tunnel()

if __name__=="__main__":
    main()
