"""Start the private studio and its separate invitation-only endpoint."""
import argparse
import hashlib
import json
import os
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
    exe=WORK/"cloudflared.exe"
    if not exe.exists():
        url="https://api.github.com/repos/cloudflare/cloudflared/releases/latest"
        release=json.load(urllib.request.urlopen(url,timeout=20))
        asset=next(a for a in release["assets"] if a["name"]=="cloudflared-windows-amd64.exe")
        temp=exe.with_suffix(".download")
        urllib.request.urlretrieve(asset["browser_download_url"],temp)
        if "sha256:"+hashlib.sha256(temp.read_bytes()).hexdigest()!=asset["digest"]:
            raise RuntimeError("Tünel indirmesinin dosya özeti eşleşmedi.")
        temp.replace(exe)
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

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--share",action=argparse.BooleanOptionalAction,default=LEGACY_LAYOUT)
    args=parser.parse_args()
    DATA.mkdir(exist_ok=True,parents=True)
    runtime=venv_python(WORK/"runtime")
    if not runtime.exists():
        subprocess.run(["uv","venv","--python","3.11",str(WORK/"runtime")],check=True)
        subprocess.run(["uv","pip","install","--python",str(runtime),"-r",str(ROOT/"requirements.txt")],check=True)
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
