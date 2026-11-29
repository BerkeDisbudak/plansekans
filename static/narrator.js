(() => {
 "use strict";
 const locales={"Türkçe":"tr-TR","İngilizce":"en-US","Almanca":"de-DE","İspanyolca":"es-ES","Fransızca":"fr-FR"};
 const samples={
  tr:"Bir gemi yokuş çıkar mı? [[Su seviyesi]] yükselince şehirden büyük bir yük bile yukarı çıkar.",
  en:"Can a ship climb a hill? As the [[water level]] rises, the ship rises with it.",
  de:"Kann ein Schiff bergauf fahren? Steigt der [[Wasserstand]], steigt auch das Schiff.",
  es:"¿Puede un barco subir una colina? Cuando sube el [[nivel del agua]], el barco sube con él.",
  fr:"Un bateau peut-il gravir une colline ? Quand le [[niveau de l’eau]] monte, le bateau monte aussi."
 };
 let catalogRequest;
 window.voiceLocale=language=>locales[language]||"tr-TR";
 window.getVoiceCatalog=api=>catalogRequest??=(api("editor/voice-catalog").catch(error=>{catalogRequest=null;throw error}));
 window.narratorPicker=function(host,{api,esc,config={},tones,language,saved}){
  const state={locale:"",engine:"auto",id:"",label:"",tone:"plain",pace:1,pitch:1,emphasis:0,pauseMs:0,level:1,direction:"",...config};
  let catalog, remote=[], sampleOrder=0;
  const $=selector=>host.querySelector(selector);
  const row=(name,label,low,high,step)=>`<label class="narrator-range">${label}<output data-value="${name}"></output><input type="range" data-narrator="${name}" min="${low}" max="${high}" step="${step}" value="${state[name]}"></label>`;
  const options=(items,current)=>Object.entries(items).map(([k,v])=>`<option value="${esc(k)}" ${current===k?"selected":""}>${esc(v)}</option>`).join("");
  const out=(name,value)=>name==="pauseMs"?`${value} ms`:name==="pace"||name==="pitch"?`${value.toFixed(2)}×`:`${Math.round(value*100)}%`;
  host.innerHTML=`<div class="formGrid"><label>Dil<select data-narrator="locale" aria-label="Anlatıcı dili"></select></label>
   <label>Ses motoru<select data-narrator="engine"></select></label></div>
   <div class="narrator-select"><label>Konuşmacı<select data-narrator="id" aria-label="Proje konuşmacısı"></select></label>
   <button type="button" data-narrator-act="sample" disabled>Örnek dinle</button></div>
   <div data-narrator-status role="status" class="hint">Ses kataloğu açılıyor…</div><div data-narrator-audio></div>
   ${saved?'<details class="narrator-providers"><summary>Ses motorlarının durumu</summary><ul data-narrator-providers></ul></details>':""}
   <div class="narrator-tones" aria-label="Anlatım tonu">${Object.entries(tones).map(([k,t])=>`<button type="button" data-tone="${k}" aria-pressed="false">${esc(t.name)}</button>`).join("")}</div>
   <p class="hint" data-narrator-direction></p>
   <div class="narrator-ranges">${row("pace","Hız",.65,1.5,.01)}${row("pitch","Perde",.75,1.35,.01)}${row("emphasis","Vurgu",0,1,.05)}${row("pauseMs","Durak",0,900,5)}${row("level","Ses seviyesi",0,1,.05)}</div>
   <label class="field">Ajana ses yönetimi notu<textarea data-narrator="direction" maxlength="800" rows="2" placeholder="Örn. Açılışta merak uyandır, cevaptan önce kısa dur.">${esc(state.direction)}</textarea></label>
   ${saved?'<label class="brief-check"><input type="checkbox" data-bind-scenes> Sahneye özel yapay sesleri de proje anlatıcısına bağla</label><button type="button" class="primary" data-narrator-act="save">Anlatıcıyı kaydet</button>':""}`;
  const status=message=>{$("[data-narrator-status]").textContent=message};
  const locale=()=>state.locale||window.voiceLocale(language());
  function controls(){
   host.querySelectorAll("[data-tone]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.tone===state.tone)));
   $("[data-narrator-direction]").textContent=tones[state.tone]?.direction||"";
   host.querySelectorAll("[data-value]").forEach(el=>{
    const name=el.dataset.value;
    el.value=out(name,state[name]);$('[data-narrator="'+name+'"]').value=state[name];
   });
  }
  function renderChoices(){
   if(!catalog)return;
   const lang=locale(), candidates=[...catalog.voices,...remote].filter(v=>v.language===lang||v.language==="multi");
   const available=catalog.providers.filter(v=>v.ready&&v.id!=="recording"&&(v.id==="silent"||v.id==="elevenlabs"||candidates.some(c=>c.engine===v.id)));
   const providers={auto:"Otomatik · yerel",...Object.fromEntries(available.map(p=>[p.id,p.name]))};
   if(!providers[state.engine])providers[state.engine]="Önceki motor · bu dilde hazır değil";
   $('[data-narrator="locale"]').innerHTML=options({"":"Senaryo dili · "+(catalog.languages[lang]||lang),...catalog.languages},state.locale);
   $('[data-narrator="engine"]').innerHTML=options(providers,state.engine);
   const voices=candidates.filter(v=>state.engine==="auto"?["piper","windows","kokoro"].includes(v.engine):v.engine===state.engine);
   const labels={piper:"Piper",windows:"Windows",kokoro:"Kokoro",azure:"Azure",elevenlabs:"ElevenLabs"};
   if(["azure","elevenlabs"].includes(state.engine)&&!state.id&&voices.length){
    state.id=voices[0].id;state.label=voices[0].name;
   }
   const names=Object.fromEntries(voices.map(v=>[state.engine==="auto"?v.engine+"|"+v.id:v.id,v.name+" · "+labels[v.engine]]));
   if(state.id&&!names[state.id])names[state.id]=(state.label||state.id)+" · kayıtlı";
   const speaker=$('[data-narrator="id"]');
   const defaults=["azure","elevenlabs"].includes(state.engine)&&voices.length?{}:{"":state.engine==="silent"?"Sessiz":"Dile uygun varsayılan"};
   speaker.innerHTML=options({...defaults,...names},state.id);
   speaker.disabled=state.engine==="silent";
   const listen=$('[data-narrator-act="sample"]');
   listen.disabled=state.engine==="silent"||(!voices.length&&!state.id);
   status(state.engine==="elevenlabs"&&!voices.length?"Hesaptaki konuşmacılar yükleniyor…":!voices.length&&state.engine!=="silent"?"Bu dilde seçili motor için hazır konuşmacı yok.":"");
  }
  function updateAudio(){++sampleOrder;$("[data-narrator-audio]").replaceChildren();}
  async function loadRemote(){
   if(state.engine!=="elevenlabs"||remote.length||!catalog?.providers.some(p=>p.id==="elevenlabs"&&p.ready))return;
   try{remote=await api("editor/elevenlabs");if(host.isConnected&&state.engine==="elevenlabs"){renderChoices();if(!remote.length)status("ElevenLabs hesabında listelenen ses yok.")}}
   catch(error){status(error.message)}
  }
  host.addEventListener("input",e=>{
   const {narrator}=e.target.dataset;
   if(narrator==="direction")state.direction=e.target.value;
   if(e.target.type==="range"&&narrator){state[narrator]=Number(e.target.value);$('[data-value="'+narrator+'"]').value=out(narrator,state[narrator]);updateAudio()}
  });
  host.addEventListener("change",e=>{
   if(e.target.tagName!=="SELECT")return;
   const name=e.target.dataset.narrator;
   if(!name)return;
   state[name]=e.target.value;
   if(name==="id"){
    if(state.engine==="auto"&&state.id)[state.engine,state.id]=state.id.split("|",2);
    state.label=[...catalog.voices,...remote].find(v=>v.engine===state.engine&&v.id===state.id)?.name||"";
   }else{
    state.id="";state.label="";
    if(name==="locale"&&!["auto","silent","elevenlabs"].includes(state.engine)&&!catalog.voices.some(v=>v.engine===state.engine&&v.language===locale()))state.engine="auto";
   }
   updateAudio();renderChoices();loadRemote();
  });
  host.addEventListener("click",async e=>{
   const button=e.target.closest("button");if(!button)return;
   const tone=button.dataset.tone,action=button.dataset.narratorAct;
   if(tone){const {pace,pitch,emphasis,pauseMs}=tones[tone];Object.assign(state,{tone,pace,pitch,emphasis,pauseMs});controls();updateAudio();return}
   if(action==="save"){
    button.disabled=true;
    try{await saved({...state},$("[data-bind-scenes]").checked)}catch(error){status(error.message)}
    finally{button.disabled=false}
   }
   if(action==="sample"){
    if(["azure","elevenlabs"].includes(state.engine)&&!confirm("Örnek metin seçili ses hizmetine gönderilsin mi?"))return;
    const order=++sampleOrder,lang=locale();
    const installed=id=>catalog.voices.some(v=>v.engine===id&&v.language===lang);
    const engine=state.engine!=="auto"?state.engine:lang.startsWith("en-")&&installed("kokoro")?"kokoro":installed("piper")?"piper":"windows";
    button.disabled=true;status("Ses örneği hazırlanıyor…");
    try{
     const sample=await api("editor/audition",{scene:{title:"Anlatıcı provası",style:"flat",seconds:10,objects:[],
      voice:samples[lang.slice(0,2)]||samples.en,voiceEngine:engine,voiceLanguage:lang,voiceName:state.id,voiceTone:state.tone,
      rate:state.pace,pitch:state.pitch,volume:state.level,emphasis:state.emphasis,pauseMs:state.pauseMs}});
     if(order!==sampleOrder||!host.isConnected)return;
     const audio=document.createElement("audio");audio.controls=true;audio.src=sample.url;
     $("[data-narrator-audio]").replaceChildren(audio);audio.play().catch(()=>{});
     status(`Örnek · ${new Intl.NumberFormat("tr",{maximumFractionDigits:1}).format(sample.duration)} sn`);
    }catch(error){if(order===sampleOrder)status(error.message)}
    finally{if(order===sampleOrder)button.disabled=false;else if(host.isConnected)renderChoices()}
   }
  });
  controls();
  window.getVoiceCatalog(api).then(data=>{
   catalog=data;if(!host.isConnected)return;
   const list=$("[data-narrator-providers]");
   if(list)list.innerHTML=catalog.providers.filter(p=>!["silent","recording"].includes(p.id)).map(p=>`<li><strong>${esc(p.name)}</strong> · ${p.ready?"Hazır":esc(p.status)}</li>`).join("");
   renderChoices();loadRemote();
  }).catch(error=>status(error.message));
  return {value:()=>({...state}),languageChanged(){
   if(!state.locale){state.engine="auto";state.id="";state.label="";updateAudio();renderChoices()}
  }};
 };
})();
