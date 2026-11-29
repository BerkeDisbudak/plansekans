"""Install optional integrations and connect accounts for the Windows host."""
import argparse
from getpass import getpass
from hashlib import file_digest
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.request import urlopen

from launch import ensure_runtime
from local_credentials import save_credentials
from runtime_paths import DATA, ROOT, WORK

OPENMONTAGE_URL="https://github.com/OpenMontageInc/OpenMontage.git"
OPENMONTAGE_REV="2e003e65fa99a0f329478a2c1cdcf26bc481933a"
PUBLIC_YOUTUBE=("yt-dlp[default]==2026.11.23","youtube-transcript-api==1.2.5")
GOOGLE_OAUTH="google-auth-oauthlib==1.5.0"
SCOPES=["https://www.googleapis.com/auth/youtube.readonly",
        "https://www.googleapis.com/auth/yt-analytics.readonly"]


def run(*args,cwd=None):
    subprocess.run([str(x) for x in args],cwd=cwd,check=True)


def uv_install(runtime,*packages):
    run("uv","pip","install","--python",runtime,*packages)


def correct_file(path, asset):
    if not path.is_file() or path.stat().st_size!=asset["size"]:
        return False
    with path.open("rb") as stream:
        return file_digest(stream,"sha256").hexdigest()==asset["sha256"]


def install_asset(folder,asset):
    folder.mkdir(parents=True,exist_ok=True)
    target=folder/asset["name"]
    if correct_file(target,asset):
        print(f"{target.name} hazır.",flush=True)
        return
    print(f"{target.name} indiriliyor…",flush=True)
    with NamedTemporaryFile(dir=folder,suffix=".part",delete=False) as temporary:
        staging=Path(temporary.name)
    try:
        last=None
        for _ in range(2):
            try:
                with urlopen(asset["url"],timeout=35) as response,staging.open("wb") as out:
                    remaining=asset["size"]
                    while chunk:=response.read(min(1024*1024,remaining+1)):
                        if len(chunk)>remaining:
                            raise ValueError(f"{target.name} indirmesi beklenen boyutu aştı.")
                        remaining-=len(chunk)
                        out.write(chunk)
                if not correct_file(staging,asset):
                    raise ValueError(f"{target.name} dosya özeti kaynakla eşleşmedi.")
                os.replace(staging,target)
                return
            except (OSError,ValueError) as exc:
                last=exc
        raise ValueError(f"{target.name} kurulamadı. {last}")
    finally:
        staging.unlink(missing_ok=True)


def install_voices(group):
    models=Path(os.environ.get("ATOLYE_VOICE_MODELS",DATA))
    files=json.loads((ROOT/"voice_assets.json").read_text(encoding="utf-8"))
    for asset in files[group]:
        install_asset(models/group,asset)


def install_montage():
    from montage_bridge import ROOT as target, PY, ready

    if ready():
        print("OpenMontage zaten hazır.",flush=True)
        return
    if not target.exists():
        target.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=target.parent,prefix="openmontage-setup-") as staging:
            source=Path(staging)/"source"
            run("git","init","--quiet",source)
            run("git","remote","add","origin",OPENMONTAGE_URL,cwd=source)
            run("git","fetch","--no-tags","--depth","1","origin",OPENMONTAGE_REV,cwd=source)
            run("git","-c","core.longpaths=true","checkout","--quiet","--detach",OPENMONTAGE_REV,cwd=source)
            source.rename(target)
    if not (target/"backlot"/"__main__.py").is_file() or not (target/"requirements.txt").is_file():
        raise ValueError("OpenMontage dizini mevcut ancak kaynak dosyaları eksik. Geçerli bir dizin için ATOLYE_OPENMONTAGE ayarla.")
    if not PY.is_file():
        run("uv","venv","--python","3.11",PY.parent.parent)
    uv_install(PY,"-r",target/"requirements.txt")
    run(PY,"-m","backlot","--help",cwd=target)
    print("OpenMontage Backlot hazır. Plansekans gerektiğinde açacak.",flush=True)


def status():
    from montage_bridge import ready
    from narration import list_voices
    from performance import youtube_connected, yt_dlp, youtube_api_key
    from voice_engines import PIPER, azure_ready, eleven_ready, kokoro_ready, piper_ready

    rows=[
        ("Piper",f"{sum(piper_ready(key) for key in PIPER)}/{len(PIPER)} konuşmacı"),
        ("Kokoro",kokoro_ready()),("Windows sesleri",bool(list_voices())),("OpenMontage",ready()),
        ("YouTube açık video verisi",bool(yt_dlp() or youtube_api_key())),
        ("YouTube transkript aracı",importlib.util.find_spec("youtube_transcript_api") is not None),
        ("YouTube Studio",youtube_connected()),("Azure Neural",azure_ready()),("ElevenLabs",eleven_ready()),
    ]
    for name in ("ffmpeg","node","codex","claude","gemini","opencode","kimi"):
        rows.append((name,bool(shutil.which(name))))
    for name,value in rows:
        print(f"{name:<26} {'Hazır' if value is True else 'Kurulum veya bağlantı gerekli' if value is False else value}")


def prompt_path(label):
    raw=input(label).strip().strip('"')
    if not raw:
        raise ValueError("Dosya yolunu girin.")
    return Path(raw)


def connect_youtube(client_file):
    from google_auth_oauthlib.flow import InstalledAppFlow
    from oauthlib.oauth2 import OAuth2Error
    from requests import RequestException
    from performance import fetch, query_report
    from datetime import date,timedelta

    try:
        installed=json.loads(client_file.read_text(encoding="utf-8-sig"))["installed"]
        credentials={k:installed[k] for k in ("client_id","client_secret")}
    except (OSError,ValueError,KeyError,TypeError):
        raise ValueError("Google Cloud’dan indirilen Masaüstü uygulaması OAuth JSON dosyasını seçin.") from None
    credentials|={"auth_uri":"https://accounts.google.com/o/oauth2/auth",
                  "token_uri":"https://oauth2.googleapis.com/token"}
    flow=InstalledAppFlow.from_client_config({"installed":credentials},SCOPES,autogenerate_code_verifier=True)
    try:
        account=flow.run_local_server(host="127.0.0.1",port=0,timeout_seconds=180,prompt="consent",
                                      authorization_prompt_message="Google onayı için tarayıcı açılıyor.",
                                      success_message="Plansekans Google onayını aldı. Bu sekmeyi kapatabilirsiniz.")
    except (OAuth2Error,RequestException,TimeoutError):
        raise ValueError("Google onayı tamamlanmadı. OAuth ayarlarını kontrol edip yeniden deneyin.") from None
    if not account.refresh_token:
        raise ValueError("Google kalıcı erişim belirteci vermedi. Hesabı yeniden bağlayın.")
    channels=fetch("https://www.googleapis.com/youtube/v3/channels",{"part":"id","mine":"true"},account.token)
    if not channels.get("items"):
        raise ValueError("Yetkilendirilen hesapta YouTube kanalı bulunamadı.")
    day=date.today()-timedelta(days=7)
    query_report(account.token,{"ids":"channel==MINE","metrics":"views","startDate":day.isoformat(),"endDate":day.isoformat()})
    save_credentials("youtube-studio",{"refresh_token":account.refresh_token,"client_id":account.client_id,
                                       "client_secret":account.client_secret})


def connect(args):
    from performance import fetch
    from voice_engines import request

    if not sys.stdin.isatty():
        raise ValueError("Hesap bağlantısını Windows terminalinde etkileşimli çalıştırın.")
    service=args.service
    if service=="youtube-studio":
        connect_youtube(args.client_secrets or prompt_path("Google OAuth JSON dosyasının yolu: "))
    else:
        region=(args.region or input("Azure Speech bölgesi (örn. westeurope): ")).strip().lower() if service=="azure" else ""
        if service=="azure" and not re.fullmatch(r"[a-z0-9]{2,30}",region):
            raise ValueError("Geçerli bir Azure bölge kodu girin.")
        key=getpass("API anahtarı: ").strip()
        if not key:
            raise ValueError("API anahtarını girin.")
        if service=="azure":
            request(f"https://{region}.tts.speech.microsoft.com/cognitiveservices/voices/list",{"Ocp-Apim-Subscription-Key":key})
        elif service=="elevenlabs":
            request("https://api.elevenlabs.io/v2/voices?page_size=1",{"xi-api-key":key})
        else:
            fetch("https://www.googleapis.com/youtube/v3/videos",{"part":"id","id":"jNQXAC9IVRw","key":key})
        save_credentials(service,{"key":key}|({"region":region} if region else {}))
    print(f"{service} bağlantısı doğrulandı ve Windows hesabına kaydedildi.",flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_subparsers(dest="action",required=True)
    actions.add_parser("status",help="Kurulum ve bağlantı durumunu göster.")
    install=actions.add_parser("install",help="Yerel bileşenleri kur.")
    for name in ("all","piper","kokoro","openmontage","youtube"):
        install.add_argument("--"+name,action="store_true")
    account=actions.add_parser("connect",help="Hesap bağlantısını bu Windows kullanıcısına kaydet.")
    account.add_argument("service",choices=("azure","elevenlabs","youtube-studio","youtube-data"))
    account.add_argument("--region")
    account.add_argument("--client-secrets",type=Path)
    args=parser.parse_args()
    if args.action=="connect" and sys.platform!="win32":
        raise ValueError("Güvenli bağlantı kaydı Windows’ta kullanılabilir. Bu platformda README’deki ortam ayarlarını kullanın.")
    runtime=ensure_runtime()
    if args.action=="connect" and args.service=="youtube-studio":
        if subprocess.run([str(runtime),"-c","import google_auth_oauthlib"],capture_output=True).returncode:
            uv_install(runtime,GOOGLE_OAUTH)
    if Path(sys.prefix).resolve()!=runtime.parent.parent.resolve():
        run(runtime,"-X","utf8","-B",Path(__file__).resolve(),*sys.argv[1:])
        return
    if args.action=="status":
        status()
    elif args.action=="connect":
        connect(args)
    else:
        defaults=not any(getattr(args,n) for n in ("piper","kokoro","openmontage","youtube"))
        components=[
            ("piper",lambda:install_voices("piper-voices")),("kokoro",lambda:install_voices("kokoro")),
            ("openmontage",install_montage),("youtube",lambda:uv_install(runtime,*PUBLIC_YOUTUBE)),
        ]
        errors=[]
        for name,install_component in components:
            if args.all or defaults or getattr(args,name):
                try:
                    install_component()
                except (OSError,ValueError,subprocess.CalledProcessError) as exc:
                    errors.append(name)
                    print(f"{name}: {exc}",file=sys.stderr,flush=True)
        status()
        if errors:
            raise SystemExit(1)


if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError) as exc:
        print(exc,file=sys.stderr)
        raise SystemExit(1) from None
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode) from None
