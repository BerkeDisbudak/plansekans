"use strict";
const palette={diorama:"3B diorama",engraving:"Gravür",miniature:"Minyatür",flat:"2D düz çizim",vox:"Editoryal / Vox tipi",whatif:"3B what-if"};
const shapes={box:"Kutu",sphere:"Küre",cylinder:"Silindir",ship:"Gemi",lock:"Kanal havuzu"};
const session=new Map();
const deep=value=>JSON.parse(JSON.stringify(value));
const seconds=value=>new Intl.NumberFormat("tr",{maximumFractionDigits:2}).format(value);
const clock=value=>`${Math.floor(value/60)}:${(value%60).toFixed(2).padStart(5,"0")}`;
const bound=(value,lo,hi)=>Math.min(hi,Math.max(lo,value));
const sceneTemplate=style=>({title:"Yeni sahne",seconds:4,voice:"",style:style||"diorama",objects:[]});
window.editDesk=function(container,{api,say,esc,project,jobs,save,job,tab,onDirty,draft}){
 const scenes=deep(draft||project.scenes||[]);
 const voiceTab=tab==="voice";
 const state=session.get(project.id)||{index:0};
 session.set(project.id,state);
 let index=bound(state.index,0,Math.max(0,scenes.length-1)),head=0,playing=false,lastTime=0,timer=0,frameBusy=false;
 let queuedFrame=null,sequence=0,mode="board",dirty=!!draft,takeVersion=0,updatedJobs=jobs||[];
 let voiceCatalog={voices:[],languages:{},providers:[]},zoom=Number(state.zoom)||1;
 const past=[],future=[];
 let audition=null, objectIndex=0,selectedRender="",availability="";
 const host=document.createElement("section");host.className="film-editor";container.replaceChildren(host);
 const $=s=>host.querySelector(s);
 const selected=()=>scenes[index];
 const duration=()=>scenes.reduce((n,s)=>n+s.seconds,0);
 const start=i=>scenes.slice(0,i).reduce((n,s)=>n+s.seconds,0);
 const sceneAt=t=>{let n=0;for(let i=0;i<scenes.length;i++){n+=scenes[i].seconds;if(t<n)return i}return Math.max(0,scenes.length-1)};
 const options=(items,v)=>Object.entries(items).map(([k,n])=>`<option value="${esc(k)}" ${k===v?"selected":""}>${esc(n)}</option>`).join("");
 const btn=(act,label,attrs="")=>`<button type="button" class="film-btn" data-film-act="${act}" ${attrs}>${label}</button>`;
 const relevantJobs=()=>updatedJobs.filter(j=>j.state==="done"&&["master","render","remotion","hyperframes","montage"].includes(j.kind));
 const labels={master:"Sesli film",render:"Sessiz önizleme",remotion:"Remotion",hyperframes:"HyperFrames",montage:"OpenMontage teslim"};
 let mix={...project.mix};
 function pause(){
   playing=false;cancelAnimationFrame(timer);const v=$("#film-video");if(v)v.pause();
   const play=$("#film-play");if(play)play.textContent="Oynat";
 }
 function mark(){
   dirty=true;availability="";audition=null;++takeVersion;
   if(onDirty)onDirty(true,deep(scenes));
   const b=$("#film-save");if(b)b.disabled=false;
   if($("#film-rev"))$("#film-rev").textContent="Kaydedilmemiş kurgu";
   if($("#film-audio-output"))$("#film-audio-output").replaceChildren();
 }
 function historyState(){
   if($('[data-film-act="undo"]'))$('[data-film-act="undo"]').disabled=!past.length;
   if($('[data-film-act="redo"]'))$('[data-film-act="redo"]').disabled=!future.length;
 }
 function remember(){past.push(deep(scenes));if(past.length>40)past.shift();future.length=0;historyState();}
 function restore(list,other){
   if(!list.length)return;
   other.push(deep(scenes));scenes.splice(0,scenes.length,...list.pop());
   mark();choose(bound(index,0,Math.max(0,scenes.length-1)));
 }
 function inform(text){if(host.isConnected)say(text)}
 function modeBoard(){if(mode==="board")return;pause();mode="board";const selector=$("#film-source");if(selector)selector.value="board";updateScreen()}
 function summary(){
   return `<section class="film-heading"><div><p>${voiceTab?"Sahneye özel ses, telaffuz veya kendi kaydını kullan.":`${scenes.length} sahne · ${seconds(duration())} sn / hedef ${seconds(project.profile.target)} sn · ${esc(project.format)}`}</p></div><div class="film-controls"><small id="film-rev">${dirty?"Kaydedilmemiş kurgu":"Sürüm "+project.rev}</small><button id="film-save" class="primary" data-film-act="save" ${dirty?"":"disabled"}>Değişiklikleri kaydet</button></div></section>`;
 }
 function timeline(){
   const lane=(name,content)=>`<div class="film-track"><span class="film-track-name">${name}</span><div class="film-track-cells">${scenes.map((s,i)=>`<button type="button" draggable="${name==="Görüntü"}" data-film-index="${i}" class="film-segment ${i===index?"current":""}" aria-pressed="${i===index}" style="--cell:${Math.max(56,s.seconds*28*zoom)}px">${content(s,i)}</button>`).join("")}</div></div>`;
   const rulers=voiceTab?lane("Sahneler",(s,i)=>`<span>${clock(start(i))}</span><b>${esc(s.title)}</b>`):
     lane("Görüntü",(s,i)=>`<span>${clock(start(i))} · ${seconds(s.seconds)} sn</span><b>${esc(s.title)}</b>`)+
     lane("Konuşma",s=>`<b>${s.voiceEngine==="silent"?"Sessiz":"Kanal "+(s.audioRole||"A")}</b><small>${esc(s.audioName||s.spokenText||s.voice||"")}</small>`)+
     lane("Altyazı",s=>`<b>${s.captionMode==="none"?"Kapalı":s.captionMode==="short"||s.style==="whatif"?"Kısa parçalar":"Akış"}</b><small>${s.captionMode==="none"?"":esc(s.voice)}</small>`)+
     (scenes.some(s=>s.clipId)?lane("MP4",s=>`<b>${s.clipId?"Klip katmanı":"—"}</b><small>${s.clipId?clock(s.clipAt||0):""}</small>`):"");
   return `<section class="film-timeline"><div class="film-line-head"><h3>Sahne şeridi</h3><div class="film-operations">${btn("undo","Geri al",past.length?"":"disabled")}${btn("redo","Yinele",future.length?"":"disabled")}${btn("zoom-out","−",'aria-label="Zaman çizelgesini küçült"')}${btn("zoom-in","+",'aria-label="Zaman çizelgesini büyüt"')}${btn("add","Sahne ekle")}</div></div><div class="film-lanes">${rulers}</div></section>`;
 }
 function ranges(key,label,min,max,step,value,unit){
   return `<label class="film-range">${label}<output id="out-${key}">${seconds(value)}${unit}</output><input data-field="${key}" type="range" min="${min}" max="${max}" step="${step}" value="${value}"></label>`;
 }
 function voiceSettings(s){
   const cfg=project.profile?.narrator||{};
   const named=voiceCatalog.voices.find(v=>v.id===s.voiceName);
   const language=s.voiceLanguage||named?.language||cfg.locale||window.voiceLocale(project.profile.language);
   const readiness=id=>voiceCatalog.voices.some(v=>v.engine===id&&v.language===language);
   const preferred=language.startsWith("en-")&&readiness("kokoro")?"kokoro":readiness("piper")?"piper":"windows";
   const projectEngine=cfg.engine&&cfg.engine!=="auto"&&!s.voiceLanguage?cfg.engine:preferred;
   const engine=s.voiceEngine||(s.audioId?"recording":s.voiceName?"windows":projectEngine);
   const choices=voiceCatalog.voices.filter(v=>v.engine===engine&&(v.language===language||v.language==="multi"));
   const wanted=s.voiceName||(!s.voiceEngine&&!s.voiceLanguage&&!s.audioId&&cfg.engine===engine?cfg.id:"")||choices[0]?.id||"";
   return {language,engine,choices,wanted};
 }
 function voiceForm(s){
   const {language,engine,choices,wanted}=voiceSettings(s);
   const provider=voiceCatalog.providers.find(v=>v.id===engine);
   const list=Object.fromEntries(choices.map(v=>[v.id,`${v.name} · ${v.language==="multi"?"Çok dilli":v.language}`]));
   const engines=Object.fromEntries(voiceCatalog.providers.map(v=>[v.id,v.name+(v.ready?"":" · bağlantı gerekli")]));
   const trial=engine==="elevenlabs"&&provider?.ready?btn("load-eleven","Hesaptaki sesleri getir"):"";
   const recording=s.audioId?`<div class="film-duo"><label class="film-label">WAV giriş (sn)<input data-field="audioStart" type="number" min="0" max="180" step=".01" value="${s.audioStart??0}"></label><label class="film-label">WAV çıkış (sn)<input data-field="audioEnd" type="number" min="0" max="180" step=".01" value="${s.audioEnd??s.seconds}"></label></div><p>${esc(s.audioName||"Bağlı WAV")}</p>${btn("detach","Kaydı ayır")}`:"<p>PCM WAV · en fazla 3 dakika / 12 MB</p>";
   const cfg=project.profile.narrator||{};
   if(wanted&&!list[wanted])list[wanted]=cfg.label||wanted;
   return `<div class="film-voice-grid"><div class="film-pane"><div class="film-line-head"><h3>Sahne anlatıcısı</h3><span id="film-wordcount">${wordCount(s)}</span></div><div class="film-duo"><label class="film-label">Dil<select data-field="voiceLanguage">${options(voiceCatalog.languages,language)}</select></label><label class="film-label">Ses motoru<select data-field="voiceEngine">${options(engines,engine)}</select></label></div><div class="film-duo"><label class="film-label">Konuşmacı<select data-field="voiceName" ${Object.keys(list).length?"":"disabled"}>${Object.keys(list).length?options(list,wanted):'<option>Bu dil ve motor için listelenen ses yok</option>'}</select></label><label class="film-label">Anlatıcı kanalı<select data-field="audioRole">${options({A:"A · Ana anlatıcı",B:"B · İkinci anlatıcı",C:"C · Alıntı / konuk"},s.audioRole||"A")}</select></label></div><p class="hint">${esc((provider?.ready?"":provider?.status)||availability)}${trial}</p><label class="film-label">Altyazı metni<textarea data-field="voice" maxlength="2000" rows="3">${esc(s.voice||"")}</textarea></label><label class="film-label">Alternatif okuma ve telaffuz<textarea data-field="spokenText" maxlength="2000" rows="2" placeholder="Vurgu için [[kelime]]. Boşsa altyazı okunur.">${esc(s.spokenText||"")}</textarea></label>${directionControls(s,cfg)}<div class="film-sliders">${ranges("rate","Hız",.65,1.5,.01,s.rate??cfg.pace??1,"×")}${ranges("pitch","Perde",.75,1.35,.01,s.pitch??cfg.pitch??1,"×")}${ranges("volume","Seviye",0,1,.05,s.volume??cfg.level??1,"×")}</div><div class="actions">${btn("apply-role","Bu kanaldaki sahnelere uygula")}${btn("use-project-voice","Proje anlatıcısını kullan")}</div></div><div class="film-pane film-take"><div class="film-line-head"><h3>Ses provası</h3><span>${esc(provider?.name||"")}</span></div>${btn("audition","Sahneyi seslendir",'id="film-listen"')}<div id="film-audio-output"></div><div class="film-take-input"><h4>Kendi ses kaydın</h4>${recording}<label class="film-label">WAV seç<input type="file" data-upload accept=".wav,audio/wav"></label><span id="film-upload-status" aria-live="polite"></span></div></div></div>`;
 }
 function directionControls(s,cfg) {
   const tones={plain:"Doğal",documentary:"Belgesel",curious:"Meraklı",energetic:"Enerjik",warm:"Samimi"};
   return `<div class="film-duo">
     <label class="film-label">Sahne tonu<select data-field="voiceTone">${options({"":"Proje tonu",...tones},s.voiceTone||"")}</select></label>
     <label class="film-label">Vurgu (0–1)<input data-field="emphasis" type="number" min="0" max="1" step=".05" value="${s.emphasis??cfg.emphasis??0}"></label>
     <label class="film-label">Durak (ms)<input data-field="pauseMs" type="number" min="0" max="900" step="5" value="${s.pauseMs??cfg.pauseMs??0}"></label>
   </div>`;
 }
 function wordCount(s){return `${(s.spokenText||s.voice||"").trim().split(/\s+/).filter(Boolean).length} kelime`;}
 function objectForm(s){
   const objs=s.objects||[];objectIndex=bound(objectIndex,0,Math.max(0,objs.length-1));const o=objs[objectIndex];
   return `<div class="film-object"><div class="film-line-head"><h4>3B nesneler</h4>${btn("add-object","Nesne ekle")}</div>${o?`<div class="film-duo"><label class="film-label">Nesne<select data-object-select>${options(Object.fromEntries(objs.map((item,i)=>[i,`${i+1} · ${shapes[item.shape]||item.shape}`])),String(objectIndex))}</select></label><label class="film-label">Biçim<select data-object-field="shape">${options(shapes,o.shape)}</select></label></div><label class="film-label film-color">Malzeme rengi<input type="color" data-object-field="color" value="${esc(o.color)}"></label>${["position","size",...(o.end?["end"]:[])].map(k=>`<fieldset class="film-triples"><legend>${k==="position"?"Başlangıç konumu":k==="end"?"Bitiş konumu":"Boyut"}</legend>${["X","Y","Z"].map((a,j)=>`<label>${a}<input type="number" data-vector="${k}" data-axis="${j}" value="${o[k][j]}" min="${k==="size"?.01:-100}" max="100" step=".1"></label>`).join("")}</fieldset>`).join("")}${btn("motion",o.end?"Bitiş konumunu kaldır":"Bitiş konumu ekle")} ${btn("remove-object","Nesneyi kaldır")}`:`<p>Bu sahneye ilk 3B nesneyi ekleyebilirsin.</p>`}</div>`;
 }
 function sceneTools(s) {
   return `<details class="film-detail advanced-detail" ${state.advanced?"open":""}><summary>Kamera, geçiş ve altyazı</summary>
   <label class="film-label">Ekran başlığı<input data-field="overlay" maxlength="90" value="${esc(s.overlay||"")}"></label>
   <div class="film-duo"><label class="film-label">Zoom · başlangıç<input data-field="zoomFrom" type="number" min=".5" max="2.5" step=".05" value="${s.zoomFrom??1}"></label><label class="film-label">Zoom · bitiş<input data-field="zoomTo" type="number" min=".5" max="2.5" step=".05" value="${s.zoomTo??s.zoomFrom??1}"></label></div>
   <div class="film-duo"><label class="film-label">Geçiş<select data-field="fade">${options({cut:"Kesme",in:"Açılma",out:"Kararma",both:"Açılma ve kararma"},s.fade||"cut")}</select></label><label class="film-label">Altyazı<select data-field="captionMode">${options({line:"Akış",short:"Kısa parçalar",none:"Kapalı"},s.captionMode||"line")}</select></label></div>
   <label class="film-label">Görsel katman<input type="file" data-image accept="image/jpeg,image/png,image/webp"></label>
   ${s.mediaId?`<label class="film-label">Kaynak ve lisans<input data-field="mediaCredit" maxlength="600" value="${esc(s.mediaCredit||"")}"></label>${ranges("mediaOpacity","Görsel opaklığı",.1,1,.05,s.mediaOpacity??1,"×")} ${btn("remove-image","Görseli kaldır")}`:""}
   <label class="film-label">MP4 klip katmanı<input type="file" data-film-media="clips" accept=".mp4,video/mp4"></label>
   ${s.clipId?`<video class="film-asset-preview" controls playsinline preload="metadata" src="/api/editor/media/clips/${s.clipId}"></video>
   <div class="film-duo"><label class="film-label">Kaynak giriş (sn)<input data-field="clipIn" type="number" min="0" max="300" step=".1" value="${s.clipIn||0}"></label><label class="film-label">Sahneden itibaren (sn)<input data-field="clipAt" type="number" min="0" max="60" step=".1" value="${s.clipAt||0}"></label><label class="film-label">Klip uzunluğu (sn)<input data-field="clipLength" type="number" min=".1" max="60" step=".1" value="${s.clipLength||4}"></label><label class="film-label">Yerleşim<select data-field="clipLayout">${options({pip:"Sağ üst pencere",full:"Geniş kesit"},s.clipLayout||"pip")}</select></label></div>${btn("remove-clip","Klibi kaldır")}`:""}
   <p id="film-media-status" role="status"></p></details>`;
 }
 function mixDesk(){
   return `<details class="film-pane film-mix" ${state.mixOpen?"open":""}><summary>Film müziği ve miksaj</summary>
   <label class="film-label">Fon müziği · WAV veya MP3<input type="file" data-film-media="music" accept=".wav,.mp3,audio/wav,audio/mpeg"></label>
   ${mix.musicId?`<p>${esc(mix.musicName||"Bağlı müzik")}</p><audio controls preload="metadata" src="/api/editor/media/music/${mix.musicId}"></audio>
     <label class="film-range">Müzik seviyesi <output id="film-music-value">${Math.round((mix.musicVolume??.16)*100)}%</output><input data-mix="musicVolume" type="range" min="0" max=".65" step=".01" value="${mix.musicVolume??.16}"></label>
     <label class="music-toggle"><input type="checkbox" data-mix="musicDuck" ${mix.musicDuck!==false?"checked":""}> Konuşurken müziği otomatik alçalt</label>
     <div class="actions">${btn("save-mix","Miksajı kaydet","")}${btn("remove-music","Müziği ayır")}</div>`:""}
   <p id="film-mix-status" role="status"></p></details>`;
 }
 function inspector(s){
   return `<aside class="film-pane film-inspect"><div class="film-line-head"><h3>Sahne ayarları</h3><span>${index+1} / ${scenes.length}</span></div><label class="film-label">Başlık<input type="text" data-field="title" maxlength="180" value="${esc(s.title)}"></label><div class="film-duo"><label class="film-label">Süre (sn)<input data-field="seconds" type="number" min="1" max="60" step=".1" value="${s.seconds}"></label><label class="film-label">Görsel dil<select data-field="style">${options(palette,s.style)}</select></label></div><label class="film-label">Altyazı ve ses metni<textarea data-field="voice" maxlength="2000" rows="3">${esc(s.voice||"")}</textarea></label><details class="film-detail" ${state.objects?"open":""}><summary>Nesne ve konum</summary>${objectForm(s)}</details>${sceneTools(s)}${!dirty&&s.objects?.length?`<div class="actions"><button type="button" class="film-btn" data-cmd="scene-model" data-key="${index}">3B sahneyi aç</button><a href="/api/p/${project.id}/model/${index}">GLB indir</a></div>`:""}<div class="film-operations">${btn("left","Öne al",index===0?"disabled":"")}${btn("right","Arkaya al",index===scenes.length-1?"disabled":"")}${btn("split","Buradan böl")}${btn("duplicate","Çoğalt")}${btn("remove","Kaldır")}</div></aside>`;
 }
 function monitor(){
   return `<div class="film-monitor"><div class="film-monitor-head"><span>Oynatıcı</span><select aria-label="Oynatıcı kaynağı" id="film-source"><option value="board">Taslak kurgu</option>${relevantJobs().map(j=>`<option value="${esc(j.id)}">${labels[j.kind]} · v${j.rev}</option>`).join("")}</select></div><div class="film-screen"><div id="film-board"><img id="film-frame" alt="Seçili sahne önizlemesi"><video id="film-clip-overlay" muted playsinline preload="metadata" hidden></video><div id="film-sub"></div></div><video id="film-video" controls playsinline preload="metadata" poster="/api/p/${project.id}/still/0?v=${project.rev}" hidden></video></div><div class="film-transport"><button id="film-play" data-film-act="play">Oynat</button><output id="film-clock">${clock(head)} / ${clock(duration())}</output><input id="film-scrub" aria-label="Kurgu oynatma konumu" type="range" min="0" max="${duration()}" step=".05" value="${head}"></div></div>`;
 }
 function draw(){
   if(!host.isConnected)return;pause();host.innerHTML=summary()+(!scenes.length?`<div class="film-pane"><h3>İlk sahneyi oluştur</h3>${btn("add","Sahne ekle")}</div>`:
       voiceTab?timeline()+voiceForm(selected())+mixDesk():`<div class="film-editor-grid">${monitor()}${timeline()}${inspector(selected())}</div>${mixDesk()}<div class="film-render">${btn("refresh","Çıktıları yenile")}${btn("render","Sessiz önizleme üret")}${btn("master",({remotion:"Remotion ile üret",hyperframes:"HyperFrames ile üret"})[project.profile?.engine]||"Sesli film üret")}</div>`);
   historyState();
   if(!voiceTab&&scenes.length)updateScreen();
   if(voiceTab&&audition)showAudition(audition,false);
 }
 const cache=new Map();
 function requestFrame(){
   if(voiceTab||mode!=="board"||!host.isConnected||!selected())return;
   const t=Math.round(bound((head-start(index))/selected().seconds,0,1)*12)/12;
   const image=$("#film-frame");if(!image)return;
   const snapshot=deep(selected());snapshot.title=snapshot.title.trim()||"Sahne";snapshot.seconds=bound(Number(snapshot.seconds)||1,1,60);
   const key=JSON.stringify([snapshot.style,snapshot.objects||[],snapshot.overlay,snapshot.zoomFrom,snapshot.zoomTo,snapshot.fade,snapshot.mediaId,snapshot.mediaOpacity,t,project.format]);
   const id=++sequence;
   if(cache.has(key)){image.src=cache.get(key);return}
   queuedFrame={snapshot,key,t,id};
   if(!frameBusy)flushFrame();
 }
 async function flushFrame(){
   frameBusy=true;
   try{while(queuedFrame&&host.isConnected){
      const next=queuedFrame;queuedFrame=null;
      const data=await api("editor/frame",{scene:next.snapshot,t:next.t,format:project.format});
      cache.set(next.key,data.src);if(cache.size>48)cache.delete(cache.keys().next().value);
      const img=$("#film-frame");
      if(img&&mode==="board"&&(next.id===sequence||playing))img.src=data.src;
   }}catch(e){if(!playing)inform(e.message)}finally{frameBusy=false}
 }
 function updateScreen(){
   const v=$("#film-video"), board=$("#film-board");if(!v||!board)return;
   const isVideo=mode==="video";board.hidden=isVideo;v.hidden=!isVideo;
   if(isVideo){const url=`/api/render/${selectedRender}?inline=1`;if(v.getAttribute("src")!==url)v.src=url}
   $("#film-source").value=isVideo?selectedRender:"board";
   $(".film-transport").style.display=isVideo?"none":"";
   if(!isVideo)refreshPlayhead();
 }
 function refreshPlayhead(){
   if(!$("#film-scrub"))return;
   $("#film-scrub").max=duration();$("#film-scrub").value=head;
   $("#film-clock").value=`${clock(head)} / ${clock(duration())}`;
   $("#film-sub").textContent=selected()?.captionMode==="none"?"":selected()?.voice||"";
   if($("#film-sub").textContent.length>130)$("#film-sub").textContent=$("#film-sub").textContent.slice(0,127)+"…";
   const clip=$("#film-clip-overlay"),s=selected(),local=head-start(index);
   if(clip){
     const active=s?.clipId&&local>=(s.clipAt||0)&&local<(s.clipAt||0)+(s.clipLength||s.seconds);
     clip.hidden=!active;
     if(active){
       const src="/api/editor/media/clips/"+s.clipId;
       if(clip.getAttribute("src")!==src)clip.src=src;
       clip.classList.toggle("wide",s.clipLayout==="full");
       const t=(s.clipIn||0)+local-(s.clipAt||0);
       if(clip.readyState)clip.currentTime=Math.min(t,clip.duration||t);
       else clip.onloadedmetadata=()=>{if(!clip.hidden)clip.currentTime=Math.min(t,clip.duration||t)};
     }
   }
   requestFrame();
 }
 function choose(i,at=start(i)){
   takeVersion++;pause();index=i;head=at;state.index=i;objectIndex=0;mode="board";audition=null;draw();
 }
 function play(){
   if(playing){pause();return}
   if(head>=duration()-.04){index=0;head=0;state.index=0;draw()}
   playing=true;lastTime=performance.now();$("#film-play").textContent="Durdur";let lastPaint=0;
   function tick(now){
     if(!host.isConnected||!host.querySelector("#film-play")){pause();return}
     head=Math.min(duration(),head+(now-lastTime)/1000);lastTime=now;
     const i=sceneAt(head);if(i!==index){index=i;state.index=i;objectIndex=0;const c=$(".film-inspect");if(c)c.outerHTML=inspector(selected());host.querySelectorAll(".film-segment").forEach((b,n)=>{b.classList.toggle("current",n===i);b.setAttribute("aria-pressed",String(n===i))})}
     if(now-lastPaint>120||head>=duration()){refreshPlayhead();lastPaint=now}
     if(head>=duration()){pause();return}timer=requestAnimationFrame(tick);
   }timer=requestAnimationFrame(tick);
 }
 function syncRail(){
   const rail=$(".film-timeline");if(rail){const scroll=$(".film-lanes")?.scrollLeft||0;rail.outerHTML=timeline();$(".film-lanes").scrollLeft=scroll;}
   const label=$(".film-heading p");if(label&&!voiceTab)label.textContent=`${scenes.length} sahne · ${seconds(duration())} sn · ${project.format}`;
 }
 function change(input){
   const s=selected();if(!s)return;
   const key=input.dataset.field;
   if(key){
     const isNumber=["seconds","rate","pitch","volume","audioStart","audioEnd","zoomFrom","zoomTo","mediaOpacity","clipIn","clipAt","clipLength","emphasis","pauseMs"].includes(key);
     if(isNumber&&!input.validity.valid)return;
     const next=isNumber?Number(input.value):input.value;
     if(next===s[key])return;
     if(input.tagName==="SELECT")remember();
     const effective=key==="voiceName"||key==="voiceEngine"?voiceSettings(s):null;
     if(key==="voiceTone"&&!next)delete s.voiceTone;else s[key]=next;
     if(key==="voiceName"){s.voiceEngine=effective.engine;s.voiceLanguage=effective.language}
     if(key==="voiceEngine")s.voiceLanguage=effective.language;
     if(key==="voiceLanguage"||key==="voiceEngine"){
       delete s.voiceName;
       if(key==="voiceLanguage"&&!["recording","silent"].includes(s.voiceEngine)&&!voiceCatalog.voices.some(v=>v.engine===s.voiceEngine&&v.language===next)){
         const candidate=voiceCatalog.voices.find(v=>v.language===next&&v.engine==="piper")||voiceCatalog.voices.find(v=>v.language===next);
         if(candidate&&s.voiceEngine!=="elevenlabs")s.voiceEngine=candidate.engine;
       }
       mark();draw();return;
     }
     if(key==="seconds"){head=bound(head,start(index),start(index)+s.seconds-.001)}
     const out=$("#out-"+key);if(out)out.textContent=seconds(s[key])+"×";
     if($("#film-wordcount"))$("#film-wordcount").textContent=wordCount(s);
   }else if(input.dataset.objectField||input.dataset.vector){
     const o=s.objects?.[objectIndex];if(!o)return;
     if(input.dataset.vector){if(!input.validity.valid||!input.value)return;o[input.dataset.vector][Number(input.dataset.axis)]=Number(input.value)}
     else o[input.dataset.objectField]=input.value;
   }else return;
   pause();mark();if(!voiceTab){modeBoard();syncRail();refreshPlayhead()}
 }
 function reorder(from,to){
   if(to<0||to>=scenes.length||from===to)return;
   remember();const [moved]=scenes.splice(from,1);scenes.splice(to,0,moved);mark();choose(to);
 }
 function split(){
   const s=selected();const cut=Math.round((head-start(index))*100)/100;
   if(cut<1||s.seconds-cut<1)throw Error("İki bölüm de en az 1 saniye olmalı. Oynatma imlecini sahnenin içine taşı.");
   const left=deep(s),right=deep(s),ratio=cut/s.seconds;left.seconds=cut;right.seconds=+(s.seconds-cut).toFixed(2);right.title=(s.title+" · devam").slice(0,180);
   const words=(s.voice||"").trim().split(/\s+/).filter(Boolean), midpoint=Math.round(words.length*ratio);left.voice=words.slice(0,midpoint).join(" ");right.voice=words.slice(midpoint).join(" ");
   for(let n=0;n<(s.objects||[]).length;n++){
     const obj=s.objects[n];if(!obj.end)continue;const mid=obj.position.map((a,i)=>a+(obj.end[i]-a)*ratio);
     left.objects[n].end=mid;right.objects[n].position=mid;
   }
   if(s.audioId){const sourceStart=s.audioStart||0;const sourceEnd=s.audioEnd??(sourceStart+s.seconds*(s.rate||1));const mid=Math.min(sourceEnd,sourceStart+cut*(s.rate||1));if(mid>=sourceEnd)delete right.audioId;else right.audioStart=mid;left.audioEnd=mid}
   remember();scenes.splice(index,1,left,right);mark();choose(index+1);
 }
 function showAudition(a,autoplay){
   const dest=$("#film-audio-output");if(!dest)return;
   dest.innerHTML=`<div class="film-wave" aria-hidden="true">${a.peaks.map(v=>`<i style="height:${Math.max(3,Math.round(v*100))}%"></i>`).join("")}</div><div class="film-line-head"><small>Prova · ${seconds(a.duration)} sn</small><a href="${esc(a.url)}" download="sahne.wav">WAV indir</a></div><audio controls preload="metadata" src="${esc(a.url)}"></audio>`;
   if(autoplay)dest.querySelector("audio").play().catch(()=>{});
 }
 async function upload(file){
   if(!file)return;if(file.size>12*1024*1024||file.size<44)throw Error("WAV dosyası en fazla 12 MB olabilir.");
   const target=selected();let offset=0,token="",result;
   while(offset<file.size){
     const chunk=new Uint8Array(await file.slice(offset,offset+160*1024).arrayBuffer());
     let raw="";for(let i=0;i<chunk.length;i+=0x3000)raw+=String.fromCharCode(...chunk.subarray(i,i+0x3000));
     result=await api("editor/upload",{id:token||null,offset,chunk:btoa(raw),last:offset+chunk.length===file.size});
     token=result.id||token;offset+=chunk.length;
     if($("#film-upload-status"))$("#film-upload-status").textContent=`%${Math.round(offset/file.size*100)} yüklendi`;
   }
   if(!host.isConnected)return;remember();target.voiceEngine="recording";target.audioId=result.audioId;target.audioName=file.name.slice(0,160);target.audioStart=0;target.audioEnd=result.duration;mark();draw();inform("WAV sahneye bağlandı. Değişiklikleri kaydedebilirsin.");
 }
 async function addImage(file){
   if(!file)return;
   if(file.size>20*1024*1024||!["image/jpeg","image/png","image/webp"].includes(file.type))throw Error("20 MB altında JPEG, PNG veya WebP seçin.");
   const target=selected(),image=await createImageBitmap(file);
   const resize=Math.min(1,1440/Math.max(image.width,image.height));
   const canvas=document.createElement("canvas");
   canvas.width=Math.max(1,Math.round(image.width*resize));
   canvas.height=Math.max(1,Math.round(image.height*resize));
   const ctx=canvas.getContext("2d");
   ctx.fillStyle="#eee8db";ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(image,0,0,canvas.width,canvas.height);image.close();
   let data;
   for(const quality of [.85,.68,.45]){
     data=canvas.toDataURL("image/jpeg",quality).split(",")[1];
     if(data.length<450000)break;
   }
   if(data.length>=450000)throw Error("Daha küçük bir görsel seçin.");
   const result=await api("editor/image",{image:data});
   if(!host.isConnected||!scenes.includes(target))return;
   remember();target.mediaId=result.id;target.mediaOpacity=1;delete target.mediaCredit;state.advanced=true;
   mark();modeBoard();draw();
 }
 async function addMedia(file,kind){
   if(!file)return;
   if(file.size>96*1024*1024)throw Error("Medya dosyası en fazla 96 MB olabilir.");
   const target=selected(),log=kind==="music"?"#film-mix-status":"#film-media-status";
   let token=null,result;
   for(let offset=0;offset<file.size;offset+=245760){
     const array=new Uint8Array(await file.slice(offset,offset+245760).arrayBuffer());
     let value="";for(let start=0;start<array.length;start+=16384)value+=String.fromCharCode(...array.subarray(start,start+16384));
     const last=offset+array.length===file.size;
     if($(log))$(log).textContent=last?"Medya hazırlanıyor…":"Yükleniyor… "+Math.round(offset/file.size*100)+"%";
     result=await api("editor/media",{kind,id:token,offset,last,chunk:btoa(value)});
     token=result.id;
   }
   if(!result||!host.isConnected)return;
   if(kind==="music"){mix={musicId:result.mediaId,musicName:file.name.slice(0,180),musicVolume:mix.musicVolume??.16,musicDuck:mix.musicDuck!==false};state.mixOpen=true;draw();return}
   if(!scenes.includes(target))return;
   remember();Object.assign(target,{clipId:result.mediaId,clipIn:0,clipAt:0,clipLength:Math.min(target.seconds,result.duration),clipLayout:"pip"});
   state.advanced=true;mark();draw();
 }
 async function run(act){
   const scene=selected();
   if(act==="undo"||act==="redo"){restore(act==="undo"?past:future,act==="undo"?future:past);return}
   if(act==="zoom-in"||act==="zoom-out"){zoom=bound(zoom*(act==="zoom-in"?1.4:1/1.4),.5,4);state.zoom=zoom;syncRail();return}
   if(act==="load-eleven"){const remote=await api("editor/elevenlabs");voiceCatalog.voices=[...voiceCatalog.voices.filter(v=>v.engine!=="elevenlabs"),...remote];draw();return}
   if(act==="use-project-voice"){
     if(scene.audioId)throw Error("Proje anlatıcısına geçmek için sahne kaydını ayırın.");
     remember();for(const field of ["voiceEngine","voiceLanguage","voiceName","voiceTone","emphasis","pauseMs","rate","pitch","volume"])delete scene[field];
     mark();draw();return;
   }
   if(act==="apply-role"){
     const settings=voiceSettings(scene);
     if(settings.engine==="recording")throw Error("Her sahne için ilgili WAV kaydını seçin.");
     remember();
     const cfg=project.profile.narrator||{};
     scenes.filter(s=>(s.audioRole||"A")===(scene.audioRole||"A")).forEach(s=>Object.assign(s,{voiceLanguage:settings.language,voiceEngine:settings.engine,voiceName:settings.wanted,rate:scene.rate??cfg.pace??1,pitch:scene.pitch??cfg.pitch??1,volume:scene.volume??cfg.level??1}));
     mark();draw();return;
   }
   if(act==="motion"){const o=scene.objects[objectIndex];remember();if(o.end)delete o.end;else o.end=[...o.position];mark();modeBoard();draw();return}
   if(act==="remove-image"){remember();delete scene.mediaId;delete scene.mediaCredit;delete scene.mediaOpacity;mark();modeBoard();draw();return}
   if(act==="remove-clip"){remember();for(const field of ["clipId","clipIn","clipAt","clipLength","clipLayout"])delete scene[field];mark();draw();return}
   if(act==="save-mix"||act==="remove-music"){state.mixOpen=true;await save({mix:act==="remove-music"?{}:mix,...(dirty?{scenes}:{})});return}
   if(act==="save"){
     if(scenes.some(s=>!s.title.trim()))throw Error("Her sahne için başlık yazın.");
     state.index=index;await save({scenes});return;
   }
   if(act==="add"){if(scenes.length>=32)throw Error("Kurgu en fazla 32 sahne içerebilir.");remember();scenes.splice(scenes.length?index+1:0,0,sceneTemplate(project.profile?.look));mark();choose(scenes.length===1?0:index+1);return}
   if(act==="left"||act==="right"){reorder(index,index+(act==="left"?-1:1));return}
   if(act==="split"||act==="duplicate"){if(scenes.length>=32)throw Error("Kurgu en fazla 32 sahne içerebilir.");if(act==="split"){split();return}remember();const dup=deep(scene);dup.title=(dup.title+" · kopya").slice(0,180);scenes.splice(index+1,0,dup);mark();choose(index+1);return}
   if(act==="remove"){if(!confirm("Seçili sahne kurgudan kaldırılsın mı?"))return;remember();scenes.splice(index,1);mark();choose(Math.max(0,Math.min(index,scenes.length-1)));return}
   if(act==="add-object"){scene.objects||=[];if(scene.objects.length>=32)throw Error("Bir sahneye en fazla 32 nesne eklenebilir.");remember();scene.objects.push({shape:"box",position:[0,0,0],size:[2,2,2],color:"#c78252"});objectIndex=scene.objects.length-1;state.objects=true;modeBoard();mark();draw();return}
   if(act==="remove-object"){remember();scene.objects.splice(objectIndex,1);state.objects=true;modeBoard();mark();draw();return}
   if(act==="play"){play();return}
   if(act==="refresh"){updatedJobs=await api(`p/${project.id}/jobs`);const newest=relevantJobs()[0];if(newest){selectedRender=newest.id;mode="video"}draw();return}
   if(act==="render"||act==="master"){if(JSON.stringify(mix)!==JSON.stringify(project.mix||{}))throw Error("Önce müzik miksajını kaydedin.");if(dirty)throw Error("Çıktı almadan önce kurguyu kaydedin.");await job(act);return}
   if(act==="audition"){
     const order=++takeVersion,voice=voiceSettings(scene),cfg=project.profile.narrator||{};
     if(["azure","elevenlabs"].includes(voice.engine)&&!confirm("Sahnenin okuma metni seçilen çevrimiçi ses hizmetine gönderilsin mi?"))return;
     const settings=Object.fromEntries(Object.entries({voiceTone:cfg.tone,rate:cfg.pace,pitch:cfg.pitch,volume:cfg.level,emphasis:cfg.emphasis,pauseMs:cfg.pauseMs}).filter(([,v])=>v!==undefined));
     const result=await api("editor/audition",{scene:{...settings,...scene,voiceLanguage:voice.language,voiceEngine:voice.engine,voiceName:voice.wanted}});
     if(takeVersion!==order||!host.isConnected)return;audition=result;showAudition(result,true);return;
   }
   if(act==="detach"){remember();delete scene.voiceEngine;["audioId","audioName","audioStart","audioEnd"].forEach(k=>delete scene[k]);mark();draw()}
 }
 host.addEventListener("click",async e=>{const b=e.target.closest("button");if(!b)return;
   if(b.hasAttribute("data-film-index")){choose(Number(b.dataset.filmIndex));return}
   const a=b.dataset.filmAct;if(!a)return;b.disabled=true;
   try{await run(a)}catch(err){inform(err.message)}finally{if(b.isConnected)b.disabled=false}
 });
 host.addEventListener("toggle",e=>{if(e.target.classList?.contains("film-detail")){if(e.target.classList.contains("advanced-detail"))state.advanced=e.target.open;else state.objects=e.target.open}if(e.target.classList?.contains("film-mix"))state.mixOpen=e.target.open},true);
 host.addEventListener("focusin",e=>{if(e.target.matches("textarea[data-field],input[data-field],input[data-vector]"))remember()});
 host.addEventListener("input",e=>{
   const el=e.target;
   if(el.dataset.mix){mix[el.dataset.mix]=el.type==="checkbox"?el.checked:Number(el.value);const out=$("#film-music-value");if(out)out.value=Math.round(mix.musicVolume*100)+"%";return}
   if(el.id==="film-scrub"){e.stopPropagation();pause();const t=Number(el.value),i=sceneAt(t);
     if(i!==index){index=i;state.index=i;objectIndex=0;const ins=$(".film-inspect");if(ins)ins.outerHTML=inspector(selected());syncRail()}head=t;refreshPlayhead();return}
   if(el.matches("textarea,input:not([type=file])"))change(el);
 });
 host.addEventListener("change",async e=>{
   const el=e.target;try{
     if(el.id==="film-source"){pause();selectedRender=el.value;mode=selectedRender==="board"?"board":"video";updateScreen();return}
     if(el.hasAttribute("data-upload")){await upload(el.files[0]);return}
     if(el.hasAttribute("data-image")){await addImage(el.files[0]);return}
     if(el.dataset.filmMedia){await addMedia(el.files[0],el.dataset.filmMedia);return}
     if(el.hasAttribute("data-object-select")){objectIndex=Number(el.value);state.objects=true;draw();return}
     if(el.matches("select"))change(el);
   }catch(err){inform(err.message)}
 });
 let drag=-1;
 host.addEventListener("dragstart",e=>{const b=e.target.closest("[data-film-index]");if(b){drag=Number(b.dataset.filmIndex);e.dataTransfer.effectAllowed="move";e.dataTransfer.setData("text/plain",String(drag))}});
 host.addEventListener("dragover",e=>{if(drag>=0&&e.target.closest("[data-film-index]"))e.preventDefault()});
 host.addEventListener("drop",e=>{const target=e.target.closest("[data-film-index]");if(!target||drag<0)return;e.preventDefault();reorder(drag,Number(target.dataset.filmIndex));drag=-1});
 host.addEventListener("dragend",()=>drag=-1);
 head=start(index);draw();
 if(voiceTab)window.getVoiceCatalog(api).then(data=>{if(host.isConnected){voiceCatalog={...data};draw()}}).catch(e=>{availability=e.message;draw()});

 return {destroy:pause,updateJobs(next){
   updatedJobs=next;
   const select=$("#film-source");
   if(!select)return;
   const current=select.value;
   select.innerHTML='<option value="board">Taslak kurgu</option>'+relevantJobs().map(j=>`<option value="${esc(j.id)}">${labels[j.kind]} · v${j.rev}</option>`).join("");
   select.value=current;
 }};
};
