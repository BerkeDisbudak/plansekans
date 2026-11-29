import asyncio
import math
import os
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from visual import render_video
import store
import production

SAMPLE_RATE=24000

def normalize(source,target,filters=None):
    args=["ffmpeg","-nostdin","-v","error","-y","-i",str(source)]
    if filters:
        args+=["-af",",".join(filters)]
    args+=["-t","300","-ac","1","-ar",str(SAMPLE_RATE),"-c:a","pcm_s16le",str(target)]
    result=subprocess.run(args,capture_output=True,timeout=50,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if result.returncode:
        raise ValueError("Ses dosyası okunamadı.")

def numeric(scene,key,default,minimum,maximum):
    value=scene.get(key,default)
    if type(value) not in (float,int) or not math.isfinite(value) or not minimum<=value<=maximum:
        raise ValueError(f"Geçersiz ses ayarı: {key}.")
    return value

def list_voices():
    if sys.platform!="win32":
        return []
    from winrt.windows.media.speechsynthesis import SpeechSynthesizer
    return [dict(id=v.id,name=v.display_name,language=v.language) for v in SpeechSynthesizer.all_voices]

def local_voice_engine(locale):
    from voice_engines import PIPER,kokoro_ready,piper_ready
    if locale.startswith("en-") and kokoro_ready():
        return "kokoro"
    return "piper" if any(lang==locale and piper_ready(key) for key,(_,lang) in PIPER.items()) else "windows"

def configured_scenes(project):
    profile=project.get("profile",{})
    config=production.narrator(profile)
    locale=config["locale"] or production.LOCALES.get(profile.get("language"),"tr-TR")
    engine=local_voice_engine(locale) if config["engine"]=="auto" else config["engine"]
    scenes=[]
    for scene in project["scenes"]:
        scene_engine=local_voice_engine(scene["voiceLanguage"]) if scene.get("voiceLanguage") and scene["voiceLanguage"]!=locale else engine
        prefs={"voiceEngine":"recording" if scene.get("audioId") else "windows" if scene.get("voiceName") else scene_engine,
               "voiceTone":config["tone"],"rate":config["pace"],"pitch":config["pitch"],"volume":config["level"],
               "emphasis":config["emphasis"],"pauseMs":config["pauseMs"]}
        if not scene.get("voiceName") or "voiceLanguage" in scene:
            prefs["voiceLanguage"]=locale
        if not any(scene.get(key) for key in ("voiceEngine","voiceLanguage","voiceName","audioId")):
            prefs["voiceName"]=config["id"]
        scenes.append(prefs|scene)
    return scenes

async def speech_files(scenes,folder,perform=True):
    voices=None
    result=[]
    for i,s in enumerate(scenes):
        output=folder/f"voice-{i}.wav"
        if perform:
            from voice_performance import join_takes,split_take
            takes=split_take(s)
            if takes:
                scratch=folder/f"takes-{i}"
                scratch.mkdir()
                files=await speech_files([chunk for chunk,_ in takes],scratch,perform=False)
                result.append(join_takes(list(zip(files,[gap for _,gap in takes])),output))
                continue
        rate=numeric(s,"rate",1,.65,1.5)
        pitch=numeric(s,"pitch",1,.75,1.35)
        volume=numeric(s,"volume",1,0,1)
        engine=s.get("voiceEngine","windows")
        if engine=="silent":
            result.append(None)
            continue
        if s.get("audioId") and (engine=="recording" or "voiceEngine" not in s):
            key=s["audioId"]
            if not isinstance(key,str) or not re.fullmatch("[a-f0-9]{64}",key):
                raise ValueError("Kayıt kimliği geçersiz.")
            source=store.DATA/"audio"/(key+".wav")
            if not source.is_file():
                raise ValueError("Sahneye bağlı ses kaydı bulunamadı.")
            start=numeric(s,"audioStart",0,0,300)
            end=numeric(s,"audioEnd",300,0,300)
            if end<=start:
                raise ValueError("Ses kaydının kesim aralığı geçersiz.")
            filters=[f"atrim=start={start}:end={end}","asetpts=PTS-STARTPTS",
                     f"asetrate={round(SAMPLE_RATE*pitch)}",f"aresample={SAMPLE_RATE}"]
            tempo=rate/pitch
            if tempo<.5:
                filters.append("atempo=0.5")
                tempo*=2
            filters.extend([f"atempo={tempo:.6f}",f"volume={volume}"])
            normalize(source,output,filters)
            result.append(output)
            continue
        if engine=="recording":
            raise ValueError("Kendi kayıt kanalını kullanmak için sahneye WAV bağlayın.")
        content=(s.get("spokenText") or s.get("voice","")).strip()
        if not content:
            result.append(None)
            continue
        if engine!="windows":
            from voice_engines import synthesize
            source=folder/f"source-{i}.{'mp3' if engine=='elevenlabs' else 'wav'}"
            synthesize(engine,s,source)
            tempo=rate/pitch
            filters=[f"asetrate={round(SAMPLE_RATE*pitch)}",f"aresample={SAMPLE_RATE}"]
            if tempo<.5:
                filters.append("atempo=0.5")
                tempo*=2
            filters.extend([f"atempo={tempo:.6f}",f"volume={volume}"])
            regular=folder/f"normalized-{i}.wav"
            normalize(source,regular)
            normalize(regular,output,filters)
            result.append(output)
            continue
        if sys.platform!="win32":
            raise ValueError("Windows konuşma sesi yalnızca Windows’ta kullanılabilir. Piper veya Kokoro sesi seçin, WAV yükleyin ya da Sessiz kullanın.")
        from winrt.windows.media.speechsynthesis import SpeechSynthesizer
        from winrt.windows.storage.streams import DataReader
        if voices is None:
            voices=list(SpeechSynthesizer.all_voices)
        wanted=s.get("voiceName")
        language=s.get("voiceLanguage","tr-TR").lower()
        voice=next((v for v in voices if v.id==wanted and v.language.lower()==language),None) if wanted and "voiceLanguage" in s else next((v for v in voices if v.id==wanted),None) if wanted else next((v for v in voices if v.language.lower()==language),None)
        if voice is None:
            raise ValueError("Seçili Windows konuşma sesi bulunamadı. Ses stüdyosundan kurulu bir ses seçin veya WAV yükleyin.")
        synth=SpeechSynthesizer()
        synth.voice=voice
        synth.options.speaking_rate=rate
        synth.options.audio_pitch=pitch
        synth.options.audio_volume=volume
        stream=await synth.synthesize_text_to_stream_async(content)
        reader=DataReader(stream)
        try:
            count=await reader.load_async(stream.size)
            buf=bytearray(count)
            reader.read_bytes(buf)
            original=folder/f"windows-{i}.wav"
            original.write_bytes(buf)
            normalize(original,output)
            result.append(output)
        finally:
            reader.close()
    return result

def narrated_video(scenes,target,fmt,project=None):
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        folder=Path(temp)
        files=asyncio.run(speech_files(scenes,folder))
        sample=next((f for f in files if f),None)
        if not sample:
            if project:
                production.validate_duration(project,scenes,final=True)
            render_video(scenes,target,fmt,master=True)
            return [s|{"seconds":round(s["seconds"]*24)/24} for s in scenes]
        with wave.open(str(sample)) as stream:
            rate,channels,width=stream.getframerate(),stream.getnchannels(),stream.getsampwidth()
        timeline=[]
        with wave.open(str(folder/"audio.wav"),"wb") as combined:
            combined.setparams((channels,width,rate,0,"NONE","not compressed"))
            for s,f in zip(scenes,files):
                audio=b""
                if f:
                    with wave.open(str(f)) as src:
                        audio=src.readframes(src.getnframes())
                frame_count=len(audio)//(width*channels)
                duration=math.ceil(max(s["seconds"],frame_count/rate)*24)/24
                timeline.append(s | {"seconds":duration})
                combined.writeframes(audio+bytes((round(duration*rate)-frame_count)*width*channels))
        if project:
            production.validate_duration(project,timeline,final=True)
        render_video(timeline,folder/"image.mp4",fmt,master=True)
        out=folder/"film.mp4"
        result=subprocess.run(["ffmpeg","-v","error","-i",str(folder/"image.mp4"),"-i",str(folder/"audio.wav"),
                        "-c:v","copy","-c:a","aac","-b:a","160k","-movflags","+faststart",str(out)],capture_output=True,
                        creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if result.returncode:
            raise ValueError("Ses ve görüntü birleştirilemedi.")
        os.replace(out,target)
        return timeline
