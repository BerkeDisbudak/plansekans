"use strict";
const $=s=>document.querySelector(s);
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const looks={diorama:"3B diorama",engraving:"Gravür",miniature:"Minyatür",flat:"2D düz çizim",vox:"Editoryal / Vox tipi",whatif:"3B what-if"};
const renders={render:"Sessiz önizleme",master:"Plansekans",remotion:"Remotion",hyperframes:"HyperFrames",montage:"OpenMontage teslim"};
const statusText={running:"Çalışıyor",queued:"İstemcide bekliyor",done:"Hazır",error:"Hata",cancelled:"İptal edildi",superseded:"Revizyon istendi"};
const pages={desk:"Yapım masası",brief:"Yapım brifi",research:"Araştırma",script:"Senaryo",edit:"Kurgu",voice:"Seslendirme",agents:"Ajan masası",per:"Kanal ve rakipler",analysis:"Video analizi",library:"Kütüphane",skills:"Beceriler"};
const symbols={desk:"M3 4h14v12H3z M3 9h14 M8 9v7",research:"M12 12l5 5 M14 8a6 6 0 1 1-12 0 6 6 0 0 1 12 0",script:"M5 2h8l3 3v13H5z M8 9h5m-5 4h5",edit:"M3 4h14v12H3z M7 4v12m6-12v12 M3 10h14",voice:"M8 4a2 2 0 0 1 4 0v6a2 2 0 0 1-4 0z M5 9a5 5 0 0 0 10 0 M10 14v4",agents:"M10 2v4m0 8v4M2 10h4m8 0h4 M7 7h6v6H7z",per:"M3 17h15 M5 15V9m5 6V4m5 11V7",analysis:"M2 15l4-5 4 2 6-8",library:"M4 3h4v14H4z M9 3h3v14H9z M13 4l3-1 3 13-3 1z"};
let home,me,p,jobs=[],flows=[],versions=[],page="desk",dirty=false,checking=false,toastTimer,editor,activeJob,pollToken=0;
let provider="codex", libraryFilter="", scriptTab="script", agentGroup="";
let agentTab="process", flowId=null, flowStep=null, flowTemplate="full-production";
const agentTabs={process:"Akışlar",catalog:"Tekil görevler",history:"Geçmiş"};
const flowRoles={research:"Konu araştırmacısı",source:"Kaynak araştırmacısı",competitor:"Rakip analisti",
 hooks:"Açılış yazarı",outline:"Hikâye editörü",script:"Senaryo yazarı",voiceplan:"Tonlama yazarı",
 scenes:"Kurgu yazarı",review:"Bağımsız editör",thumb:"Kapak editörü",metadata:"Yayın editörü",analysis:"Performans analisti"};
const flowStates={ready:"Başlatmaya hazır",starting:"Hazırlanıyor",running:"Ajan çalışıyor",queued:"İstemciden teslimat bekliyor",
 done:"Editör incelemesi bekliyor",error:"Adım hata verdi",cancelled:"Adım iptal edildi",approved:"Onaylandı",waiting:"Sırada",planned:"Planlanan adım"};
let installedSkills=[], preferenceLook="", modalNarrator;
const briefFields={angle:"Editoryal açı",payoff:"Finalde gösterilecek cevap",references:"Referanslar ve örnek alınacak teknikler",avoid:"Kaçınılacak anlatım, iddia veya görseller"};
const sceneNarratorFields=["voiceLanguage","voiceEngine","voiceName","voiceTone","rate","pitch","volume","emphasis","pauseMs"];
const textFields=new Set(["research","script","outline","hooks","review","packaging","metadata","shorts","metrics","analysis","note"]);
function localDraft(){
 try{return JSON.parse(localStorage.getItem("plansekans-draft:"+p.id)||"{}")}catch{return {}}
}
function writeLocal(data){
 try{localStorage.setItem("plansekans-draft:"+p.id,JSON.stringify(data));return true}catch{return false}
}
function rememberField(field,value){
 const data=localDraft();
 data[field]={base:data[field]?.base??p[field]??"",value};
 return writeLocal(data);
}
function clearFields(fields){
 const data=localDraft();for(const field of fields)delete data[field];writeLocal(data);
}
function rememberLocation(){
 const q=new URLSearchParams({project:p.id,view:page});if(page==="script")q.set("section",scriptTab);
 if(page==="agents"){q.set("section",agentTab);if(flowId)q.set("flow",flowId)}
 history.replaceState(null,"","/?"+q);
}
function btn(title,cmd,cls="",attrs=""){return '<button type="button" class="'+cls+'" data-cmd="'+cmd+'" '+attrs+'>'+title+'</button>'}
function attr(key,value){return 'data-'+key+'="'+esc(value)+'"'}
function opts(values,sel){const pairs=Array.isArray(values)?values.map(x=>[x,x]):Object.entries(values);return pairs.map(([k,v])=>'<option value="'+esc(k)+'" '+(k===sel?"selected":"")+'>'+esc(v)+'</option>').join("")}
function area(id,label,value,rows=5){return '<label class="field" for="'+id+'">'+label+'</label><textarea id="'+id+'" rows="'+rows+'">'+esc(value)+'</textarea>'}
function select(id,label,values,sel){return '<label class="field" for="'+id+'">'+label+'</label><select id="'+id+'">'+opts(values,sel)+'</select>'}
function input(id,label,value,type="text",extra=""){return '<label class="field" for="'+id+'">'+label+'</label><input type="'+type+'" id="'+id+'" value="'+esc(value)+'" '+extra+'>'}
function title(main,sub="",aside=""){return '<div class="pageTop"><div><h1>'+main+'</h1>'+(sub?'<div class="sub">'+sub+'</div>':'')+'</div>'+aside+'</div>'}
function section(name,body){return '<section class="card"><h2>'+name+'</h2>'+body+'</section>'}
function say(s){const el=$("#toast");el.textContent=s;el.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.hidden=true,5100)}
function modal(html){$("#modal").innerHTML=html;const el=$("#dialog");if(!el.open)el.showModal()}
async function api(path,body){const r=await fetch("/api/"+path,body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
 if(r.status===401){const e=Error("Oturum süresi doldu.");e.status=401;throw e}
 const obj=await r.json();if(!r.ok)throw Error(obj.error||"İşlem tamamlanamadı.");return obj;
}
const endpoint=x=>"p/"+p.id+(x?"/"+x:"");
const reviewNames={qa_review:"Görsel QA raporu",postmortem:"Post-mortem"};
const fromJob=j=>home.tasks[j.kind]?.name||renders[j.kind]||reviewNames[j.kind]||(j.kind==="transcribe"?"Konuşma altyazısı":j.kind);
const latest=()=>jobs.find(j=>j.state==="done"&&renders[j.kind]);
const fmtTime=t=>new Intl.DateTimeFormat("tr",{hour:"2-digit",minute:"2-digit"}).format(new Date(t*1000));
const durationLabel=seconds=>Math.floor(seconds/60)+":"+String(Math.floor(seconds%60)).padStart(2,"0");
const speechPace=()=>Math.round((p.profile.wordsPerMinute??140)*(p.profile.narrator?.pace??1));
const wordBudget=(target,pace)=>Math.round(target*pace*.88/60);
const voiceLabel=()=>p.profile.narrator?.label||({silent:"Sessiz",auto:"Otomatik konuşmacı",piper:"Piper",kokoro:"Kokoro",windows:"Windows",azure:"Azure",elevenlabs:"ElevenLabs"})[p.profile.narrator?.engine||"auto"];
const toneLabel=()=>home.tones[p.profile.narrator?.tone||"plain"].name;
const sourceStatus={verified:"Kaynakla eşleşiyor",adaptation:"Kaynak referanslı uyarlama",local:"Plansekans rehberi",changed:"Kaynak metninden farklı",missing:"Kaynak dosyası eksik"};
function originText(s){
 const info=s.provenance||{}, status=sourceStatus[info.status];
 if(!status)return "";
 return esc(status)+(info.revision?' · <a href="'+esc(info.url)+'" target="_blank" rel="noopener">'+esc(info.revision.slice(0,9))+'</a>':"");
}
function skillTrace(skills,delivery="",open=false){
 if(skills===null||skills===undefined)return "";
 if(!skills.length)return '<p class="hint">Bu görev için özel beceri eşlemesi yok.</p>';
 return '<details class="job-skills" '+(open?"open":"")+'><summary>Görev becerileri · '+skills.filter(s=>s.state==="included").length+' bağlı</summary>'+
  (delivery?'<p class="hint">'+delivery+'</p>':"")+'<ul>'+skills.map(s=>'<li><strong>'+esc(s.title)+'</strong><span>'+
   esc(s.origin)+' · '+esc(s.reason)+(s.state==="missing"?' · Dosya eksik':' · '+esc(s.sha256.slice(0,10)))+
   (originText(s)?' · '+originText(s):"")+'</span></li>').join("")+'</ul></details>';
}
function skillDelivery(j){
 if(j.provider!=="codex")return "Beceri metinleri MCP atamasının içinde sunulur.";
 return JSON.parse(j.events||"[]").some(e=>e.label==="Beceri metinleri model girdisine eklendi")?
  "Beceri metinleri model girdisine eklendi.": "Beceri metinleri bu görev için kaydedildi.";
}
function jump(next){if(!canLeave())return;dirty=false;page=next;draw()}
function canLeave(){
 if(!dirty)return true;
 if($("#beats"))rememberField("beats",readBeats());
 return Object.keys(localDraft()).length>0||confirm("Bu ekranda kaydedilmemiş değişiklikler var. Yine de ayrılsın mı?");
}
function nav(){
 $("#projectSelect").innerHTML=opts(Object.fromEntries(home.projects.map(x=>[x.id,x.title])),p.id);
 const group=(label,keys)=>'<div class="navtitle">'+label+'</div>'+keys.map(k=>'<button class="navItem '+(page===k?"sel":"")+'" data-cmd="page" '+attr("key",k)+'><svg viewBox="0 0 20 20" aria-hidden="true"><path d="'+(symbols[k]||symbols.library)+'"/></svg>'+pages[k]+'</button>').join("");
 $("#nav").innerHTML=group("Yapım",["desk","brief","research","script","edit","voice"])+group("Stüdyo",["agents","per","analysis","library","skills"]);
}
async function load(key){
 [p,jobs,flows,versions]=await Promise.all([api("p/"+key),api("p/"+key+"/jobs"),api("p/"+key+"/workflows"),api("p/"+key+"/versions")]);
 dirty=false;draw();
}
async function refreshLocal(){
 const key=p.id;
 const [j,f,v]=await Promise.all([api(endpoint("jobs")),api(endpoint("workflows")),api(endpoint("versions"))]);
 if(key!==p.id)return;
 jobs=j;flows=f;versions=v;editor?.updateJobs?.(jobs);refreshSlots();
}
async function save(changes){
 const drafts=localDraft(),fields=Object.keys(changes);
 const base=Object.fromEntries(fields.map(f=>[f,drafts[f]?.base??p[f]]));
 for(const field of fields){
  if(drafts[field]&&JSON.stringify(drafts[field].base)!==JSON.stringify(p[field])){
   const overwrite=confirm("Bu alan başka bir oturumda değişti. Bu cihazdaki taslağı güncel alanın üzerine kaydetmek istiyor musunuz?");
   if(!overwrite)return false;
   base[field]=p[field];
  }
 }
 p=await api(endpoint("save"),{rev:p.rev,changes,base});
 clearFields(fields);
 const item=home.projects.find(x=>x.id===p.id);if(item)Object.assign(item,{title:p.title,format:p.format,rev:p.rev});
 dirty=false;draw();await refreshLocal();say("Sürüm "+p.rev+" kaydedildi.");
 return true;
}
async function job(kind,details={},client=provider){
 if(dirty)throw Error("Görevden önce değişiklikleri kaydedin.");
 if(kind==="master")kind=p.profile.engine==="native"?"master":p.profile.engine;
 if(["master","remotion","hyperframes"].includes(kind)&&p.scenes.some(s=>["azure","elevenlabs"].includes(s.voiceEngine||(s.audioId||s.voiceName?"":p.profile.narrator?.engine)))&&!confirm("Çevrimiçi ses kanallarının okuma metinleri seçilen sağlayıcılara gönderilsin mi?"))throw Error("Render başlatılmadı.");
 const started=await api(endpoint("job"),{rev:p.rev,kind,provider:renders[kind]?"codex":client,request:details});
 await refreshLocal();
 say(kind==="video-url"?"Video bağlantısı okunuyor.":client==="codex"||renders[kind]?"Görev başladı.":"Görev "+home.providers[client]+" istemcisini bekliyor.");
 return started;
}
function briefSummary(){
 const aim=p.profile.target, pace=speechPace();
 return '<section class="card brief-summary"><div><small>Hedef süre</small><strong>'+durationLabel(aim)+'</strong></div>'+
 '<div><small>Senaryo bütçesi</small><strong>≈ '+wordBudget(aim,pace)+' kelime</strong></div>'+
 '<div><small>Proje anlatıcısı</small><strong>'+esc(voiceLabel())+' · '+esc(toneLabel())+'</strong></div>'+
 btn("Yapım brifini aç","page","",attr("key","brief"))+'</section>';
}
function briefDesk(){
 const cfg=p.profile,planned=p.scenes.reduce((a,s)=>a+s.seconds,0),words=p.script.trim().split(/\s+/).filter(Boolean).length;
 const tol=cfg.tolerance??Math.max(3,Math.round(cfg.target*.1));
 const min=Math.max(1,cfg.target-tol),max=Math.min(p.format==="Shorts"?180:900,cfg.target+tol);
 const checks=cfg.qualityChecks??Object.keys(home.quality);
 return title("Yapım brifi","Araştırma, senaryo, ses ve sahne ekiplerinin ortak girdisi.",btn("Brifi düzenle","profile","primary"))+
 '<div class="brief-facts"><div><small>Hedef süre</small><strong>'+durationLabel(cfg.target)+'</strong><p>'+durationLabel(min)+'–'+durationLabel(max)+' · '+(cfg.durationPolicy==="limit"?"Render için zorunlu":"Hedef aralık")+'</p></div>'+
 '<div><small>Senaryo tahmini</small><strong>'+durationLabel(Math.round(words*60/speechPace()))+'</strong><p>'+words+' / ≈ '+wordBudget(cfg.target,speechPace())+' kelime</p></div>'+
 '<div><small>Planlanan kurgu</small><strong>'+durationLabel(planned)+'</strong><p>'+p.scenes.length+' sahne</p></div>'+
 '<div id="brief-render"><small>Ölçülen son film</small><strong>—</strong><p>Çıktı süresi</p></div></div>'+
 '<div class="two mt">'+section("Editoryal yön",'<dl class="brief-details">'+Object.entries({audience:"Hedef izleyici",promise:"İzleyiciye vaat",...briefFields}).map(([k,n])=>'<div><dt>'+n+'</dt><dd class="preserve">'+esc((k==="promise"?p.brief:cfg[k])||"—")+'</dd></div>').join("")+'</dl>')+
 section("Kalite ölçütleri",checks.length?'<ul class="brief-quality">'+checks.map(k=>'<li>'+esc(home.quality[k])+'</li>').join("")+'</ul>':'<p>Özel bir kalite ölçütü seçilmedi.</p>')+'</div>'+
 section("Anlatıcı ve üretim",'<p>'+esc(voiceLabel())+' · '+esc(cfg.narrator?.locale||voiceLocale(cfg.language))+' · '+esc(toneLabel())+' · '+speechPace()+' kelime/dk</p>'+
 '<p class="hint">'+esc(cfg.narrator?.direction||home.tones[cfg.narrator?.tone||"plain"].direction)+'</p><div class="actions">'+btn("Anlatıcıyı değiştir","page","",attr("key","voice"))+'</div>')+
 section("Ajanlara devret",'<p>Görevler başladıkları brif sürümünü alır. Toplu taslak araştırma, açılış, bölüm planı, senaryo, sahneler, editoryal inceleme ve paketlemeyi birlikte hazırlar.</p><div class="actions">'+
 btn("Toplu taslak üret","task","primary",attr("key","production-draft"))+btn("Ajan masasına git","page","",attr("key","agents"))+btn("Brifi kopyala","copy-brief")+'</div>')+'<div id="history" class="mt"></div>';
}
function board(){
 const j=latest(),sec=p.scenes.reduce((a,s)=>a+s.seconds,0);
 const ready={research:!!p.research,script:!!p.script,edit:!!p.scenes.length,voice:p.scenes.some(s=>s.voice||s.audioId),analysis:!!p.analysis};
 let current=Object.keys(ready).find(k=>!ready[k]);
 const stages=Object.entries(ready).map(([k,v])=>btn('<i class="'+(v?"done":k===current?"current":"")+'"></i><span>'+pages[k]+'</span>',"page","stage",attr("key",k))).join("");
 const tasks=[["research","Araştırma başlat","Konu, izleyici ve referans seç"],["edit","Kurguyu aç","Süre, sahne, ses ve film çıktısı"],["script","Senaryoyu aç","Açılış, bölüm ve metin düzeni"]];
 return title(esc(p.title),[p.format,p.profile.genre,p.profile.videoType].map(esc).join(" · "),btn("Yapım ayarları","profile"))+briefSummary()+
 '<div class="split"><section class="screenCard"><div class="poster">'+(p.scenes.length?'<img alt="Projenin ilk sahnesi" src="/api/p/'+p.id+'/still/0?v='+p.rev+'">':'<div class="emptyPoster"><strong>Kurgu boş</strong><span>İlk sahnenizi zaman çizelgesine ekleyin.</span></div>')+(j?btn("▶","play","playDisc",'aria-label="Son kurguyu oynat"'):"")+'</div><div class="screenFoot"><div><strong>'+ (j?"Son film · "+fromJob(j):"Sahne önizlemesi")+'</strong><br><small>'+sec.toFixed(1).replace(".0","")+' sn · Sürüm '+p.rev+'</small></div>'+btn("Zaman çizelgesi","page","",attr("key","edit"))+'</div></section>'+
 '<section class="card"><h2>Sıradaki iş</h2><div id="next-action"></div><div class="nextList">'+tasks.map(([k,a,b])=>btn('<i class="'+(ready[k]?"done":"")+'"></i><span><b>'+a+'</b><small>'+b+'</small></span><span class="arrow">›</span>',"page","",attr("key",k))).join("")+'</div><p class="muted mt preserve">'+esc(p.brief||"İzleyiciye verdiğiniz sözü yapım ayarlarına yazın.")+'</p></section></div>'+
 '<div class="rowstats"><div><b>'+p.scenes.length+'</b><small>Sahne</small></div><div><b>'+p.beats.length+'</b><small>Anlatı bölümü</small></div><div><b id="openTasks">'+jobs.filter(j=>j.state==="running"||j.state==="queued").length+'</b><small>Açık görev</small></div><div><b>'+Object.keys(p.approvals).length+'/2</b><small>Editör onayı</small></div></div>'+
 section("Yapım aşamaları",'<div class="stages">'+stages+'</div>')+
 '<div class="two mt">'+section("Ekip notları",p.notes.slice(-5).map(n=>'<div class="entry"><small>'+esc(n.actor)+' · '+fmtTime(n.at)+'</small><div class="preserve">'+esc(n.text)+'</div></div>').join("")+area("note","Yeni not","",2)+btn("Not ekle","note","mt"))+
 section("Editör onayları",'<p>'+["Kurucu","Ortak"].map(n=>esc(n)+" · "+(p.approvals[n]?"Onayladı":"Bekliyor")).join("　")+'</p>'+btn("Kurguyu onayla","approve","",p.approvals[me.name]?"disabled":"")+'<div class="mt" id="recent"></div>')+'</div>';
}
function research(){
 const stations=Object.entries(home.tasks).filter(([,t])=>t.group==="Araştırma");
 return title("YouTube araştırması","Ajanın araştıracağı soruyu, veri kaynağını ve beklenen çıktıyı seçin.",btn("Üretici incelemeleri","creator-studies"))+
 '<div class="cards3">'+stations.map(([k,t])=>station(k,t)).join("")+'</div>'+
 '<div class="two mt">'+section("Kaynak defteri",area("research","Kaynaklar ve gözlemler",p.research,9)+btn("Kaydet","save","primary mt",attr("field","research")))+
 section("Referans video",input("reference","YouTube bağlantısı","","url",'placeholder="https://www.youtube.com/watch?v=…"')+btn("Kaynağa ekle","reference","mt")+
 '<p class="hint mt">Kanal ve rakip ekranından izlenme sayaçlarını ve yayın yaşına göre karşılaştırmaları ekleyebilirsiniz.</p>'+btn("Kanal ve rakipleri aç","page","",attr("key","per")))+'</div><div id="history" class="mt"></div>';
}
function station(k,t){return '<article class="card station"><span class="miniLabel">'+esc(t.group)+'</span><h3>'+esc(t.name)+'</h3><p><span class="miniLabel">Girdi</span> '+esc(t.inputs)+'</p><p><span class="miniLabel">Çıktı</span> '+esc(t.output)+'</p>'+(t.guide?'<small>claude-youtube / '+esc(t.guide)+'</small>':'')+'<div class="actions">'+btn("Görev hazırla","task","",attr("key",k))+'</div></article>'}
function screenplay(){
 const fields={script:"Seslendirme metni",outline:"Bölüm planı",hooks:"Açılış seçenekleri",beats:"Anlatı kartları",review:"Editör incelemesi",packaging:"Başlık ve kapak",metadata:"Yayın metadatası",shorts:"Shorts uyarlaması"};
 const tasks={script:"script",outline:"outline",hooks:"hooks",review:"review",packaging:"thumb",metadata:"metadata",shorts:"shorts"};
 const hist=versions.filter(x=>x.field===scriptTab).map(x=>btn("v"+x.rev+" · "+fmtTime(x.created),"restore","",attr("id",x.id))).join("");
 const words=p.script.trim().split(/\s+/).filter(Boolean).length;
 return title("Senaryo masası",words+' kelime · yaklaşık '+durationLabel(Math.round(words*60/speechPace()))+' okuma · ≈ '+wordBudget(p.profile.target,speechPace())+' kelime bütçesi',btn("Yapım brifi","page","",attr("key","brief")))+
 (scriptTab==="script"?writerStrip("script","Brifi, kaynakları ve bölüm planını okunabilir senaryoya dönüştürür."):"")+
 '<div class="seg">'+Object.entries(fields).map(([k,n])=>btn(n,"script-tab",k===scriptTab?"active":"",attr("key",k))).join("")+'</div>'+
 (scriptTab==="beats"?beatDesk():section(fields[scriptTab],area(scriptTab,"Düzenlenebilir metin",p[scriptTab],11)+'<div class="actions">'+btn("Metni kaydet","save","primary",attr("field",scriptTab))+btn("Ajan taslağı iste","task","",attr("key",tasks[scriptTab]))+(scriptTab==="script"?btn("Metni kartlara böl","split-text"):"")+'</div>'))+
 (hist?section("Önceki sürümler",'<div class="actions">'+hist+'</div>'):"")+'<div id="history" class="mt"></div>';
}
function writerStrip(kind,summary){
 return '<div class="card writer-strip"><div><h2>'+esc(home.tasks[kind].name)+'</h2><p>'+esc(summary)+'</p></div><div class="actions">'+
  btn("Ajanı aç","task","primary",attr("key",kind))+btn("Yazım akışını aç","writing-flow")+'</div></div>';
}
function parseDirection(raw){
 try{
  const plan=JSON.parse(raw);
  return Array.isArray(plan?.segments)?plan:null;
 }catch{return null}
}
function directionView(raw){
 const plan=parseDirection(raw);
 return plan?'<p class="preserve">'+esc(plan.summary)+'</p><ol class="voice-directions">'+plan.segments.map(s=>'<li><strong>'+esc(home.tones[s.voiceTone]?.name||s.voiceTone)+'</strong> · '+
  s.pauseMs+' ms durak · %'+Math.round(s.emphasis*100)+' vurgu<p class="preserve">'+esc(s.spokenText)+'</p></li>').join("")+'</ol>':
  '<div class="preserve">'+esc(raw)+'</div>';
}
function beatDesk(){
 return section("Anlatı kartları",'<p class="hint">Her kartta seslendirme, görsel eylem, kaynak ve süre birlikte düzenlenir.</p><div id="beats">'+p.beats.map(beat).join("")+'</div><div class="actions">'+btn("Kart ekle","beat-add")+btn("Kartları kaydet","beat-save","primary")+btn("Kartları kurguya aktar","beat-scenes")+'</div>');
}
function beat(b,i){
 return '<div class="beat"><div class="formGrid"><label class="field">Başlık<input data-beat="title" maxlength="180" value="'+esc(b.title)+'"></label><label class="field">Süre (sn)<input data-beat="seconds" type="number" min="1" max="60" step=".25" value="'+b.seconds+'"></label></div>'+
 [["voice","Seslendirme"],["visual","Görsel eylem"],["source","Kaynak veya zaman kodu"]].map(([k,n])=>'<label class="field">'+n+'<textarea data-beat="'+k+'" rows="2">'+esc(b[k]||"")+'</textarea></label>').join("")+
 '<div class="actions">'+btn("Yukarı","beat-up")+btn("Aşağı","beat-down")+btn("Kaldır","beat-remove")+'</div></div>';
}
function agentDesk(){
 const tabs='<div class="seg agent-tabs" role="group" aria-label="Ajan masası görünümleri">'+Object.entries(agentTabs).map(([k,label])=>
  btn(label,"agent-tab",k===agentTab?"active":"",attr("key",k)+' aria-pressed="'+(k===agentTab)+'"')).join("")+'</div>';
 const head=title("Ajan masası",esc(p.title),'<div class="agent-head-actions">'+btn("MCP bağlantıları","connections")+'</div>')+tabs;
 if(agentTab==="process")return head+'<div id="flowList"></div>';
 if(agentTab==="history")return head+
  (home.montage&&me.seat==="owner"?'<div class="card backlot-strip"><div class="row"><div><h3>OpenMontage Backlot</h3><p class="hint">Projenin sahnelerini ve son çıktısını yerel panoya aktar.</p></div>'+btn("Backlot’a aktar","backlot")+'</div><div id="backlot-link"></div></div>':"")+
  '<div id="history"></div>';
 const groups=["",...new Set(Object.values(home.tasks).map(t=>t.group))];
 const cards=Object.entries(home.tasks).filter(([,t])=>!agentGroup||t.group===agentGroup);
 return head+'<div class="agent-catalog-head"><div><h2>Tekil görevler</h2><p>Yapım brifi, seçtiğin göreve otomatik eklenir.</p></div>'+
 '<label>Varsayılan istemci<select id="provider">'+opts(home.providers,provider)+'</select></label></div>'+
 '<div class="seg">'+groups.map(k=>btn(esc(k||"Tümü"),"agent-group",k===agentGroup?"active":"",attr("key",k))).join("")+'</div><div class="cards3">'+cards.map(([k,t])=>station(k,t)).join("")+'</div>';
}
function currentFlow(){
 if(flowId==="")return null;
 return flows.find(f=>f.id===flowId)||flows[0]||null;
}
function flowRoute(host){
 const run=currentFlow(), [name,steps]=home.flows[run?.template||flowTemplate];
 const active=run?.step??0, selected=Math.min(flowStep??active,steps.length-1);
 const linkedJobs=steps.map((_,i)=>jobs.find(j=>j.id===(i===active&&run?.job?run.job:run?.steps?.[i])));
 const activeJob=linkedJobs[active];
 const stateAt=i=>!run?"planned":i<active?"approved":i>active?"waiting":run.state==="starting"?"starting":
  activeJob?.state||(run.state==="ready"?"ready":"starting");
 const key=steps[selected], previous=steps[selected-1], next=steps[selected+1];
 const spec=home.tasks[key], current=linkedJobs[selected], state=stateAt(selected);
 const stamp=JSON.stringify([flows,run?.id,flowTemplate,selected,linkedJobs,p.rev]);
 if(host.dataset.stamp===stamp)return;
 host.dataset.stamp=stamp;
 const focusedStep=document.activeElement?.closest(".flow-step")?.dataset.key;
 const activityOpen=host.querySelector(".flow-activity")?.open;
 const runOptions=Object.fromEntries(flows.map(f=>[f.id,home.flows[f.template][0]+" · "+(f.state==="complete"?"Tamamlandı":(f.step+1)+"/"+home.flows[f.template][1].length)]));
 const selector=flows.length?'<label class="flow-select-label">Proje akışı<select id="flow-run">'+opts({...runOptions,"":"Yeni akış"},run?.id||"")+'</select></label>':"";
 const settings=run?'<div><small>Model istemcisi</small><strong>'+esc(home.providers[run.provider])+'</strong></div><div><small>Onaylanan adım</small><strong>'+active+' / '+steps.length+'</strong></div>':
  '<label class="flow-select-label">Akış şablonu<select id="flowTemplate">'+opts(Object.fromEntries(Object.entries(home.flows).map(([k,v])=>[k,v[0]])),flowTemplate)+'</select></label>'+
  btn("Akışı başlat","flow-setup","primary");
 const list='<ol class="flow-steps">'+steps.map((k,i)=>{
  const state=stateAt(i);
  return '<li>'+btn('<span class="flow-dot" aria-hidden="true">'+(state==="approved"?"✓":"")+'</span><span><strong>'+esc(flowRoles[k]||home.tasks[k].name)+'</strong><small>'+
   esc(!run?home.tasks[k].output:flowStates[state])+'</small></span>',"flow-step","flow-step "+(selected===i?"selected":"")+" "+state,
   attr("key",i)+' aria-pressed="'+(selected===i)+'" '+(run&&active===i?'aria-current="step"':""))+'</li>';
 }).join("")+'</ol>';
 const status=run&&state==="approved"&&current?.applied?"Onaylandı · v"+current.applied:flowStates[state];
 const action=flowAction(run,steps,selected,state,current);
 const events=current?JSON.parse(current.events||"[]"):[];
 const eventLog=events.length?'<details class="flow-activity"'+(activityOpen?' open':'')+'><summary>Görev günlüğü</summary><ol>'+events.map(e=>'<li><time>'+fmtTime(e.at)+'</time>'+esc(e.label)+'</li>').join("")+'</ol></details>':"";
 const feedback=current?JSON.parse(current.request||"{}").feedback:"";
 const draft=current?.output?'<div class="flow-output"><div class="flow-output-head"><h3>'+
   (current.state==="error"?"Hata":state==="approved"?"Onaylı çıktı":"Ajan taslağı")+'</h3>'+
   (state==="done"?btn("Revizyon iste","flow-revise","",attr("id",current.id)+" "+attr("key",run.id)):"")+'</div>'+resultPreview(current)+'</div>':"";
 const sourceRev=current?.rev??p.rev;
 const upstream=previous?'Yapım brifi + '+home.tasks[previous].output:'Yapım brifi';
 const handoff=next?(flowRoles[next]||home.tasks[next].name):"Proje teslimi";
 host.innerHTML='<div class="flow-top"><div><h2>'+esc(name)+'</h2>'+(run?.focus?'<p class="flow-focus">'+esc(run.focus)+'</p>':"")+'</div><div class="flow-controls">'+selector+settings+'</div></div>'+
  (run?.state==="complete"?'<p class="flow-complete" role="status">Akış tamamlandı. Tüm adımların çıktıları projeye alındı.</p>':"")+
  '<div class="flow-grid"><section class="flow-inspector" aria-label="Adım ayrıntıları" tabindex="-1"><div class="flow-inspector-head"><div><p class="flow-step-state" role="status">'+esc(status)+'</p><h3>'+
  esc(spec.name)+'</h3></div><span>Adım '+(selected+1)+' / '+steps.length+'</span></div>'+
  '<dl class="flow-contract"><div><dt>Girdi</dt><dd>'+esc(spec.inputs)+'</dd><dd class="flow-secondary">'+esc(upstream)+' · v'+sourceRev+'</dd></div>'+
  '<div><dt>Beklenen çıktı</dt><dd>'+esc(spec.output)+'</dd></div><div><dt>Sonraki durak</dt><dd>'+esc(handoff)+'</dd></div>'+
  (feedback?'<div><dt>Revizyon talebi</dt><dd class="preserve">'+esc(feedback)+'</dd></div>':"")+'</dl>'+
  draft+action+(current?skillTrace(current.skills,skillDelivery(current),host.querySelector(".job-skills")?.open):"")+eventLog+'</section><section class="flow-route" aria-label="Ajan adımları">'+list+'</section></div>';
 if(focusedStep!==undefined)host.querySelector('.flow-step[data-key="'+focusedStep+'"]')?.focus({preventScroll:true});
}
function flowAction(run,steps,index,state,current){
 if(!run)return "";
 const stepAttrs=attr("id",run.id);
 if(state==="done")return '<div class="flow-action"><p>'+(index+1===steps.length?"Onay bu çıktıyı projeye alır ve akışı tamamlar.":"Onaylanan çıktı sıradaki ajana aktarılır.")+'</p>'+
  btn(index+1===steps.length?"Onayla ve akışı bitir":"Onayla ve devam et","flow-apply","primary",attr("id",current.id)+" "+attr("key",run.id))+
  (index+1<steps.length?btn("Onayla ve beklet","apply","",attr("id",current.id)):"")+'</div>';
 if(state==="ready")return '<div class="flow-action">'+btn("Ajanı çalıştır","advance","primary",stepAttrs)+'</div>';
 if(state==="error"||state==="cancelled")return '<div class="flow-action">'+btn("Adımı yeniden çalıştır","advance","primary",stepAttrs)+'</div>';
 if(state==="queued")return '<div class="flow-action"><p>'+esc(home.providers[run.provider])+' istemcisinde Plansekans MCP ile görevi al. Taslak teslim edilince burada açılır.</p>'+
  btn("MCP bağlantıları","connections")+btn("Görevi iptal et","cancel","",attr("id",current.id))+'</div>';
 if(state==="waiting")return '<div class="flow-action"><p>Bu adım, '+esc(flowRoles[steps[index-1]]||home.tasks[steps[index-1]].name)+' çıktısı onaylanınca açılır.</p></div>';
 return "";
}
function library(){
 const kinds=["",...new Set(home.repos.map(r=>r.category))];
 const repos=home.repos.filter(r=>!libraryFilter||r.category===libraryFilter);
 return title("Üretim kütüphanesi",home.repos.length+' araç ve kaynak',btn("Beceri kurulumunu aç","page","",attr("key","skills")))+
 '<section class="style-gallery"><h2>Stil önizlemeleri</h2><p class="hint">Aynı su kilidi sahnesini altı görsel dilde karşılaştır.</p><div class="cards3">'+
 (home.styles||[]).map(s=>'<article class="card style-specimen"><button class="style-image" data-cmd="style-preview" '+attr("key",s.id)+' aria-label="'+esc(s.label)+' önizlemesi"><img loading="lazy" src="/api/style-sample/'+esc(s.id)+'.jpg" alt="'+esc(s.label)+' tarzında özgün su kilidi örneği"></button>'+
 '<h3>'+esc(s.label)+'</h3><p>'+esc(s.description)+'</p><div class="actions">'+btn(s.model?"3B modeli incele":"Önizlemeyi aç","style-preview","",attr("key",s.id))+btn("Bu stille yeni yapım","new","",attr("key",s.id))+'</div></article>').join("")+
 '</div></section>'+creatorStudies()+
 '<div class="toolbar"><label for="repoFilter">Kaynaklar</label><select id="repoFilter" aria-label="Kategori">'+opts(Object.fromEntries(kinds.map(k=>[k,k||"Tüm kategoriler"])),libraryFilter)+'</select></div><div class="repos">'+repos.map(r=>'<article class="repo"><span class="pill">'+esc(r.category)+'</span><span class="miniLabel">　'+esc(home.resources?.[r.name]||"Kaynak önerisi")+'</span><h3>'+esc(r.name)+'</h3><p>'+esc(r.fit)+'</p><details><summary>Kullanım ve lisans</summary><p>'+esc(r.limit)+'</p><small>'+esc(r.license)+'</small></details><p class="mt"><a href="'+esc(r.url)+'" target="_blank" rel="noopener">Kaynağı aç ↗</a></p></article>').join("")+'</div>';
}
function creatorStudies(){
 return '<section id="creator-studies" class="creator-studies"><h2>Üretici incelemeleri</h2><div class="two">'+(home.creatorStudies||[]).map(s=>
  '<article class="card creator-study"><small>'+esc(s.format)+'</small><h3>'+esc(s.creator)+'</h3><p><strong>'+esc(s.video)+'</strong></p>'+
  '<p>'+esc(s.observation)+'</p><p><strong>Projede dene</strong> '+esc(s.experiment)+'</p><p class="hint">'+esc(s.source)+'</p>'+
  '<div class="actions"><a href="'+esc(s.url)+'" target="_blank" rel="noopener">Videoyu aç</a>'+
  (s.method?'<a href="'+esc(s.method)+'" target="_blank" rel="noopener">Yöntem kaynağı</a>':"")+
  btn("Ajanla yeniden incele","study-task","",attr("key",s.id))+btn("Brife ekle","study-brief","",attr("key",s.id))+'</div></article>').join("")+'</div></section>';
}
function modelMarkup(source,poster,label){
 if(!$("#model-viewer-module")){
  const script=document.createElement("script");script.id="model-viewer-module";script.type="module";script.src="/static/model-viewer.min.js";
  document.head.appendChild(script);
 }
 return '<div class="model-sample"><img class="model-fallback" src="'+esc(poster)+'" alt="'+esc(label)+'"><model-viewer src="'+esc(source)+'" poster="'+esc(poster)+
  '" alt="'+esc(label)+'" camera-controls touch-action="pan-y" interaction-prompt="none" camera-orbit="32deg 66deg auto"></model-viewer></div>'+
  '<p class="hint">Döndürmek için sürükle. Yakınlaştırmak için tekerleği veya iki parmağını kullan.</p>'+
  btn("Hareketi oynat","model-play","", 'aria-pressed="false"');
}
function skillDesk(){
 if(!installedSkills.length)return title("Beceriler","Kurulum durumu alınıyor…");
 return title("Beceriler","Bu projeye kurulan beceriler, panel rehberleri ve bilgisayarda bulunan beceriler.")+
  '<div class="cards3">'+installedSkills.map(s=>'<article class="card station"><span class="miniLabel">'+esc(s.scope)+'</span><h3>'+esc(s.title)+'</h3><p>'+esc(s.description)+'</p><p><span class="status">'+(s.installed?"Kurulu":"Kurulu değil")+'</span></p>'+
  (originText(s)?'<p class="hint">'+originText(s)+'</p>':"")+'<div class="actions">'+
  (!s.installed&&s.installable&&me.seat==="owner"?btn("Projeye kur","skill-install","primary",attr("id",s.id)):"")+
  (s.url?'<a href="'+esc(s.url)+'" target="_blank" rel="noopener">Kaynak ↗</a>':"")+'</div></article>').join("")+'</div>';
}
function analysis(){
 return title("Video analizi","Bir YouTube bağlantısını incele veya Studio ölçümlerini kurguyla eşleştir.")+
 section("YouTube bağlantısından analiz",input("analysis-url","YouTube video veya Shorts bağlantısı","","text",'inputmode="url" maxlength="1800" placeholder="https://www.youtube.com/watch?v=…"')+
 '<details class="url-sample"><summary>Transkript ekle</summary>'+area("analysis-sample","Varsa zaman kodlu metin","",4)+'</details>'+
 '<div class="actions">'+btn("Ajanla analiz et","analyze-url","primary")+btn("Veri erişimini kontrol et","inspect-url")+'</div>'+
 '<p class="hint">Açık sayaçlar ve erişilebilen transkript kullanılır. İzleyici tutma ve CTR için Studio verisi gerekir.</p>'+
 '<div id="url-coverage" role="status"></div>')+
 section("Ölçüm ve kurgu eşleştirme",area("metrics","YouTube Studio verisi / tutma CSV’si",p.metrics,5)+
 '<label class="field" for="import">CSV veya TXT yükle</label><input type="file" id="import" accept=".csv,.txt"><p class="hint">Sütunlar: saniye,tutma_yuzdesi veya elapsedVideoTimeRatio,audienceWatchRatio.</p>'+
 '<div class="toolbar"><label for="timeline">Kurgu</label><select id="timeline"><option value="">Mevcut sahneler</option>'+jobs.filter(j=>renders[j.kind]&&j.state==="done").map(j=>'<option value="'+j.id+'">'+fromJob(j)+' · v'+j.rev+'</option>').join("")+'</select>'+
 btn("Sahnelerle eşleştir","align")+btn("Ölçümleri kaydet","save","primary",attr("field","metrics"))+'</div><div id="aligned"></div>')+
 '<div class="mt">'+section("Playbook önerileri",'<p class="hint">Sahne eşleştirmesinden sonra ajan bir post-mortem ve en fazla 3 kural önerir. Onaylanan kurallar yapım brifine girer.</p><div id="playbook"></div>')+'</div>'+
 '<div class="mt">'+section("Analiz ve sonraki deney",area("analysis","Yorum ve sonraki video",p.analysis,5)+'<div class="actions">'+btn("Analizi kaydet","save","primary",attr("field","analysis"))+btn("Analist görevini aç","task","",attr("key","analysis"))+btn("Kanal raporları","page","",attr("key","per"))+'</div>')+'</div><div id="history" class="mt"></div>';
}
function evidenceView(evidence){
 const meta=evidence.metadata,stats=evidence.statistics,transcript=evidence.transcript;
 const counts=Object.entries({views:"izlenme",likes:"beğeni",comments:"yorum"}).filter(([k])=>stats[k]!==undefined)
  .map(([k,label])=>new Intl.NumberFormat("tr").format(stats[k])+" "+label).join(" · ");
 return '<div class="url-evidence"><a target="_blank" rel="noopener" href="'+esc(evidence.url)+'">'+esc(meta.title||"YouTube videosunu aç")+'</a>'+
  (meta.channel?'<p>'+esc(meta.channel)+(meta.published?' · '+esc(meta.published):"")+'</p>':"")+
  (counts?'<p>'+esc(counts)+'<br><small>'+esc(evidence.metadataSource)+' · '+esc(new Date(evidence.observedAt).toLocaleString("tr"))+'</small></p>':"")+
  (transcript.source?'<p>'+esc(transcript.source)+' · '+new Intl.NumberFormat("tr").format(transcript.characters)+' karakter</p>':"")+
  (evidence.warnings.length?'<ul class="hint">'+evidence.warnings.map(w=>'<li>'+esc(w)+'</li>').join("")+'</ul>':"")+'</div>';
}
async function loadPlaybook(){
 const box=$("#playbook");if(!box)return;
 const data=await api("playbook"),owner=me.seat==="owner";
 const pending=data.rules.filter(r=>r.state==="pending"),approved=data.rules.filter(r=>r.state==="approved");
 const rule=r=>'<div class="entry"><strong>'+esc(r.rule)+'</strong>'+(r.evidence?'<p class="hint">'+esc(r.evidence)+'</p>':"")+
  '<p class="hint">'+esc(r.title||"")+(r.low_data?' · veri az':'')+'</p>'+
  (r.state==="pending"&&owner?'<div class="actions">'+btn("Onayla","rule-approve","primary",attr("id",r.id))+btn("Reddet","rule-reject","",attr("id",r.id))+'</div>':"")+'</div>';
 box.innerHTML=(data.dataNote?'<p class="alert">'+esc(data.dataNote)+'</p>':"")+
  '<h3>Bekleyen</h3>'+(pending.length?pending.map(rule).join(""):'<p class="muted">Bekleyen kural yok.</p>')+
  '<h3>Onaylı playbook</h3>'+(approved.length?approved.map(rule).join(""):'<p class="muted">Henüz onaylı kural yok.</p>')+
  (owner?"":'<p class="hint">Kuralları Kurucu onaylar.</p>');
}
function refreshSlots(){
 const pb=$("#playbook");
 if(pb&&!pb.dataset.loaded){pb.dataset.loaded="1";loadPlaybook().catch(e=>{pb.textContent=e.message})}
 const h=$("#history"),r=$("#recent"),f=$("#flowList");
 const measured=$("#brief-render");
 if(measured){const render=jobs.find(j=>j.state==="done"&&renders[j.kind]&&j.kind!=="render");
  if(render&&measured.dataset.job!==render.id){
   measured.dataset.job=render.id;
   api(endpoint("brief")).then(report=>{
    const last=report.lastRender;
    if(last&&measured.isConnected&&measured.dataset.job===render.id){
     measured.innerHTML='<small>Ölçülen son film</small><strong>'+durationLabel(last.seconds)+'</strong><p>Çıktı · sürüm '+last.rev+'</p>';
    }
   }).catch(e=>{if(measured.isConnected)measured.lastElementChild.textContent=e.message});
  }
 }
 const next=$("#next-action");
 if(next){
  const pending=jobs.find(j=>home.tasks[j.kind]&&j.state==="done"&&!j.applied);
  const choice=pending?["İncele · "+esc(fromJob(pending)),"result",pending.id]:
   !p.research?["Konu araştırmasına başla","page","research"]:!p.script?["Senaryoyu yaz","page","script"]:
   !p.scenes.length?["İlk sahneyi düzenle","page","edit"]:!latest()||latest().rev<p.rev?["Son kurguyu üret","page","edit"]:
   !p.approvals[me.name]?["Bu kurguyu onayla","approve",""]:["Video ölçümlerine geç","page","analysis"];
  next.innerHTML=btn(choice[0],choice[1],"primary",attr(choice[1]==="result"?"id":"key",choice[2]));
 }
 if($("#openTasks"))$("#openTasks").textContent=jobs.filter(j=>j.state==="running"||j.state==="queued").length;
 if(r){const j=jobs[0];r.innerHTML=j?'<div class="footbar">Son görev · '+esc(fromJob(j))+' · '+statusText[j.state]+'</div>'+btn("Ajan masasına git","page","",attr("key","agents")):""}
 const historyStamp=h?JSON.stringify([activeJob,jobs]):"";
 if(h&&h.dataset.stamp!==historyStamp){
 const parts=[...h.querySelectorAll(".draft-part[open]")].map(part=>[part.closest(".book").dataset.job,[...part.parentElement.querySelectorAll(".draft-part")].indexOf(part)]);
 const open=[...h.querySelectorAll(".book[open]")].map(e=>e.dataset.job);
 const openSkills=[...h.querySelectorAll(".job-skills[open]")].map(e=>e.closest(".book").dataset.job);
 h.innerHTML='<h2>Görev geçmişi</h2>'+(jobs.length?jobs.slice(0,30).map(j=>{
  const ev=JSON.parse(j.events||"[]"),spec=home.tasks[j.kind],req=JSON.parse(j.request||"{}"),brief=JSON.parse(j.brief_snapshot||"null");
  return '<details class="book" data-job="'+j.id+'" '+(open.includes(j.id)||activeJob===j.id?"open":"")+'><summary>'+esc(fromJob(j))+' · <span class="status">'+(j.applied?"Projeye alındı":statusText[j.state])+'</span> · v'+j.rev+(j.provider&&(spec)?" · "+esc(home.providers[j.provider]):"")+'</summary>'+
  (spec?'<p class="hint mt">'+esc(req.focus||spec.inputs)+' → '+esc(spec.output)+'</p>':"")+
  (brief?'<p class="hint">Brif v'+brief.revision+' · '+durationLabel(brief.duration.target)+' · ≈ '+brief.duration.targetWords+' kelime · '+esc(brief.narrator.toneLabel)+' · '+brief.quality.length+' kalite ölçütü</p>':"")+
  (j.evidence?evidenceView(j.evidence):"")+
  (spec?skillTrace(j.skills,skillDelivery(j),openSkills.includes(j.id)):"")+
  (ev.length?'<div class="worksteps">'+ev.map((e,i)=>'<span class="'+(i===ev.length-1&&(j.state==="running"||j.state==="queued")?"active":"done")+'">'+fmtTime(e.at)+' '+esc(e.label)+'</span>').join("")+'</div>':"")+
  (j.state==="queued"?'<p class="hint">İstemcide pending_assignments ile görevi açın ve return_draft ile gönderin.</p>'+btn("Görevi iptal et","cancel","",attr("id",j.id)):"")+
  (renders[j.kind]&&j.state==="done"?'<div class="outputLinks"><a href="/api/render/'+j.id+'">MP4 indir</a>'+(j.finished?'<a href="/api/render/'+j.id+'?captions=1">Sahne altyazısı</a>':'')+(['remotion','hyperframes'].includes(j.kind)?'<a href="/api/render/'+j.id+'?source=1">Düzenlenebilir proje ZIP</a>':'')+'</div><div class="actions">'+
  (j.kind==="render"?"":btn("Sesten altyazı çıkar","speech-from","",attr("id",j.id)))+(home.montage&&j.kind!=="montage"?btn("OpenMontage ile kodla","montage-from","",attr("id",j.id)):"")+'</div>':
  j.kind==="transcribe"&&j.state==="done"?'<p>'+esc(j.output)+'</p><div class="outputLinks"><a href="/api/transcript/'+j.id+'/srt">Kelime zamanlı SRT</a><a href="/api/transcript/'+j.id+'/json">Zaman kodlu JSON</a></div>':j.output?resultPreview(j):"")+
  (spec&&j.state==="done"&&!j.applied?btn("Taslağı projeye al","apply","primary",attr("id",j.id)):"")+'</details>';
 }).join(""):'<p class="muted">Araştırma, ajan ve render çıktıları burada görünür.</p>');
 for(const [id,index] of parts){
  const part=h.querySelector('[data-job="'+id+'"]')?.querySelectorAll(".draft-part")[index];if(part)part.open=true;
 }
 h.dataset.stamp=historyStamp;
 }
 if(f)flowRoute(f);
}
function resultPreview(job){
 if(job.kind==="voiceplan"&&["done","superseded"].includes(job.state))return directionView(job.output);
 if(job.kind==="scenes"&&["done","superseded"].includes(job.state)){
  try{return '<ol class="flow-scenes">'+JSON.parse(job.output).map(s=>'<li><strong>'+esc(s.title)+'</strong> · '+s.seconds+' sn'+
   (s.spokenText||s.voice?'<p>'+esc(s.spokenText||s.voice)+'</p>':"")+'</li>').join("")+'</ol>'}catch{}
 }
 if(job.kind!=="production-draft"||job.state!=="done")return '<pre>'+esc(job.output)+'</pre>';
 try{
  const result=JSON.parse(job.output),names={research:"Araştırma",hooks:"Açılış",outline:"Bölüm planı",script:"Senaryo",scenes:"Sahne planı",review:"Editoryal inceleme",packaging:"Paketleme"};
  return Object.entries(names).map(([key,name])=>'<details class="draft-part"><summary>'+name+'</summary>'+
   (key==="scenes"?'<ol>'+result.scenes.map(s=>'<li>'+esc(s.title)+' · '+s.seconds+' sn <p>'+esc(s.spokenText||s.voice||"")+'</p></li>').join("")+'</ol>':'<pre>'+esc(result[key])+'</pre>')+'</details>').join("");
 }catch{return '<pre>'+esc(job.output)+'</pre>'}
}
function draw(){
 editor?.destroy?.();editor=null;nav();rememberLocation();
 const m=$("#main");
 const templates={desk:board,brief:briefDesk,research,script:screenplay,agents:agentDesk,analysis,library,skills:skillDesk};
 if(templates[page])m.innerHTML=templates[page]();
 if(page==="edit"||page==="voice"){
  const voice=page==="voice";
  const agent=voice?writerStrip("voiceplan","Senaryoyu telaffuz, vurgu ve durakları ayarlanmış anlatım parçalarına böler."):
   writerStrip("scenes","Onaylı metni ve ses planını kamera, geçiş ve sahne süreleriyle kurgular.");
  const plan=voice?parseDirection(p.voiceplan):null;
  const directionActions=plan?'<div class="actions">'+
   (plan.segments.length===p.scenes.length?btn("Mevcut sahnelere uygula","voice-direction-apply"):"")+
   btn("Kurgu yazarını aç","task","",attr("key","scenes"))+'</div>':"";
  const direction=voice&&p.voiceplan?section(plan?"Onaylı ses yönetimi":"Ses yönetimi notları",directionView(p.voiceplan)+directionActions):"";
  m.innerHTML=title(pages[page],esc(p.title),btn("Yapım brifi","page","",attr("key","brief")))+agent+
   (voice?'<section class="card voice-project"><h2>Proje anlatıcısı</h2><p class="hint">Sahneye özel bir ses seçilmediğinde film bu anlatıcıyı kullanır.</p><div id="voice-narrator"></div></section>':briefSummary())+
   '<div id="editor"></div>'+direction+'<div id="history" class="mt"></div>';
  const draft=localDraft().scenes?.value;
  dirty=!!draft;
  if(page==="voice")window.narratorPicker($("#voice-narrator"),{api,esc,tones:home.tones,config:p.profile.narrator,
   language:()=>p.profile.language,saved:async(narrator,bind)=>{
    if(dirty)throw Error("Önce sahne düzenlemelerini kaydedin.");
    const changes={profile:{narrator}};
    if(bind)changes.scenes=p.scenes.map(s=>{
     if(s.audioId||s.voiceEngine==="silent")return s;
     return Object.fromEntries(Object.entries(s).filter(([key])=>!sceneNarratorFields.includes(key)));
    });
    await save(changes);
   }});
  editor=window.editDesk($("#editor"),{api,say,esc,project:p,jobs,save,job,tab:page,draft,onDirty:(value,scenes)=>{dirty=value;rememberField("scenes",scenes)}});
 }
 if(page==="per"){
  m.innerHTML='<section id="performance">Raporlar açılıyor…</section>';
  window.performanceDesk($("#performance"),{api,say,esc,project:p}).catch(e=>say(e.message));
 }
 if(page==="skills"&&!installedSkills.length)api("skills").then(rows=>{installedSkills=rows;if(page==="skills")draw()}).catch(e=>say(e.message));
 const draft=localDraft();
 for(const field of textFields){const input=document.getElementById(field);if(input&&draft[field]){input.value=draft[field].value;if(field!=="note")dirty=true}}
 if($("#beats")&&draft.beats){$("#beats").innerHTML=draft.beats.value.map(beat).join("");dirty=true}
 refreshSlots();
}
function profileForm(fresh){
 const cfg=p.profile;
 modal('<h2>'+(fresh?"Yeni yapım":"Yapım ayarları")+'</h2>'+input("title","Proje adı",fresh?"":p.title,"text",'maxlength="180"')+
 '<div class="formGrid">'+select("format","Video formatı",["Shorts","Belgesel"],fresh?"Shorts":p.format)+
 select("genre","Janra",home.genres,cfg.genre)+select("kind","Video tipi",home.types,cfg.videoType)+
 select("look","Görsel stil",looks,preferenceLook||cfg.look)+select("engine","Render motoru",home.engines,cfg.engine)+
 select("language","Senaryo dili",home.languages,cfg.language)+'</div>'+
 '<section class="brief-form"><h3>Video uzunluğu</h3><div class="narrator-tones" id="duration-presets"></div><div class="formGrid">'+
 input("target","Hedef süre (sn)",fresh?45:cfg.target,"number",'min="3" max="900" required')+
 input("tolerance","Tolerans (± sn)",fresh?5:cfg.tolerance??Math.max(3,Math.round(cfg.target*.1)),"number",'min="0" max="180" required')+
 select("durationPolicy","Render süre kuralı",{guide:"Hedef aralık",limit:"Süre aralığı zorunlu"},fresh?"guide":cfg.durationPolicy||"guide")+
 input("wpm","Temel konuşma hızı (kelime/dk)",fresh?140:cfg.wordsPerMinute??140,"number",'min="70" max="240" required')+
 '</div><output class="hint" id="duration-summary"></output></section>'+
 '<section class="brief-form"><h3>Editoryal yön</h3>'+input("audience","Hedef izleyici",fresh?"":cfg.audience)+area("brief","Videonun izleyiciye vaadi",fresh?"":p.brief,2)+
 Object.entries(briefFields).map(([key,name])=>area("brief-"+key,name,fresh?"":cfg[key],2)).join("")+'</section>'+
 '<section class="brief-form"><h3>Kalite ölçütleri</h3>'+Object.entries(home.quality).map(([key,label])=>'<label class="brief-check"><input type="checkbox" value="'+esc(key)+'" data-quality '+(fresh||!cfg.qualityChecks||cfg.qualityChecks.includes(key)?"checked":"")+'>'+esc(label)+'</label>').join("")+'</section>'+
 '<section class="brief-form"><h3>Proje anlatıcısı</h3><div id="brief-narrator"></div></section>'+
 btn(fresh?"Yapımı oluştur":"Kaydet",fresh?"create":"save-profile","primary mt"));
 const format=$("#format"),target=$("#target"),tolerance=$("#tolerance");
 const preview=()=>{
  const time=Number(target.value),pace=Math.round(Number($("#wpm").value)*(modalNarrator?.value().pace??1));
  $("#duration-summary").value=durationLabel(time)+' hedef · '+durationLabel(Math.max(1,time-Number(tolerance.value)))+'–'+durationLabel(Math.min(Number(target.max),time+Number(tolerance.value)))+' aralık · ≈ '+wordBudget(time,pace)+' kelime';
  $("#duration-presets").querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(Number(b.dataset.seconds)===time)));
 };
 function setFormat(changed=false){
  const shorts=format.value==="Shorts";
  target.max=shorts?180:900;
  if(changed&&(fresh||Number(target.value)>Number(target.max))){
   target.value=shorts?45:300;tolerance.value=Math.round(Number(target.value)*.1);
  }
  $("#duration-presets").innerHTML=(shorts?[30,45,60,90,180]:[180,300,480,720,900]).map(s=>'<button type="button" data-seconds="'+s+'" aria-pressed="false">'+(s<60?s+' sn':durationLabel(s))+'</button>').join("");
  preview();
 }
 modalNarrator=window.narratorPicker($("#brief-narrator"),{api,esc,tones:home.tones,config:fresh?undefined:cfg.narrator,language:()=>$("#language").value});
 $("#language").addEventListener("change",()=>modalNarrator.languageChanged());
 format.addEventListener("change",()=>setFormat(true));
 $("#duration-presets").addEventListener("click",e=>{
  if(!e.target.dataset.seconds)return;
  target.value=e.target.dataset.seconds;tolerance.value=Math.round(Number(target.value)*.1);preview();
 });
 for(const field of [target,tolerance,$("#wpm"),$("#brief-narrator")])field.addEventListener("input",preview);
 $("#brief-narrator").addEventListener("click",preview);
 setFormat();
}
function collectProfile(){
 for(const field of ["target","tolerance","wpm"])if(!$("#"+field).reportValidity())throw Error("Süre ve konuşma hızı değerlerini kontrol edin.");
 return {genre:$("#genre").value,videoType:$("#kind").value,look:$("#look").value,engine:$("#engine").value,language:$("#language").value,audience:$("#audience").value,
  target:Number($("#target").value),tolerance:Number($("#tolerance").value),durationPolicy:$("#durationPolicy").value,wordsPerMinute:Number($("#wpm").value),
  qualityChecks:[...$("#modal").querySelectorAll("[data-quality]:checked")].map(n=>n.value),narrator:modalNarrator.value(),
  ...Object.fromEntries(Object.keys(briefFields).map(k=>[k,$("#brief-"+k).value]))};
}
function taskDialog(kind,initial={}){
 if(dirty)throw Error("Önce değişikliklerinizi kaydedin.");
 const t=home.tasks[kind], link=kind==="video-url";
 const sources=t.group==="Araştırma"||kind==="production-draft"||link;
 modal('<h2>'+esc(t.name)+'</h2><p>'+esc(t.inputs)+' → '+esc(t.output)+'</p><p class="hint">Brif v'+p.rev+' · '+durationLabel(p.profile.target)+' · ≈ '+wordBudget(p.profile.target,speechPace())+' kelime · '+esc(toneLabel())+'</p>'+select("taskProvider","Model istemcisi",home.providers,provider)+
  input("focus",link?"İnceleme odağı (isteğe bağlı)":"Araştırma sorusu veya editoryal talimat","")+
  (sources?input("taskUrl","YouTube / referans bağlantısı",initial.url||"")+area("sample",link?"Varsa zaman kodlu transkript":"Transkript, yorum veya kaynak örneklemi",initial.sample||"",3):"")+
  '<div id="task-skills"><p class="hint">Göreve bağlanacak beceriler okunuyor…</p></div>'+btn("Görevi başlat","start-task","primary mt",attr("key",kind)));
 const slot=$("#task-skills");
 api(endpoint("job-skills/"+kind)).then(rows=>{
  if(slot.isConnected)slot.innerHTML=skillTrace(rows,"Bu görev için seçilen beceri metinleri.",true);
 }).catch(error=>{if(slot.isConnected)slot.textContent=error.message});
}
async function applyDraft(jobId){
 if(dirty)throw Error("Önce eldeki değişiklikleri kaydedin.");
 const j=jobs.find(x=>x.id===jobId);
 if(!j)throw Error("Ajan taslağı bulunamadı.");
 const overwrite=j.rev!==p.rev;
 if(overwrite&&!confirm("Bu taslak eski sürümden. İncelediğiniz taslak güncel projeye uygulansın mı?"))return false;
 if(j.kind==="production-draft"&&(p.script||p.scenes.length)&&!confirm("Toplu taslak mevcut senaryonun ve sahnelerin yerine geçsin mi?"))return false;
 p=await api(endpoint("apply"),{rev:p.rev,id:jobId,overwrite});
 await refreshLocal();draw();
 return true;
}
function readBeats(){return [...document.querySelectorAll(".beat")].map(el=>Object.fromEntries([...el.querySelectorAll("[data-beat]")].map(n=>[n.dataset.beat,n.dataset.beat==="seconds"?Number(n.value):n.value])))}
async function dispatch(b){
 const cmd=b.dataset.cmd,k=b.dataset.key,id=b.dataset.id;
 switch(cmd){
  case "page":jump(k);break;
  case "close":$("#dialog").close();break;
  case "new":if(canLeave()){preferenceLook=k||"";profileForm(true);preferenceLook=""}break;
  case "profile":if(canLeave())profileForm(false);break;
  case "create":{const cfg=collectProfile(),item=await api("projects",{title:$("#title").value,format:$("#format").value,profile:cfg,brief:$("#brief").value});home=await api("home");$("#dialog").close();page="desk";await load(item.id);break}
  case "save-profile":if(await save({title:$("#title").value,format:$("#format").value,brief:$("#brief").value,profile:collectProfile()}))$("#dialog").close();break;
  case "copy-brief":await navigator.clipboard.writeText(JSON.stringify(await api(endpoint("brief")),null,2));say("Yapım brifi kopyalandı.");break;
  case "save":{
   const field=b.dataset.field;
   const changes={[field]:$("#"+field).value};
   if(page==="analysis")for(const name of ["metrics","analysis"])if($("#"+name).value!==p[name])changes[name]=$("#"+name).value;
   await save(changes);break;
  }
  case "skill-install":await api("skills/install",{id});installedSkills=await api("skills");draw();say("Beceri projeye kuruldu.");break;
  case "backlot":{
   const result=await api(endpoint("backlot"),{});
   $("#backlot-link").innerHTML='<div class="outputLinks"><a target="_blank" rel="noopener" href="'+esc(result.url)+'">Yerel Backlot panosunu aç ↗</a></div>';
   say("Proje Backlot’a aktarıldı.");break;
  }
  case "speech-from":case "montage-from":{
   const ready=await job(cmd==="speech-from"?"transcribe":"montage",{source:id},"codex");
   activeJob=ready.id;refreshSlots();break;
  }
  case "script-tab":if(canLeave()){scriptTab=k;dirty=false;draw()}break;
  case "agent-tab":agentTab=k;draw();break;
  case "agent-group":agentGroup=k;draw();break;
  case "writing-flow":{
   if(!canLeave())break;
   flowId=flows.find(f=>f.template==="writing"&&f.state!=="complete")?.id||"";
   flowTemplate="writing";flowStep=null;page="agents";agentTab="process";dirty=false;draw();
   break;
  }
  case "voice-direction-apply":{
   if(dirty)throw Error("Önce sahne düzenlemelerini kaydedin.");
   p=await api(endpoint("apply-voice-direction"),{rev:p.rev});await refreshLocal();draw();say("Onaylı tonlama sahnelere uygulandı.");
   break;
  }
  case "style-preview":{
   const style=home.styles.find(s=>s.id===k),poster="/api/style-sample/"+style.id+".jpg";
   modal('<h2>'+esc(style.label)+'</h2><p>'+esc(style.description)+'</p>'+
    (style.model?modelMarkup("/api/style-sample/"+style.id+".glb",poster,style.label+" su kilidi"):'<img class="style-large" src="'+poster+'" alt="'+esc(style.label)+' su kilidi">')+
    '<div class="actions">'+btn("Bu stille yeni yapım","new","primary",attr("key",style.id))+'</div>');
   break;
  }
  case "scene-model":{
   const index=Number(k),scene=p.scenes[index],root="/api/p/"+p.id;
   if(!scene?.objects?.length)throw Error("Bu sahnede gösterilecek 3B nesne yok.");
   modal('<h2>'+esc(scene.title)+'</h2>'+modelMarkup(root+"/model/"+index+"?preview=1",root+"/still/"+index+"?v="+p.rev,scene.title)+
    '<p><a href="'+root+'/model/'+index+'">GLB indir</a></p>');
   break;
  }
  case "study-task":{
   const study=home.creatorStudies.find(s=>s.id===k);
   taskDialog("video-url",{url:study.url});break;
  }
  case "creator-studies":{
   jump("library");$("#creator-studies")?.scrollIntoView({block:"start"});break;
  }
  case "model-play":{
   const model=$("#dialog model-viewer");
   if(!model?.loaded){say("3B model yükleniyor.");break}
   if(!model.availableAnimations?.length){say("Bu model sabit.");break}
   if(model.paused){model.play();b.textContent="Hareketi duraklat";b.setAttribute("aria-pressed","true")}
   else{model.pause();b.textContent="Hareketi oynat";b.setAttribute("aria-pressed","false")}
   break;
  }
  case "study-brief":{
   const study=home.creatorStudies.find(s=>s.id===k);
   const note=study.creator+" · "+study.video+"\n"+study.url+"\n"+study.experiment;
   const prior=p.profile.references||"";
   if(prior.includes(note)){say("Bu referans zaten brifte.");break}
   await save({profile:{references:[prior,note].filter(Boolean).join("\n\n")}});say("Üretici referansı yapım brifine eklendi.");
   break;
  }
  case "flow-step":{
   flowStep=Number(k);refreshSlots();
   if(matchMedia("(max-width:760px)").matches){
    $(".flow-inspector")?.focus({preventScroll:true});$(".flow-inspector")?.scrollIntoView({block:"start"});
   }
   break;
  }
  case "flow-setup":{
   const [label,steps]=home.flows[flowTemplate];
   modal('<h2>'+esc(label)+'</h2><p>İlk ajan · '+esc(flowRoles[steps[0]]||home.tasks[steps[0]].name)+'</p>'+
    select("flowProvider","Model istemcisi",home.providers,provider)+area("flowFocus","Ajanlara ortak talimat (isteğe bağlı)","",3)+
    '<p class="hint">Yapım brifi ve bu talimat tüm adımlara aktarılır.</p>'+btn("İlk ajanı başlat","flow-start","primary mt"));
   $("#flowFocus").maxLength=1800;
   break;
  }
  case "task":taskDialog(k);break;
  case "analyze-url":{
   const url=$("#analysis-url").value.trim();
   if(!url){$("#analysis-url").focus();throw Error("Önce YouTube bağlantısını girin.")}
   taskDialog("video-url",{url,sample:$("#analysis-sample").value});break;
  }
  case "inspect-url":{
   const url=$("#analysis-url").value.trim(),slot=$("#url-coverage");
   if(!url){$("#analysis-url").focus();throw Error("Önce YouTube bağlantısını girin.")}
   slot.textContent="YouTube verisi ve altyazı kontrol ediliyor…";
   try{
    const data=await api(endpoint("inspect-video"),{url,sample:$("#analysis-sample").value});
    if(slot.isConnected)slot.innerHTML=evidenceView(data);
   }catch(error){if(slot.isConnected)slot.textContent=error.message}
   break;
  }
  case "start-task":{
   const url=$("#taskUrl")?.value.trim()||"";
   if(k==="video-url"&&!url){$("#taskUrl").focus();throw Error("YouTube bağlantısını girin.")}
   const started=await job(k,{focus:$("#focus").value,url,sample:$("#sample")?.value||""},$("#taskProvider").value);
   activeJob=started.id;$("#dialog").close();
   if(!$("#history")){agentTab="history";jump("agents")}
   refreshSlots();$("#history")?.scrollIntoView({block:"nearest"});break;
  }
  case "flow-start":{
   const r=await api(endpoint("flow"),{rev:p.rev,template:flowTemplate,provider:$("#flowProvider").value,focus:$("#flowFocus").value});
   flowId=r.id;flowStep=null;$("#dialog").close();await refreshLocal();rememberLocation();break;
  }
  case "advance":await api(endpoint("advance"),{rev:p.rev,id});flowStep=null;await refreshLocal();break;
  case "flow-revise":{
   modal('<h2>Revizyon iste</h2><p>'+esc(fromJob(jobs.find(j=>j.id===id)))+'</p>'+
    area("revisionFeedback","Taslakta ne değişmeli?","",4)+btn("Revizyonu gönder","flow-resubmit","primary mt",attr("id",id)+" "+attr("key",k)));
   $("#revisionFeedback").maxLength=1800;
   break;
  }
  case "flow-resubmit":{
   await api(endpoint("revise"),{rev:p.rev,id:k,job:id,text:$("#revisionFeedback").value});
   flowStep=null;$("#dialog").close();await refreshLocal();say("Revizyon talebi ajana gönderildi.");
   break;
  }
  case "flow-apply":{
   if(!await applyDraft(id))break;
   const run=flows.find(f=>f.id===k);
   flowStep=null;
   if(run?.state==="ready"){
    try{await api(endpoint("advance"),{rev:p.rev,id:k});say("Taslak onaylandı. Sıradaki ajan başladı.")}
    catch(err){say("Taslak onaylandı. Sıradaki adım bekliyor. "+err.message)}
    await refreshLocal();
   }else{refreshSlots();say("Akış tamamlandı.")}
   break;
  }
  case "result":{
   if(!canLeave())break;
   const j=jobs.find(x=>x.id===id),run=flows.find(f=>f.id===j?.workflow||f.job===id);
   activeJob=id;dirty=false;page="agents";agentTab=run?"process":"history";
   if(run){flowId=run.id;flowStep=null}
   draw();$("#history")?.scrollIntoView({block:"nearest"});break;
  }
  case "apply":{
   if(await applyDraft(id)){flowStep=null;refreshSlots();say("Ajan taslağı projeye alındı.")}
   break;
  }
  case "cancel":await api(endpoint("cancel"),{id});await refreshLocal();break;
  case "restore":if(confirm("Önceki metin yeni sürüm olarak açılsın mı?")){p=await api(endpoint("restore"),{rev:p.rev,id:Number(id)});dirty=false;draw();await refreshLocal()}break;
  case "note":case "approve":p=await api(endpoint(cmd),{rev:p.rev,text:$("#note")?.value});if(cmd==="note")clearFields(["note"]);dirty=false;draw();break;
  case "reference":if(dirty)throw Error("Önce kaynak defterini kaydedin.");p=await api(endpoint("reference"),{rev:p.rev,url:$("#reference").value});draw();break;
  case "split-text":{
   if(!confirm("Metindeki satırlar mevcut anlatı kartlarının yerine geçsin mi?"))break;
   const chunks=($("#script")?.value||p.script).split(/\n+|(?<=[.!?])\s+/).map(x=>x.trim()).filter(Boolean).slice(0,32);
   if(!chunks.length)throw Error("Önce metni yazın.");
   scriptTab="beats";await save({script:$("#script")?.value||p.script,beats:chunks.map((voice,i)=>({title:"Bölüm "+(i+1),voice,visual:"",source:"",seconds:Math.min(60,Math.max(2,Math.ceil(voice.split(/\s+/).length*60/speechPace())))}))});break;
  }
  case "beat-add":$("#beats").insertAdjacentHTML("beforeend",beat({title:"Yeni bölüm",seconds:4},readBeats().length));dirty=true;rememberField("beats",readBeats());break;
  case "beat-up":case "beat-down":case "beat-remove":{
   const el=b.closest(".beat");
   if(cmd==="beat-remove")el.remove();else if(cmd==="beat-up"&&el.previousElementSibling)el.before(el.previousElementSibling);else if(cmd==="beat-down"&&el.nextElementSibling)el.after(el.nextElementSibling);
   dirty=true;rememberField("beats",readBeats());break;
  }
  case "beat-save":await save({beats:readBeats()});break;
  case "beat-scenes":{
   const current=readBeats();
   if(!current.length)throw Error("Önce bir anlatı kartı ekleyin.");
   if(p.scenes.length&&!confirm("Anlatı kartlarından yeni bir sahne planı oluşturulsun mu? Mevcut plan sürüm geçmişine alınır."))break;
   page="edit";await save({beats:current,scenes:current.map(t=>({title:t.title,voice:t.voice,seconds:t.seconds,style:p.profile.look,objects:[],visual:t.visual,source:t.source}))});break;
  }
  case "align":{
   const data=await api(endpoint("retention"),{csv:$("#metrics").value,render:$("#timeline").value});
   $("#aligned").innerHTML=data.length?'<table class="timetable"><thead><tr><th>Saniye</th><th>Tutma</th><th>Sahne</th></tr></thead><tbody>'+data.slice(0,200).map(r=>'<tr><td>'+r.second+'</td><td>%'+r.percent+'</td><td>'+esc(r.scene)+'</td></tr>').join("")+'</tbody></table><p class="hint">Post-mortem ajan görevi görev geçmişinde açılır (projede açık bir post-mortem varken yenisi açılmaz).</p>':'<p class="hint">Eşleşen veri bulunamadı. Sütun adlarını ve video süresini kontrol edin.</p>';break;
  }
  case "rule-approve":case "rule-reject":
   await api("playbook/decide",{id:Number(id),approve:cmd==="rule-approve"});await loadPlaybook();
   say(cmd==="rule-approve"?"Kural playbook’a eklendi.":"Kural reddedildi.");break;
  case "connections":modal('<h2>Ajan bağlantıları</h2>'+Object.entries(home.providers).map(([k,v])=>'<div class="entry"><strong>'+esc(v)+'</strong> · '+(home.agents[k]?"CLI bulundu":"CLI ve oturum gerekli")+'</div>').join("")+
   '<p>Atolye klasörünü istemcide açın. Kimi için <code>kimi --mcp-config-file .mcp.json</code> kullanın.</p><p class="hint">İstemciye “Plansekans pending_assignments ile görevimi al ve return_draft ile projeye geri gönder” diyebilirsiniz.</p>');break;
  case "play":{const j=latest();if(j)modal('<h2>Son film</h2><video class="fullVideo" controls autoplay playsinline src="/api/render/'+j.id+'?inline=1"></video><div class="outputLinks"><a href="/api/render/'+j.id+'">MP4 indir</a></div>');break}
  case "team":modal('<h2>Ekibim</h2><p>'+esc(me.name)+' olarak bağlısınız.</p>'+(me.seat==="owner"?'<div class="actions">'+btn("Davet oluştur","invite","primary")+btn("Ortak erişimini kapat","revoke")+'</div><p class="hint mt">Ortak editör HTTPS üzerinden bağlanır. Bilgisayarın ve tünelin açık kalması gerekir.</p><div id="inviteOut"></div>':''));break;
  case "invite":{const d=await api("invite",{});$("#inviteOut").innerHTML=input("inviteLink","Tek kullanımlık davet",d.url,"url","readonly")+btn("Bağlantıyı kopyala","copy","mt");break}
  case "copy":await navigator.clipboard.writeText($("#inviteLink").value);say("Davet kopyalandı.");break;
  case "revoke":if(confirm("Ortak oturumu ve daveti kapatılsın mı?")){await api("revoke",{});$("#dialog").close();say("Ortak erişimi kapandı.")}break;
 }
}
async function update(){
 if(!p||checking||document.hidden)return;checking=true;
 const key=p.id,token=++pollToken;
 try{const [next,j,f]=await Promise.all([api(endpoint()),api(endpoint("jobs")),api(endpoint("workflows"))]);
  if(key!==p.id||token!==pollToken)return;
  if(next.rev>p.rev){if(!dirty&&!$("#dialog").open){p=next;jobs=j;flows=f;draw()}else if(!$("#conflict"))$("#main").insertAdjacentHTML("afterbegin",'<p id="conflict" class="alert">Başka bir editör yeni sürüm kaydetti. Yerel metninizi kopyalayıp sayfayı güncelleyin.</p>')}
  else if(JSON.stringify(j)!==JSON.stringify(jobs)||JSON.stringify(f)!==JSON.stringify(flows)){jobs=j;flows=f;editor?.updateJobs?.(jobs);refreshSlots()}
 }catch(e){if(e.status===401)location.reload()}finally{checking=false}
}
document.addEventListener("click",async e=>{const b=e.target.closest("[data-cmd]");if(!b||!me)return;b.disabled=true;try{await dispatch(b)}catch(err){if($("#dialog").open){let alert=$("#modal .dialogError");if(!alert){alert=document.createElement("p");alert.className="alert dialogError";alert.setAttribute("role","alert");$("#modal").append(alert)}alert.textContent=err.message}else say(err.message)}finally{b.disabled=false}});
document.addEventListener("input",e=>{
 if(!e.target.closest("main")||e.target.closest(".film-editor,#performance"))return;
 if(textFields.has(e.target.id)){rememberField(e.target.id,e.target.value);if(e.target.id!=="note")dirty=true}
 if(e.target.matches("[data-beat]")){dirty=true;rememberField("beats",readBeats())}
});
document.addEventListener("change",async e=>{try{
 if(e.target.id==="projectSelect"){if(canLeave()){page="desk";flowId=null;flowStep=null;await load(e.target.value)}else e.target.value=p.id}
 if(e.target.id==="provider")provider=e.target.value;
 if(e.target.id==="flow-run"){flowId=e.target.value;flowStep=null;refreshSlots();rememberLocation();$("#flow-run")?.focus({preventScroll:true})}
 if(e.target.id==="flowTemplate"){flowTemplate=e.target.value;flowStep=null;refreshSlots();$("#flowTemplate")?.focus({preventScroll:true})}
 if(e.target.id==="repoFilter"){libraryFilter=e.target.value;draw()}
 if(e.target.id==="import"&&e.target.files[0]){const f=e.target.files[0];if(f.size>42000)throw Error("Video analizi CSV dosyası en fazla 42 KB olabilir.");$("#metrics").value=await f.text();rememberField("metrics",$("#metrics").value);dirty=true}
 }catch(err){say(err.message)}});
async function init(){
 try{
  const token=new URLSearchParams(location.hash.slice(1)).get("davet"),query=new URLSearchParams(location.search);
  if(token)history.replaceState(null,"",location.pathname+location.search);
  me=await api(token?"join":"session",token?{token}:{});$("#seat").textContent=me.name;home=await api("home");
  const wanted=query.get("view"),section=query.get("section");
  if(Object.hasOwn(pages,wanted))page=wanted;
  if(page==="agents"){
   if(Object.hasOwn(agentTabs,section))agentTab=section;
   flowId=query.get("flow");
  }
  if(["script","outline","hooks","beats","review","packaging","metadata","shorts"].includes(section))scriptTab=section;
  await load(home.projects.find(x=>x.id===query.get("project"))?.id||home.projects[0].id);setInterval(update,3200);
 }
 catch(e){$("aside").hidden=true;$("[data-cmd=team]").hidden=true;$("#main").innerHTML=title(e.status===401?"Davetle giriş":"Stüdyo açılmadı",e.status===401?"Ekip kurucusunun gönderdiği davet bağlantısını açın.":esc(e.message))}
}
init();
