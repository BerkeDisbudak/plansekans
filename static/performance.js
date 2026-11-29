"use strict";
window.performanceDesk = async function performanceDesk(root, {api, say, esc, project}) {
  const number = v => v == null ? "—" : new Intl.NumberFormat("tr-TR",{maximumFractionDigits:2}).format(v);
  const dateTime = s => new Date(s).toLocaleString("tr-TR",{dateStyle:"short",timeStyle:"short"});
  const day = n => { const d = new Date(); d.setDate(d.getDate()-n);return d.toLocaleDateString("sv-SE"); };
  const form = (label, html) => `<label>${label}${html}</label>`;
  const field = (key, type, attrs="") => `<input name="${key}" type="${type}" ${attrs}>`;
  const urlField = () => form("Video bağlantısı veya kimliği",field("url","text","required placeholder='YouTube bağlantısı'"));
  const format = () => form("Format",'<select name="format"><option>Video</option><option>Shorts</option><option>Canlı</option></select>');
  const period = () => `<div class="row">${form("Dönem başlangıcı",field("start","date",`value="${day(28)}" required`))}${form("Dönem sonu",field("end","date",`value="${day(1)}" required`))}</div>`;
  const options = (pairs,selected="")=>pairs.map(([id,t])=>`<option value="${esc(id)}" ${String(selected)===String(id)?"selected":""}>${esc(t)}</option>`).join("");
  const table = (heads,rows) => rows.length ? `<div style="max-height:28rem;overflow:auto"><table style="width:100%;text-align:left;border-spacing:0 .6rem"><thead><tr>${heads.map(h=>`<th scope="col">${h}</th>`).join("")}</tr></thead><tbody>${rows.map(r=>"<tr>"+r.map(c=>"<td style='padding:0 .65rem 0 0'>"+c+"</td>").join("")+"</tr>").join("")}</tbody></table></div>` : "";
  const graph=(rows,key="views",desc="Günlük görüntüleme")=>{
    const valid=rows.filter(x=>x[key]!=null);
    if (!valid.length) return "";
    const max=Math.max(1,...valid.map(x=>x[key]));
    const dx = Math.max(1,valid.length-1);
    const points=valid.map((x,i)=>`${(8+i/dx*584).toFixed(2)},${(88-x[key]/max*76).toFixed(2)}`).join(" ");
    return `<figure style="margin:1rem 0"><figcaption><b>${esc(desc)}</b> · en yüksek ${number(max===1?Math.max(...valid.map(x=>x[key])):max)}</figcaption><svg viewBox="0 0 600 96" width="100%" height="115" preserveAspectRatio="none" role="img" aria-label="${esc(desc)}"><path d="M8 88H592" stroke="currentColor" opacity=".25"/>${valid.length===1?`<circle cx="8" cy="${88-valid[0][key]/max*76}" r="4" fill="#a45b36"/>`:`<polyline points="${points}" fill="none" stroke="#a45b36" stroke-width="3" vector-effect="non-scaling-stroke"/>`}</svg><small>${esc(valid[0].day||valid[0].captured?.slice(0,10))} – ${esc(valid.at(-1).day||valid.at(-1).captured?.slice(0,10))}</small></figure>`;
  };
  const scopeName=s=>s==="channel"?"Kanal":s==="videos"?"İçerik tablosu":s==="days"?"Günlük seri":s==="video-day"?"Videoların günleri":"Video "+s.replace("video:","");
  let state,selected=null,videoFilter="",report;
  const q=s=>root.querySelector(s);
  const buttonsBusy=(f,b)=>f.querySelectorAll("button").forEach(btn=>btn.disabled=b);
  async function refresh(key) {
    state=await api("performance");
    selected=key||selected||state.reports[0]?.id;
    if (selected && !state.reports.some(r=>r.id===Number(selected))) selected=state.reports[0]?.id;
    report=selected?await api("performance/report/"+Number(selected)):null;
    if (!root.isConnected) return;
    draw();
  }
  function draw() {
    root.innerHTML=`<section class="card"><h2>Kanal performansı</h2><p class="muted">${state.oauth?"YouTube araştırma aracında yerel hesap kaydı bulundu.":"Kanal henüz bağlı değil. Studio’nun gelişmiş modundan CSV aktarabilir veya YouTube araştırma aracında salt okunur OAuth oturumu açabilirsiniz."}</p>
      <div class="grid"><details><summary>Studio CSV aktar</summary><form data-op="import">
      <p class="hint">İçerik tablosu veya günlük çizelge CSV dosyasını seçin. Tarihleri Studio’da dışa aktardığınız dönemle eşleştirin.</p>
      ${form("Kanal adı",field("channel","text","required value='Kanalım' maxlength='160'"))}
      ${period()}${form("Studio CSV",field("file","file","accept='.csv,.tsv,text/csv' required"))}<button class="mt">Raporu içe aktar</button></form></details>
      <details><summary>YouTube hesabından getir</summary><form data-op="sync">
      ${period()}${form("Tek video (isteğe bağlı)",field("video","text","placeholder='Bağlantı veya kimlik'"))}<button class="mt" ${state.oauth?"":"disabled"}>Kanal verisini çek</button></form></details></div></section>
      <section class="card mt"><h3>Ölçüm raporları</h3>${state.reports.length?`<label>Rapor<select id="reportMenu">${options(state.reports.map(r=>[r.id,`${r.channel} · ${r.start} / ${r.end} · ${scopeName(r.scope)} · ${r.source}`]),selected)}</select></label><div id="reportBody"></div>`:"<p>Henüz ölçüm yok. İlk rapor geldiğinde kanal ve video metrikleri burada görünür.</p>"}</section>
      <section class="card mt"><h2>Kanal tarama ve video seçimi</h2>
      <form data-op="channel">${form("Açık YouTube kanalı",field("url","text","placeholder='@kanal veya YouTube kanal bağlantısı' required"))}<button class="mt">Videoları getir</button></form>
      <div class="mt">${(state.channels||[]).map(channelCard).join("")}</div></section>
      <section class="card mt"><h2>Rakip videolar</h2><p class="muted">Bir videonun açık sayaçlarını tarihli kaydedin. Karşılaştırma aynı kanaldan, aynı formatta ve yakın yayın yaşındaki üç ayrı video gerektirir.</p>
      <details><summary>Video takibe al</summary><form data-op="track">${urlField()}${format()}<button class="mt">Açık sayaçları al · ${esc(state.public_source)}</button></form></details>
      <details class="mt"><summary>Gözlediğim sayacı elle ekle</summary><form data-op="manual">${urlField()}${format()}
      ${form("Kanal adı veya kanal kimliği",field("channel","text","required maxlength='160'"))}${form("Video başlığı",field("title","text","required maxlength='220'"))}
      ${form("Yayın günü",field("published","date","required"))}${form("Ölçüm zamanı (yerel)",field("captured","datetime-local","required"))}
      ${form("Görüntüleme",field("views","number","required min='0' step='1'"))}
      <div class="row">${form("Beğeni (isteğe bağlı)",field("likes","number","min='0' step='1'"))}${form("Yorum (isteğe bağlı)",field("comments","number","min='0' step='1'"))}</div>
      <button class="mt">Tarihli ölçümü kaydet</button></form></details><div class="mt">${state.competitors.length?state.competitors.map(competitorCard).join(""):"<p>Henüz takip edilen video yok.</p>"}</div></section>`;
    const menu=q("#reportMenu");
    if(menu) menu.onchange=()=>{videoFilter=""; refresh(Number(menu.value)).catch(e=>say(e.message));};
    if(report) renderReport();
    root.querySelectorAll("form[data-op]").forEach(f=>f.onsubmit=async ev=>{
      ev.preventDefault();const body=Object.fromEntries(new FormData(f));
      const op=f.dataset.op;
      buttonsBusy(f,true);
      try {
        if(op==="import"){
          if(body.file.size>450000) throw Error("450 KB altında bir CSV seçin veya daha kısa bir dönem dışa aktarın.");
          body.csv=await body.file.text(); delete body.file;
        }
        if(op==="manual") body.captured=new Date(body.captured).toISOString();
        const res=await api("performance/"+op,body);videoFilter="";await refresh(res.id||selected);say("Ölçüm kaydedildi.");
      }catch(e){say(e.message);buttonsBusy(f,false);}
    });
    root.querySelectorAll("[data-measure]").forEach(b=>b.onclick=async()=>{
      b.disabled=true;
      try{await api("performance/snapshot",{video:b.dataset.measure,format:b.dataset.format});await refresh();say("Yeni açık sayaçlar kaydedildi.");}catch(e){say(e.message);b.disabled=false;}
    });
    root.querySelectorAll("[data-pick]").forEach(b=>b.onclick=()=>{
      const form=q('form[data-op="track"]');
      form.closest("details").open=true;
      const field=form.querySelector('input[name="url"]');
      if(field){field.value="https://www.youtube.com/watch?v="+b.dataset.pick;field.focus()}
    });
  }
  function channelCard(c){
    return `<div class="entry"><h3><a href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.title)}</a></h3>
      <p class="hint">${esc(c.source)} · ${esc(dateTime(c.captured))}${c.subscribers==null?"":" · "+number(c.subscribers)+" abone"}${c.views==null?"":" · "+number(c.views)+" toplam görüntüleme"}</p>
      ${table(["Son videolar",""],(c.videos||[]).map(v=>[`<a href="https://www.youtube.com/watch?v=${esc(v.id)}" target="_blank" rel="noopener">${esc(v.title)}</a>`,`<button type="button" data-pick="${esc(v.id)}">Takip için seç</button>`]))}</div>`;
  }
  function renderReport(){
    const d=report.payload;
    const allVideos=[...d.videos,...d.days.filter(x=>x.video||x.title)];
    const keys=new Map(allVideos.map(r=>[r.video||r.title,r.title||r.video]));
    const filter=x=> !videoFilter||(x.video||x.title)===videoFilter;
    const videos=d.videos.filter(filter);
    const days=d.days.filter(filter).sort((a,b)=>a.day.localeCompare(b.day));
    const summary=videoFilter? videos.find(filter):d.total;
    const showMetrics=(rows)=>table(["İçerik / gün","Görüntüleme","İzlenme, sa.","Ort. süre, sn.","Ort. izlenen, %","Gösterim","CTR, %"],rows.map(x=>[esc(x.day||x.title||x.video),...["views","hours","avg_seconds","avg_percent","impressions","ctr"].map(k=>number(x[k]))]));
    const reportBody=q("#reportBody");
    reportBody.innerHTML=`<p class="hint">${esc(report.source)} · Aktarım ${esc(dateTime(report.captured))}${d.label?" · "+esc(d.label):""}</p>
      ${keys.size?`<label>İçerik seç<select id="videoMenu">${options([["","Tüm içerikler"],...keys],videoFilter)}</select></label>`:""}
      ${summary?showMetrics([{...summary,title:videoFilter?"Seçilen içerik":report.scope.startsWith("video:")?"Video toplamı":"Rapor toplamı"}]):""}
      ${days.length && (report.scope!=="video-day"||videoFilter)?graph(days):""}
      ${videos.length?`<h4>Videolar</h4>${showMetrics(videos)}`:""}
      ${days.length?`<h4>Günlük değerler</h4>${showMetrics(days.map(r=>({...r,day:r.day+(r.title||r.video?" · "+(r.title||r.video):"")})))}`:""}
      <p class="hint">Çizgi, rapordaki ölçümleri gösterir. Tablodaki “—” kaynağın bu ölçümü sağlamadığını belirtir.</p>
      ${report.suggestions.length?`<h4>Sonraki inceleme</h4>${report.suggestions.map(t=>"<p>"+esc(t)+"</p>").join("")}`:""}`;
    if(q("#videoMenu")) q("#videoMenu").onchange=e=>{videoFilter=e.target.value;renderReport();};
  }
  function competitorCard(item){
    const c=item.comparison, last=item.history[0];if(!last) return "";
    const history=[...item.history].reverse();
    return `<article class="entry"><h3><a target="_blank" rel="noopener" href="https://www.youtube.com/watch?v=${esc(item.id)}">${esc(item.title)}</a></h3><p>${esc(item.channel)} · ${esc(item.format)} · Yayın ${esc(item.published)}</p>
      <p><b>${number(last.views)} görüntüleme</b> · ${esc(dateTime(last.captured))}</p>
      <p class="hint">${c.low}–${c.high} günlük benzerler · ${c.n} video${c.median==null?" · Medyan için en az üç benzer video gerekli.":` · Medyan ${number(c.median)} · Oran ${c.ratio==null?"hesaplanamadı":number(c.ratio)+"×"}`}</p>
      <button data-measure="${esc(item.id)}" data-format="${esc(item.format)}">Güncel ölçüm al</button>
      <details class="mt"><summary>Ölçüm geçmişi (${history.length})</summary>${history.length>1?graph(history,"views","Toplam görüntüleme sayacı"):""}
      ${table(["Ölçüm zamanı","Kaynak","Görüntüleme","Beğeni","Yorum"],item.history.map(x=>[esc(dateTime(x.captured)),esc(x.source),number(x.views),number(x.likes),number(x.comments)]))}</details></article>`;
  }
  try { await refresh(); }
  catch(e){root.innerHTML="<section class='card'><h3>Ölçümler yüklenemedi</h3><p>"+esc(e.message)+"</p></section>";}
};
