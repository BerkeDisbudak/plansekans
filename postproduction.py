"""Shared local media preparation, timed overlays, mix and speech alignment."""
import functools
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import store

def command(args,timeout=240):
    result=subprocess.run([str(a) for a in args],capture_output=True,timeout=timeout,
                          creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if result.returncode:
        message=result.stderr.decode("utf8","replace").strip().splitlines()
        raise ValueError("Medya işlenemedi. "+(message[-1][:280] if message else "FFmpeg hata verdi."))
    return result.stdout

def probe(file):
    return json.loads(command(["ffprobe","-v","error","-protocol_whitelist","file,pipe","-show_streams","-show_format","-of","json",file],30))

def path_for(kind,key):
    if kind not in ("clips","music") or not isinstance(key,str) or not re.fullmatch("[a-f0-9]{64}",key):
        return None
    path=store.DATA/kind/(key+(".mp4" if kind=="clips" else ".wav"))
    return path if path.is_file() else None

def prepare_media(kind,source,target):
    info=probe(source)
    duration=float(info.get("format",{}).get("duration",0))
    codec_type="video" if kind=="clips" else "audio"
    if not 0<duration<=300 or not any(s.get("codec_type")==codec_type for s in info["streams"]):
        raise ValueError("Bu dosya en fazla beş dakikalık geçerli bir medya içermeli.")
    formats=set(info["format"].get("format_name","").split(","))
    allowed={"mov","mp4"} if kind=="clips" else {"wav","mp3"}
    if not formats&allowed:
        raise ValueError("MP4 video veya WAV/MP3 müzik kullanın.")
    args=["ffmpeg","-v","error","-nostdin","-y","-protocol_whitelist","file,pipe","-i",source]
    if kind=="clips":
        args+=["-map","0:v:0","-vf","scale=960:960:force_original_aspect_ratio=decrease:force_divisible_by=2,fps=24",
               "-an","-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-movflags","+faststart"]
    else:
        args+=["-map","0:a:0","-vn","-ar","48000","-ac","2","-c:a","pcm_s16le"]
    command([*args,target])
    return duration

def finish(movie,scenes,mix,dialogue):
    data=probe(movie)
    video=next(s for s in data["streams"] if s["codec_type"]=="video")
    length=float(data["format"]["duration"])
    width,height=video["width"],video["height"]
    voice=any(s["codec_type"]=="audio" for s in data["streams"])
    if voice:
        command(["ffmpeg","-v","error","-nostdin","-y","-i",movie,"-vn","-ac","1","-ar","16000","-c:a","pcm_s16le",dialogue])
    layers=[]
    cursor=0.
    for scene in scenes:
        if scene.get("clipId"):
            item=path_for("clips",scene["clipId"])
            if not item:
                raise ValueError("Sahnedeki MP4 dosyası bulunamadı.")
            layers.append((item,scene,cursor))
        cursor+=scene["seconds"]
    music=path_for("music",mix.get("musicId"))
    if mix.get("musicId") and not music:
        raise ValueError("Projeye bağlanan müzik dosyası bulunamadı.")
    if not layers and not music and not voice:
        return
    args=["ffmpeg","-v","error","-nostdin","-y","-filter_complex_threads","2","-i",movie]
    filters=[]
    previous="0:v"
    for i,(clip,scene,scene_start) in enumerate(layers,1):
        trim=scene.get("clipIn",0)
        at=scene.get("clipAt",0)
        window=min(scene["seconds"]-at,scene.get("clipLength",scene["seconds"]))
        if window<=0:
            continue
        args+=["-ss",trim,"-t",window,"-i",clip]
        full=scene.get("clipLayout")=="full"
        w,h=(width,int(height*.80)//2*2) if full else (int(width*.46)//2*2,int(height*.36)//2*2)
        shift=scene_start+at
        input_index=args.count("-i")-1
        filters.append(f"[{input_index}:v]scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x142b28,setpts=PTS-STARTPTS+{shift:.4f}/TB[clip{i}]")
        x,y=("0",str(int(height*.05))) if full else ("W-w-W*.05","H*.09")
        filters.append(f"[{previous}][clip{i}]overlay={x}:{y}:eof_action=pass:repeatlast=0:enable='between(t,{shift:.4f},{shift+window:.4f})'[v{i}]")
        previous=f"v{i}"
    music_index=args.count("-i")
    if music:
        args+=["-stream_loop","-1","-i",music]
        volume=mix.get("musicVolume",.16)
        fade=min(.35,length/3)
        filters.append(f"[{music_index}:a]atrim=duration={length},asetpts=PTS-STARTPTS,volume={volume},afade=t=in:d={fade},afade=t=out:st={length-fade}:d={fade}[music]")
        if voice and mix.get("musicDuck",True):
            filters.extend(["[0:a]asplit=2[speech][control]","[music][control]sidechaincompress=threshold=0.025:ratio=8:attack=25:release=320[bed]","[speech][bed]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95[mixed]"])
        elif voice:
            filters.append("[0:a][music]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95[mixed]")
        else:
            filters.append("[music]anull[mixed]")
    if music or voice:
        # Delivery loudness for YouTube/Reels: one-pass EBU R128 to -14 LUFS, -1.5 dBTP (QA window is -16…-13).
        filters.append(("[mixed]" if music else "[0:a]")+"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")
    with tempfile.TemporaryDirectory(dir=movie.parent) as tmp:
        final=Path(tmp)/"mixed.mp4"
        if filters:
            args+=["-filter_complex",";".join(filters)]
        args+=["-map","0:v" if previous=="0:v" else f"[{previous}]", "-map","[a]" if music or voice else "0:a?",
               "-c:v","copy" if previous=="0:v" else "libx264","-c:a","aac","-t",length,"-movflags","+faststart",final]
        command(args,800)
        os.replace(final,movie)

@functools.lru_cache(maxsize=1)
def whisper():
    from faster_whisper import WhisperModel
    root=store.DATA/"whisper-base"
    return WhisperModel(str(root) if (root/"model.bin").is_file() else "base",device="cpu",compute_type="int8")

def transcribe(movie,dialogue,timeline=None):
    source=dialogue if dialogue.is_file() else movie
    if not any(s["codec_type"]=="audio" for s in probe(source)["streams"]):
        raise ValueError("Bu çıktıda çözümlenebilecek bir ses kanalı yok.")
    def collect(file,locale,offset):
        segments,info=whisper().transcribe(str(file),language=locale,beam_size=3,word_timestamps=True,vad_filter=True)
        words=[{"text":w.word.strip(),"start":round(w.start+offset,3),"end":round(w.end+offset,3)}
               for segment in segments for w in (segment.words or []) if w.word.strip() and w.end>w.start]
        return words,info.language
    locales={s["voiceLanguage"][:2] for s in timeline or [] if s.get("voiceLanguage") and s.get("voiceEngine")!="silent"}
    if len(locales)<=1:
        words,language=collect(source,next(iter(locales),None),0)
    else:
        words,languages,offset=[],[],0
        with tempfile.TemporaryDirectory(dir=dialogue.parent) as tmp:
            for index,scene in enumerate(timeline):
                seconds=scene["seconds"]
                if scene.get("voiceEngine")!="silent":
                    output=Path(tmp)/(str(index)+".wav")
                    command(["ffmpeg","-v","error","-ss",offset,"-i",source,"-t",seconds,"-vn","-ac","1","-ar","16000",output])
                    rows,local=collect(output,scene.get("voiceLanguage","")[:2] or None,offset)
                    if rows:
                        words.extend(rows)
                        languages.append(local)
                offset+=seconds
        language="/".join(dict.fromkeys(languages))
    if not words:
        raise ValueError("Okunabilir konuşma bulunamadı.")
    return {"language":language,"words":words,"source":"dialogue" if source==dialogue else "render"}

def word_srt(data):
    def stamp(t):
        minute,s=divmod(round(t*1000),60000)
        h,m=divmod(minute,60)
        return f"{h:02}:{m:02}:{s//1000:02},{s%1000:03}"
    return "\n\n".join(f"{i}\n{stamp(w['start'])} --> {stamp(w['end'])}\n{w['text']}" for i,w in enumerate(data["words"],1))+"\n"
