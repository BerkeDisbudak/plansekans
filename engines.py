"""Build and render editable Remotion or HyperFrames compositions locally."""
from __future__ import annotations

import asyncio
import base64
import functools
import html
import io
import json
import math
import os
import shutil
import subprocess
import tempfile
import threading
import wave
import zipfile
from pathlib import Path

from mesh_export import scene_glb
from narration import speech_files
from runtime_paths import WORK
from visual import _backdrop, _bounds, _depth, _make, _pigment, _project, camera_zoom, caption_groups, media_path

TEMPLATES = Path(__file__).parent / 'engines'
RUNTIME = Path(os.environ.get('ATOLYE_ENGINE_HOME', WORK / 'engine-runtime'))
CLI = {'remotion': '@remotion/cli/remotion-cli.js', 'hyperframes': 'hyperframes/bin/hyperframes.mjs'}
LOCKS = {name: threading.Lock() for name in CLI}
FPS = 24


def _run(args, cwd, timeout):
    env = os.environ | {'DO_NOT_TRACK': '1', 'HYPERFRAMES_TELEMETRY_DISABLED': '1', 'CI': '1',
                        'HYPERFRAMES_SKIP_SKILLS': '1'}
    result = subprocess.run([str(a) for a in args], cwd=cwd, env=env, capture_output=True,
                            encoding='utf-8', errors='replace', timeout=timeout,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode:
        detail = (result.stderr + '\n' + result.stdout).strip()
        raise RuntimeError(f'{Path(str(args[0])).name} ({result.returncode}): {detail[-1900:]}')
    return result.stdout


def ensure_engine(engine):
    if engine not in CLI:
        raise ValueError('Motor Remotion veya HyperFrames olmalı.')
    root = RUNTIME / engine
    template = TEMPLATES / engine
    with LOCKS[engine]:
        root.mkdir(parents=True, exist_ok=True)
        local_lock = root / 'package-lock.json'
        desired = (template / 'package-lock.json').read_bytes()
        if not (root / 'node_modules' / CLI[engine]).is_file() or not local_lock.is_file() or local_lock.read_bytes() != desired:
            shutil.copyfile(template / 'package.json', root / 'package.json')
            local_lock.write_bytes(desired)
            npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm')
            if not npm:
                raise RuntimeError('Node.js 22+ ve npm gerekli.')
            _run([npm, 'ci', '--no-audit', '--no-fund'], root, 600)
    return root


@functools.lru_cache(maxsize=9)
def _paper(width, height, style):
    # Embed the background so the SVG remains portable in both source packages.
    image = _backdrop(width//2, height//2, style)
    binary = io.BytesIO()
    image.save(binary, 'JPEG', quality=86)
    return base64.b64encode(binary.getvalue()).decode('ascii')


def _svg(scene, width, height, key):
    """Project both geometry endpoints once; the render engines animate SVG points."""
    style = scene['style']
    objs = scene.get('objects') or []
    left, top, right, bottom = _bounds(json.dumps(objs, sort_keys=True))
    scale = min(width*.88/max(.01, right-left), height*.67/max(.01, bottom-top))
    def coordinates(points,t):
        zoom=scale*camera_zoom(scene,t)
        ox,oy=width*.5-zoom*(left+right)/2,height*.46-zoom*(top+bottom)/2
        uv = [_project(p) for p in points]
        return ' '.join(f'{ox+zoom*x:.2f},{oy+zoom*y:.2f}' for x, y in uv)

    models = [_make(objs, t) for t in (0, 1)]
    drawables = []
    for name, line in [('faces', False), ('lines', True)]:
        for a, b in zip(getattr(models[0], name), getattr(models[1], name)):
            pts, tint, tone, layer = a
            depth = sum(_depth(p) for p in pts)/len(pts) + .035*line
            drawables.append((layer, depth, line, coordinates(pts,0), coordinates(b[0],1), tint, tone))
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" viewBox="0 0 {width} {height}" aria-hidden="true">',
           f'<image width="{width}" height="{height}" href="data:image/jpeg;base64,{_paper(width,height,style)}"/>']
    if file:=media_path(scene):
        media=base64.b64encode(file.read_bytes()).decode('ascii')
        out.append(f'<image width="{width}" height="{height}" preserveAspectRatio="xMidYMid slice" opacity="{scene.get("mediaOpacity",1)}" href="data:image/jpeg;base64,{media}"/>')
    pen = max(1, min(width, height)/640)
    if style == 'engraving':
        out.append(f'<defs><pattern id="{key}-hatch" width="7" height="7" patternUnits="userSpaceOnUse">'
                   '<path d="M-1 1L1 -1M0 7L7 0M6 8L8 6" stroke="#514634" stroke-width=".8"/></pattern></defs>')
    for _, _, line, start, end, tint, tone in sorted(drawables, key=lambda d: d[:2]):
        color = '#%02x%02x%02x' % _pigment(tint, 1 if line else tone, style)
        pts = f'points="{start}"'
        if end != start:
            pts += f' data-p0="{start}" data-p1="{end}"'
        if line:
            out.append(f'<polyline {pts} fill="none" stroke="{color}" stroke-width="{max(1, tone*pen):.1f}"/>')
        else:
            stroke = {'engraving':'#64553e','miniature':'#ac945d','flat':'#183a35','vox':'#183a35'}.get(style,color)
            stroke_width = pen if style != 'diorama' else .35
            out.append(f'<polygon {pts} fill="{color}" stroke="{stroke}" stroke-width="{stroke_width:.2f}"/>')
            if style == 'engraving' and tone < 1.08:
                out.append(f'<polygon {pts} fill="url(#{key}-hatch)"/>')
    if scene.get('overlay'):
        label=scene['overlay']
        size=min(width,height)*min(.044,1.46/len(label))
        # Vertical video: below the top 14% and clear of the right 12% (Shorts/Reels UI).
        x,y,span=(width*.06,height*.16,width*.80) if height>width else (width*.08,height*.075,width*.84)
        out.append(f'<rect x="{x}" y="{y}" width="{span}" height="{size*1.85}" rx="6" fill="#173234"/>')
        out.append(f'<text x="{x+width*.015}" y="{y+size*1.25}" font-family="Arial" font-size="{size:.1f}" fill="#fff8e8">{html.escape(label)}</text>')
    return ''.join(out) + '</svg>'


def _caption_box(width, height):
    """Vertical video keeps captions above the bottom 20% and inside 14–86% horizontally."""
    return 'bottom:24%;left:14%;right:14%' if height > width else 'bottom:8%;left:10%;right:10%'


def _captions(scene, frames, portrait):
    parts=caption_groups(scene,portrait)
    if not parts:
        return []
    return [{'text': text, 'start': round(i*frames/len(parts)), 'end': round((i+1)*frames/len(parts))}
            for i,text in enumerate(parts)]


def _hyperframes(project_dir, film, runtime):
    assets = project_dir / 'assets'
    shutil.copyfile(runtime / 'node_modules/gsap/dist/gsap.min.js', assets / 'gsap.min.js')
    compositions = project_dir / 'compositions'
    compositions.mkdir()
    hosts, audio = [], []
    w,h = film['width'],film['height']
    for shot in film['shots']:
        key = shot['id']
        duration,start = shot['frames']/FPS,shot['start']/FPS
        hosts.append(f'<div id="{key}" class="clip" data-composition-id="{key}" data-composition-src="compositions/{key}.html" data-start="{start}" data-duration="{duration}" data-width="{w}" data-height="{h}" data-track-index="0" data-track-kind="graphics"></div>')
        if shot['audio']:
            track={"A":1,"B":2,"C":3}[shot["role"]]
            audio.append(f'<audio id="{key}-voice" class="clip" data-start="{start}" data-duration="{shot["audioSeconds"]}" data-track-index="{track}" src="{shot["audio"]}"></audio>')
        captions = []
        for i,part in enumerate(shot['captions']):
            captions.append(f'<div id="{key}-caption-{i}" class="clip subtitle" style="position:absolute;{_caption_box(w,h)};z-index:2;text-align:center;font:600 {round(min(w,h)*.041)}px/1.25 Arial,sans-serif;color:#fff8e8" data-start="{part["start"]/FPS}" data-duration="{(part["end"]-part["start"])/FPS}" data-track-index="2"><span style="background:#173234;border-radius:4px;padding:3px 12px;box-decoration-break:clone">{html.escape(part["text"])}</span></div>')
        edge=min(.45,duration*.3)
        entrance=f'tl.fromTo(root, {{opacity:0}}, {{opacity:1,duration:{edge},ease:"none"}}, 0);' if shot["fade"] in ("in","both") else ""
        exit=f'tl.to(root, {{opacity:0,duration:{edge},ease:"none"}}, {duration-edge});' if shot["fade"] in ("out","both") else ""
        template = f'''<template>
<style>
#{key}, #{key} .art {{position:absolute;inset:0}}
#{key} .subtitle {{position:absolute;{_caption_box(w,h)};text-align:center;font:600 {round(min(w,h)*.041)}px/1.25 Arial,sans-serif;color:#fff8e8}}
#{key} .subtitle span {{background:#173234;border-radius:4px;padding:3px 12px;box-decoration-break:clone}}
</style>
<div id="root" data-composition-id="{key}" data-width="{w}" data-height="{h}" style="position:absolute;inset:0"><div id="{key}-art" class="art" style="position:absolute;inset:0">{shot['svg']}</div>{''.join(captions)}</div>
<script>
(() => {{
  const tl = gsap.timeline({{paused:true}});
  const art = document.getElementById("{key}-art");
  const root = art.parentElement;
  for (const part of art.querySelectorAll("[data-p1]")) {{
    tl.fromTo(part, {{attr:{{points:part.dataset.p0}}}}, {{attr:{{points:part.dataset.p1}},duration:{max(1,shot['frames']-1)/FPS},ease:"none"}},0);
  }}
  {entrance}
  {exit}
  tl.to({{}}, {{duration:{duration}}}, 0);
  window.__timelines["{key}"] = tl;
}})();
</script>
</template>'''
        (compositions / (key+'.html')).write_text(template,encoding='utf-8')
    root = f'''<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>{html.escape(film['title'])}</title>
<style>html,body{{margin:0;background:#173234}}#main{{position:relative;width:{w}px;height:{h}px;overflow:hidden}}#main>.clip{{position:absolute;inset:0}}</style>
<script src="assets/gsap.min.js"></script></head><body><main id="main" data-composition-id="main" data-start="0" data-duration="{film['frames']/FPS}" data-width="{w}" data-height="{h}" data-fps="{FPS}">{''.join(hosts)}{''.join(audio)}</main>
<script>window.__timelines=window.__timelines||{{}};window.__timelines.main=gsap.timeline({{paused:true}});window.__timelines.main.to({{}},{{duration:{film['frames']/FPS}}},0);</script></body></html>'''
    (project_dir/'index.html').write_text(root,encoding='utf-8')


def _prepare(project, engine, project_dir, runtime):
    scenes = project.get('scenes') or []
    if not scenes:
        raise ValueError('Motor renderı için sahne ekleyin.')
    portrait = project.get('format') == 'Shorts'
    w,h = (1080,1920) if portrait else (1920,1080)
    asset_folder = project_dir / ('public/assets' if engine=='remotion' else 'assets')
    asset_folder.mkdir(parents=True)
    files = asyncio.run(speech_files(scenes,asset_folder)) if any(s.get('spokenText') or s.get('voice','').strip() or s.get('audioId') for s in scenes) else [None]*len(scenes)
    film = {'title': project['title'], 'fps': FPS, 'width': w, 'height': h, 'frames': 0, 'shots': []}
    timeline = []
    for index,(scene,voice) in enumerate(zip(scenes,files)):
        key = f'scene-{index+1:02}'
        audio_seconds = 0
        if voice:
            with wave.open(str(voice)) as stream:
                audio_seconds = stream.getnframes()/stream.getframerate()
        frames = max(1,math.ceil(max(float(scene['seconds']), audio_seconds)*FPS))
        timeline.append(dict(scene, seconds=frames/FPS, start=film['frames']/FPS, end=(film['frames']+frames)/FPS))
        if scene.get('objects'):
            (asset_folder/(key+'.glb')).write_bytes(scene_glb(scene))
        if file:=media_path(scene):
            shutil.copyfile(file,asset_folder/(key+'-background.jpg'))
        shot = dict(id=key, title=scene['title'], frames=frames, start=film['frames'], svg=_svg(scene,w,h,key),
                    audio='assets/'+voice.name if voice else None, audioSeconds=audio_seconds,
                    captions=_captions(scene,frames,portrait),role=scene.get("audioRole","A"),fade=scene.get("fade","cut"))
        film['shots'].append(shot)
        film['frames'] += frames
    if project.get("profile"):
        from production import validate_duration
        validate_duration(project,timeline,final=True)
    for name in ('package.json','package-lock.json'):
        shutil.copyfile(TEMPLATES/engine/name, project_dir/name)
    (project_dir/'timeline.json').write_text(json.dumps(timeline,ensure_ascii=False,indent=2),encoding='utf-8')
    if engine == 'remotion':
        shutil.copyfile(TEMPLATES/engine/'src.jsx',project_dir/'src.jsx')
        (project_dir/'film.json').write_text(json.dumps(film,ensure_ascii=False,indent=2),encoding='utf-8')
        edit = 'Sahneler, altyazılar, süreler ve SVG çizimleri film.json içinde. src.jsx kareleri ve sesi birleştirir.'
    else:
        _hyperframes(project_dir,film,runtime)
        edit = 'index.html zaman çizelgesini taşır. compositions/ içindeki her HTML dosyası sahnenin yazısını, vektör çizimlerini ve hareketini içerir.'
    (project_dir/'OKU.txt').write_text(f"{engine}\n\nNode.js 22+ ve FFmpeg ile çalışır.\n\nnpm ci\nnpm run studio\nnpm run render\n\n{edit}\nVarlık klasöründeki GLB dosyaları Blender veya Three.js ile açılır. WAV dosyaları seslendirmedir. timeline.json özgün Atölye sahnelerini ve gerçek render sürelerini içerir.\n",encoding='utf-8')
    return timeline,film


def _verify(movie,film):
    details = json.loads(_run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',movie],movie.parent,40))
    video = next((s for s in details['streams'] if s['codec_type']=='video'),{})
    if (video.get('codec_name'),video.get('width'),video.get('height'))!=('h264',film['width'],film['height']):
        raise RuntimeError('Üretilen videonun biçimi doğrulanamadı.')
    if abs(float(details['format']['duration'])-film['frames']/FPS)>.17:
        raise RuntimeError('Render süresi sahne planına uymuyor.')
    if any(s['audio'] for s in film['shots']) and not any(s['codec_type']=='audio' for s in details['streams']):
        raise RuntimeError('Seslendirme üretilen videoda bulunamadı.')


def render_engine(project:dict,engine:str,target:Path)->list[dict]:
    """Create a real local engine render and an adjacent installable source ZIP."""
    runtime = ensure_engine(engine)
    target = Path(target).resolve()
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='film-',dir=runtime) as stage, tempfile.TemporaryDirectory(dir=target.parent) as persist:
        root = Path(stage)
        source = root/'project'
        source.mkdir()
        timeline,film = _prepare(project,engine,source,runtime)
        from postproduction import path_for
        post_media=source/"postproduction"
        for scene in timeline:
            if clip:=path_for("clips",scene.get("clipId")):
                post_media.mkdir(exist_ok=True)
                shutil.copyfile(clip,post_media/clip.name)
        if music:=path_for("music",project.get("mix",{}).get("musicId")):
            post_media.mkdir(exist_ok=True)
            shutil.copyfile(music,post_media/music.name)
        if post_media.exists():
            (post_media/"mix.json").write_text(json.dumps(project.get("mix",{}),ensure_ascii=False,indent=2),encoding="utf-8")
            (post_media/"OKU.txt").write_text("Klip ve müzik kaynakları. Zamanlama üst klasördeki timeline.json içinde. Plansekans son birleştirmeyi motor renderından sonra yapar.",encoding="utf-8")
        archive = Path(persist)/'source.zip'
        # Package only authored inputs, before the CLI writes caches or preview artefacts.
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as output:
            for entry in sorted(source.rglob('*')):
                if entry.is_file():
                    output.write(entry,entry.relative_to(source))
        movie = Path(persist)/'film.mp4'
        command = ['node',runtime/'node_modules'/CLI[engine],'render']
        if engine=='remotion':
            command += [source/'src.jsx','Atolye',movie,'--concurrency=2','--public-dir='+str(source/'public')]
            _run(command,runtime,3600)
        else:
            command += [source,'--quality','delivery','--fps',str(FPS),'--workers','2','-o',movie]
            _run(command,source,3600)
        _verify(movie,film)
        os.replace(archive,target.with_suffix('.zip'))
        os.replace(movie,target)
    return timeline
