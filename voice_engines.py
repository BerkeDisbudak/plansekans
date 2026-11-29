"""Local neural voices and optional, explicitly selected cloud synthesis."""
from functools import lru_cache
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.error
import urllib.request
import wave
from xml.sax.saxutils import escape

from store import DATA
from local_credentials import read_credentials

MODELS=Path(os.getenv("ATOLYE_VOICE_MODELS",DATA))

PIPER = {
    "tr_TR-dfki-medium": ("DFKI", "tr-TR"),
    "en_US-lessac-medium": ("Lessac", "en-US"),
    "en_US-ryan-medium": ("Ryan", "en-US"),
    "de_DE-thorsten-medium": ("Thorsten", "de-DE"),
    "es_ES-sharvard-medium": ("Sharvard", "es-ES"),
    "fr_FR-siwis-medium": ("SIWIS", "fr-FR"),
}
KOKORO = {
    "af_heart": ("Heart", "en-US"), "af_bella": ("Bella", "en-US"),
    "am_michael": ("Michael", "en-US"), "am_adam": ("Adam", "en-US"),
    "bf_emma": ("Emma", "en-GB"), "bm_george": ("George", "en-GB"),
}
AZURE = {
    "tr-TR-EmelNeural": ("Emel", "tr-TR"), "tr-TR-AhmetNeural": ("Ahmet", "tr-TR"),
    "en-US-JennyNeural": ("Jenny", "en-US"), "en-US-GuyNeural": ("Guy", "en-US"),
    "en-GB-SoniaNeural": ("Sonia", "en-GB"), "de-DE-KatjaNeural": ("Katja", "de-DE"),
    "es-ES-ElviraNeural": ("Elvira", "es-ES"), "fr-FR-DeniseNeural": ("Denise", "fr-FR"),
}
LANGUAGES = {"tr-TR":"Türkçe","en-US":"İngilizce · ABD","en-GB":"İngilizce · Birleşik Krallık",
             "de-DE":"Almanca","es-ES":"İspanyolca","fr-FR":"Fransızca"}

def piper_model(key):
    return MODELS/"piper-voices"/(key+".onnx")

def piper_ready(key):
    model=piper_model(key)
    return bool(importlib.util.find_spec("piper") and model.is_file() and model.with_suffix(".onnx.json").is_file())

def kokoro_ready():
    folder=MODELS/"kokoro"
    return bool(importlib.util.find_spec("kokoro_onnx") and all((folder/name).is_file() for name in ("kokoro-v1.0.int8.onnx","voices-v1.0.bin")))

def azure_settings():
    key=os.getenv("ATOLYE_AZURE_SPEECH_KEY")
    if key:
        return key,os.getenv("ATOLYE_AZURE_SPEECH_REGION","")
    saved=read_credentials("azure")
    return saved.get("key",""),saved.get("region","")

def azure_ready():
    key,region=azure_settings()
    return bool(key and re.fullmatch(r"[a-z0-9]{2,30}",region))

def eleven_key():
    return os.getenv("ATOLYE_ELEVENLABS_KEY") or read_credentials("elevenlabs").get("key","")

def eleven_ready():
    return bool(eleven_key())

def request(url,headers,data=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers=headers,data=data),timeout=40) as response:
            return response.read(20*1024*1024)
    except urllib.error.HTTPError as err:
        raise ValueError(f"Ses sağlayıcısı isteği reddetti (HTTP {err.code}). Hesap, ses erişimi ve kotayı kontrol edin.") from None
    except OSError:
        raise ValueError("Ses sağlayıcısına erişilemedi. Ağ bağlantısını kontrol edin.") from None

def eleven_voices():
    key=eleven_key()
    if not key:
        raise ValueError("ElevenLabs hesabı henüz bağlı değil.")
    body=json.loads(request("https://api.elevenlabs.io/v2/voices?page_size=100",{"xi-api-key":key}))
    return [{"id":v["voice_id"],"name":v["name"],"language":"multi","engine":"elevenlabs"} for v in body.get("voices",[]) if v.get("voice_id") and v.get("name")]

def catalog(windows):
    windows=windows if sys.platform=="win32" else []
    voices=[v|{"engine":"windows"} for v in windows]
    for engine,data,ready in (("piper",PIPER,piper_ready),("kokoro",KOKORO,lambda _:kokoro_ready()),("azure",AZURE,lambda _:azure_ready())):
        voices.extend({"id":key,"name":name,"language":lang,"engine":engine} for key,(name,lang) in data.items() if ready(key))
    return {"voices":voices,"languages":LANGUAGES,"providers":[
        {"id":"piper","name":"Piper · yerel","ready":any(piper_ready(v) for v in PIPER),"status":"Türkçe ve çok dilli ONNX modelleri"},
        {"id":"kokoro","name":"Kokoro · yerel","ready":kokoro_ready(),"status":"İngilizce anlatıcı seti"},
        *([{"id":"windows","name":"Windows · yerel","ready":bool(windows),"status":"Windows’ta kurulu konuşmacılar"}] if sys.platform=="win32" else []),
        {"id":"azure","name":"Azure Neural · bulut","ready":azure_ready(),"status":"Yerel kurulum aracından Azure hesabını bağla" if sys.platform=="win32" else "ATOLYE_AZURE_SPEECH_KEY ve ATOLYE_AZURE_SPEECH_REGION gerekli"},
        {"id":"elevenlabs","name":"ElevenLabs · bulut","ready":eleven_ready(),"status":"Yerel kurulum aracından ElevenLabs hesabını bağla" if sys.platform=="win32" else "ATOLYE_ELEVENLABS_KEY gerekli"},
        {"id":"recording","name":"Kendi kaydım","ready":True,"status":"Sahneye yüklenen WAV dosyası"},
        {"id":"silent","name":"Sessiz","ready":True,"status":"Yalnızca görüntü ve altyazı"}]}

@lru_cache(maxsize=4)
def load_piper(key):
    from piper import PiperVoice
    return PiperVoice.load(str(piper_model(key)))

@lru_cache(maxsize=1)
def load_kokoro():
    from kokoro_onnx import Kokoro
    folder=MODELS/"kokoro"
    return Kokoro(str(folder/"kokoro-v1.0.int8.onnx"),str(folder/"voices-v1.0.bin"))

def synthesize(engine,s,output):
    key=s.get("voiceName","")
    lang=s.get("voiceLanguage","tr-TR")
    text=s.get("spokenText") or s["voice"]
    if engine=="piper":
        candidates=[k for k,v in PIPER.items() if v[1]==lang and piper_ready(k)]
        key=key or next(iter(candidates),"")
        if key not in PIPER or PIPER[key][1]!=lang or not piper_ready(key):
            raise ValueError("Bu dilde seçili Piper sesi hazır değil. Seslendirme ekranından kurulu bir ses seçin.")
        with wave.open(str(output),"wb") as wav:
            load_piper(key).synthesize_wav(text,wav)
    elif engine=="kokoro":
        key=key or next((k for k,(_,language) in KOKORO.items() if language==lang),"")
        if not kokoro_ready() or key not in KOKORO or KOKORO[key][1]!=lang:
            raise ValueError("Bu dilde seçili Kokoro sesi hazır değil.")
        import numpy as np
        samples,rate=load_kokoro().create(text,voice=key,speed=1.0,lang=lang.lower())
        with wave.open(str(output),"wb") as wav:
            wav.setparams((1,2,rate,0,"NONE","not compressed"))
            wav.writeframes((np.clip(samples,-1,1)*32767).astype("<i2").tobytes())
    elif engine=="azure":
        if not azure_ready() or key not in AZURE or AZURE[key][1]!=lang:
            raise ValueError("Azure Neural için hesabı bağlayıp bu dilde bir ses seçin.")
        subscription,region=azure_settings()
        parts=re.split(r"(\[\[[^\]]+\]\])",text)
        marked="".join(f'<prosody rate="-6%" pitch="+4%">{escape(part[2:-2])}</prosody>' if part.startswith("[[") and part.endswith("]]") else escape(part) for part in parts)
        gap=int(s.get("pauseMs",0))
        if gap:
            marked=re.sub(r"(?<=[.!?])\s+",f'<break time="{gap}ms"/> ',marked)
        ssml=f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{lang}"><voice name="{key}">{marked}</voice></speak>'
        audio=request(f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1",
                      {"Ocp-Apim-Subscription-Key":subscription,"Content-Type":"application/ssml+xml",
                       "X-Microsoft-OutputFormat":"riff-24khz-16bit-mono-pcm"},ssml.encode())
        output.write_bytes(audio)
    elif engine=="elevenlabs":
        if not eleven_ready() or not re.fullmatch(r"[A-Za-z0-9_-]{8,64}",key):
            raise ValueError("ElevenLabs için hesabı bağlayıp ses listesinden bir konuşmacı seçin.")
        strength=s.get("emphasis",0)
        body=json.dumps({"text":re.sub(r"\[\[([^\]]+)\]\]",r"\1",text),"model_id":"eleven_multilingual_v2",
                         "voice_settings":{"stability":round(.72-strength*.25,2),"similarity_boost":.78,
                                           "style":round(strength*.34,2),"use_speaker_boost":True}},ensure_ascii=False).encode()
        audio=request(f"https://api.elevenlabs.io/v1/text-to-speech/{key}?output_format=mp3_44100_128",
            {"xi-api-key":eleven_key(),"Content-Type":"application/json"},body)
        output.write_bytes(audio)
    else:
        raise ValueError("Geçersiz ses motoru.")
