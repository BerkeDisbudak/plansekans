"""A shared prosody pass for preview and final narration."""
import re
import wave

from production import TONES

def split_take(scene):
    engine=scene.get("voiceEngine","windows")
    if engine in ("silent","recording") or (scene.get("audioId") and "voiceEngine" not in scene):
        return []
    text=scene.get("spokenText") or scene.get("voice","")
    tone=scene.get("voiceTone","plain")
    preset=TONES[tone]
    strength=scene.get("emphasis",preset["emphasis"])
    gap=round(scene.get("pauseMs",preset["pauseMs"]))
    if tone=="plain" and not strength and not gap and "[[" not in text:
        return []
    if engine in ("azure","elevenlabs"):
        return []
    chunks=[]
    for sentence in re.split(r"(?<=[.!?…])\s+",text.strip()):
        pieces=re.split(r"(\[\[[^\]]+\]\])",sentence)
        # Punctuation left after a closing [[emphasis]] has nothing to speak; engines write empty audio for it.
        spoken=[i for i,p in enumerate(pieces) if re.search(r"\w",p)]
        last=spoken[-1] if spoken else -1
        for i,piece in enumerate(pieces):
            phrase=piece.strip()
            if i not in spoken:
                continue
            marked=phrase.startswith("[[") and phrase.endswith("]]")
            question=i==last and sentence.endswith("?")
            factor=1+.09*strength if question else 1-.035*strength if i==last else 1+.035*strength if marked else 1
            pitch=max(.75,min(1.35,scene.get("pitch",preset["pitch"])*factor))
            rate=max(.65,min(1.5,scene.get("rate",preset["pace"])*(.94 if marked else 1)))
            level=min(1,scene.get("volume",1)*(.9+.1*strength if not marked else 1))
            pause=gap if i==last else round(gap*.25) if marked else 0
            chunks.append((scene|{"voice":phrase[2:-2].strip() if marked else phrase,"spokenText":"",
                                  "rate":rate,"pitch":pitch,"volume":level,"voiceTone":"plain","emphasis":0,"pauseMs":0},pause))
    if len(chunks)>40:
        raise ValueError("Bu sahnede çok fazla ses vurgusu var. Okuma metnini iki sahneye ayırın.")
    return chunks

def join_takes(parts,output):
    first=next((path for path,_ in parts if path),None)
    if first is None:
        return None
    with wave.open(str(first)) as sample:
        rate,width,channels=sample.getframerate(),sample.getsampwidth(),sample.getnchannels()
    with wave.open(str(output),"wb") as combined:
        combined.setparams((channels,width,rate,0,"NONE","not compressed"))
        actual=[(path,gap) for path,gap in parts if path]
        for i,(path,gap) in enumerate(actual):
            with wave.open(str(path)) as clip:
                combined.writeframes(clip.readframes(clip.getnframes()))
            if gap and i<len(actual)-1:
                combined.writeframes(bytes(round(rate*gap/1000)*width*channels))
    return output
