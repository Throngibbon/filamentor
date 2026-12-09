// Automatisch erzeugt aus web/index.html – nicht von Hand bearbeiten.
#pragma once
#include <pgmspace.h>
const char INDEX_HTML[] PROGMEM = R"FILAMENTOR_HTML(<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Filamentor</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Big+Shoulders+Display:wght@700;800;900&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{color-scheme:light dark;--bg:light-dark(#f4f4f1,#111214);--card:light-dark(#fff,#1b1c1f);--ink:light-dark(#16171a,#ececea);--mute:light-dark(#62656c,#9a9da3);--line:light-dark(#e1e1dc,#2c2e32);--soft:light-dark(#ecece8,#24262a);--acc:#ff5a1f;--warn:light-dark(#c2410c,#ff8a5b);--ok:light-dark(#15803d,#4ade80);--band:#1b1d21;--bandInk:#f2f2ee}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;overflow-x:clip}
h1,h2,h3{margin:0;line-height:1.1;text-wrap:balance}
button,input,select,textarea{font:inherit;color:inherit}
button{cursor:pointer}button:disabled{opacity:.45;cursor:default}
:focus-visible{outline:3px solid var(--acc);outline-offset:2px}
.wrap{max-width:1240px;margin:0 auto;padding:0 max(4vw,16px)}
header{background:var(--card);border-bottom:1px solid var(--line)}
.top{display:flex;flex-wrap:wrap;align-items:center;gap:12px 16px;padding-block:14px}
.brand{display:flex;align-items:center;gap:12px;margin-right:auto}
.brand h1{font-size:24px}.brand small{display:block;color:var(--mute);font-size:13px}
.tabs{display:flex;gap:4px;background:var(--soft);padding:4px;border-radius:12px}
.tabs button{border:0;background:none;padding:8px 14px;border-radius:9px;min-height:40px;font-weight:600;color:var(--mute)}
.tabs button[aria-selected=true]{background:var(--card);color:var(--ink);box-shadow:0 1px 3px #0002}
.btn{border:1px solid var(--line);background:var(--card);border-radius:10px;padding:10px 16px;min-height:44px;font-weight:600;white-space:nowrap;text-decoration:none;display:inline-flex;align-items:center;justify-content:center}
.btn.pri{background:var(--acc);border-color:var(--acc);color:#fff}
.btn.ghost{background:none}.btn.danger{color:var(--warn)}
.icon{width:44px;padding:0;font-size:20px}
/* Waage */
.scale{background:var(--band);color:var(--bandInk)}
.scaleIn{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1.4fr);gap:20px 32px;padding-block:22px;align-items:center}
.read{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
.read b{font:700 clamp(44px,8vw,76px)/1 ui-rounded,system-ui,sans-serif;font-variant-numeric:tabular-nums;letter-spacing:-.02em;white-space:nowrap}
.read span{font-size:20px;opacity:.7}
.stab{display:flex;align-items:center;gap:8px;font-size:14px;opacity:.85;margin-top:8px}
.dot{width:10px;height:10px;border-radius:50%;background:#666}.dot.on{background:#4ade80;box-shadow:0 0 10px #4ade80}
.sbtns{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
.sbtns .btn{background:#2a2d33;border-color:#3a3e45;color:var(--bandInk)}
.sbtns .btn.pri{background:var(--acc);border-color:var(--acc)}
.sbtns label{display:flex;align-items:center;gap:6px;font-size:14px;padding:0 6px;min-height:44px}
.tag{background:#24272c;border:1px solid #33373e;border-radius:16px;padding:16px;display:flex;gap:16px;align-items:center;min-height:128px}
.tag .k{font-size:13px;opacity:.65}
.tag h2{font-size:22px;margin:2px 0 4px}
.tag .big{font-size:18px;font-weight:600}
.tag .row{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.tag .btn{background:#33373e;border-color:#454a52;color:var(--bandInk)}
.tag .btn.pri{background:var(--acc);border-color:var(--acc)}
.msg{font-size:14px;color:#ffb38f;min-height:21px;margin-top:8px}
.kpis{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1px;background:var(--line);border-bottom:1px solid var(--line)}
.kpi{background:var(--card);padding:12px max(2vw,12px)}
.kpi b{display:block;font:650 clamp(20px,3vw,26px)/1.1 system-ui,sans-serif;white-space:nowrap}
.kpi span{font-size:13px;color:var(--mute)}.kpi.alert b{color:var(--warn)}
.bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;padding-block:18px}
.bar input[type=search],.bar select{min-height:44px;border:1px solid var(--line);background:var(--card);border-radius:10px;padding:8px 12px;font-size:16px}
.bar input[type=search]{flex:1 1 220px}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px}
.chip{border:1px solid var(--line);background:var(--card);border-radius:99px;padding:6px 12px;min-height:36px;font-size:14px;font-weight:500}
.chip[aria-pressed=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
label.tog{display:flex;align-items:center;gap:6px;font-size:14px;color:var(--mute)}
.note{font-size:13px;color:var(--mute)}
.shelf{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px;padding-bottom:48px}
.spool{display:flex;gap:14px;align-items:center;text-align:left;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px;transition:transform .15s,box-shadow .15s}
.spool:hover{transform:translateY(-2px);box-shadow:0 6px 18px #0000001a}
.spool.onscale{border-color:var(--acc);box-shadow:0 0 0 2px var(--acc)}
.spool.empty{opacity:.55}.spool svg{flex:none}
.spool .t{font-size:13px;color:var(--mute);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.spool .n{font-weight:600;line-height:1.25;margin:2px 0 4px}
.spool .w{font-weight:700;font-size:20px;white-space:nowrap}
.spool .w small{font-weight:500;font-size:13px;color:var(--mute)}
.spool .loc{font-size:13px;color:var(--mute);margin-top:4px}
.badge{display:inline-block;font-size:12px;font-weight:600;padding:2px 8px;border-radius:99px;background:color-mix(in srgb,var(--warn) 15%,transparent);color:var(--warn);margin-left:4px;vertical-align:2px}
.badge.nfc{background:var(--soft);color:var(--mute)}
.emptyState{grid-column:1/-1;background:var(--card);border:1px dashed var(--line);border-radius:16px;padding:40px 20px;text-align:center}
.emptyState p{color:var(--mute);max-width:50ch;margin:10px auto 18px}
.ov{position:fixed;inset:0;background:#0008;display:none;align-items:flex-end;justify-content:center;z-index:20}
.ov.on{display:flex}
.sheet{background:var(--card);width:min(640px,100%);max-height:92vh;overflow:auto;border-radius:20px 20px 0 0;padding:22px max(4vw,18px) 28px}
@media(min-width:700px){.ov{align-items:center;padding:20px}.sheet{border-radius:20px}}
.sheet h2{font-size:22px}
.shHead{display:flex;gap:18px;align-items:center;margin-bottom:18px}
.shHead .sub{color:var(--mute);font-size:14px}
.x{margin-left:auto;align-self:flex-start;border:0;background:var(--soft);border-radius:99px;width:40px;height:40px;font-size:20px;line-height:1;flex:none}
.facts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:0 0 18px}
.facts div{background:var(--soft);border-radius:12px;padding:10px 12px}
.facts b{display:block;font-weight:700;font-size:18px;white-space:nowrap}.facts span{font-size:12px;color:var(--mute)}
.act{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px;margin-bottom:18px}
.act form{background:var(--soft);border-radius:14px;padding:12px;display:flex;flex-direction:column;gap:8px}
.act label{font-size:13px;font-weight:600}.act .hint{font-size:12px;color:var(--mute)}
.in{display:flex;gap:6px}.in input{flex:1;width:100%}
input.f,select.f,textarea.f,.in input{border:1px solid var(--line);background:var(--card);border-radius:10px;padding:9px 11px;min-height:44px;font-size:16px;width:100%}
.meta{display:grid;grid-template-columns:auto minmax(0,1fr);gap:6px 16px;font-size:14px;margin:0 0 18px}
.meta dt{color:var(--mute)}.meta dd{margin:0;overflow-wrap:anywhere}
.log{list-style:none;padding:0;margin:0 0 18px;font-size:14px}
.log li{display:flex;justify-content:space-between;gap:10px;padding:7px 0;border-bottom:1px solid var(--line)}
.log li span:last-child{white-space:nowrap;font-variant-numeric:tabular-nums}
.btns{display:flex;flex-wrap:wrap;gap:8px}
.grid2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px;margin-bottom:16px}
.grid2 label{display:flex;flex-direction:column;gap:4px;font-size:13px;font-weight:600}
.grid2 .full{grid-column:1/-1}
input[type=color].f{padding:4px}
h3{font-size:15px;margin:0 0 8px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:18px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px;padding:18px 0 48px}
.rows{display:flex;flex-direction:column;gap:10px}
.r{display:grid;grid-template-columns:6.5em minmax(0,1fr) 5.5em;gap:10px;align-items:center;font-size:14px}
.r .tr{height:14px;background:var(--soft);border-radius:99px;overflow:hidden}
.r .tr i{display:block;height:100%;background:var(--ink);border-radius:99px}
.r span:last-child{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.r span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
textarea.f{min-height:120px;font:13px/1.4 ui-monospace,monospace}
.steps{counter-reset:s;list-style:none;padding:0;margin:0 0 16px;display:flex;flex-direction:column;gap:12px}
.steps li{background:var(--soft);border-radius:12px;padding:12px}
.toast{position:fixed;left:50%;bottom:20px;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:10px 14px;border-radius:12px;display:none;gap:12px;align-items:center;z-index:30;font-size:14px;max-width:calc(100% - 32px)}
.toast.on{display:flex}.toast button{background:none;border:0;color:var(--acc);font-weight:700;min-height:36px}
.offline{background:var(--warn);color:#fff;text-align:center;font-size:14px;padding:6px;display:none}.offline.on{display:block}
@media(max-width:760px){.scaleIn{grid-template-columns:minmax(0,1fr)}}
@media(max-width:600px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.act,.grid2{grid-template-columns:minmax(0,1fr)}.shelf{grid-template-columns:minmax(0,1fr)}.brand h1{font-size:21px}}
@media(prefers-reduced-motion:reduce){.spool{transition:none}.spool:hover{transform:none}}


/* ===== Filamentor-Design: Werkstatt bei Nacht ===== */
:root,:root[data-theme=light],:root[data-theme=dark]{color-scheme:dark;--bg:#0d0e10;--card:#15171a;--ink:#ede9e1;--mute:#a7abb3;--line:#26292e;--soft:#1e2024;--acc:#ff4d1a;--warn:#ff8a5b;--ok:#3ddc84;--band:#0d0e10;--bandInk:#ede9e1;--disp:'Big Shoulders Display','Oswald','Bebas Neue',Impact,'Arial Narrow Bold','Arial Narrow',sans-serif}
body{background:var(--bg);color:var(--ink);font-family:Inter,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}
header{background:#111215;border-bottom-color:var(--line)}
.brand h1{font:900 32px/1 var(--disp);letter-spacing:.04em;text-transform:uppercase}
.brand small{color:var(--mute)}
.tabs{background:#1a1c20}.tabs button{color:var(--mute)}
.tabs button[aria-selected=true]{background:var(--ink);color:var(--bg);box-shadow:none}
.btn{background:#17191c;border-color:#34373d;color:var(--ink)}
.btn.pri,.sbtns .btn.pri,.tag .btn.pri{background:var(--acc);border-color:var(--acc);color:#0d0e10;font-weight:800}
.btn.ghost{background:none}
.scale{background:radial-gradient(120% 140% at 0% 0%,#1b1d22 0%,#0d0e10 62%);border-bottom:1px solid var(--line)}
.scaleIn{padding-block:clamp(24px,4vw,44px)}
.read b{font:900 clamp(64px,9vw,150px)/.82 var(--disp);letter-spacing:-.01em;font-stretch:condensed}
.read span{font:800 clamp(30px,5vw,64px)/1 var(--disp);opacity:.6}
.dot.on{background:var(--ok);box-shadow:0 0 12px var(--ok)}
.sbtns .btn,.tag .btn{background:#17191c;border-color:#34373d;color:var(--ink)}
.tag{background:#15171a;border-color:#2a2d32;border-radius:20px;padding:20px}
.tag h2{font:800 clamp(26px,3vw,38px)/1 var(--disp)}
.msg{color:#ffb08f}
.kpis{background:var(--line);border-bottom-color:var(--line)}
.kpi{background:var(--bg)}
.kpi b{font:800 clamp(28px,4vw,44px)/1 var(--disp)}
.kpi.alert b{color:var(--acc)}
.chip{background:transparent;border-color:#2a2d32;color:#c9c5bd;font-weight:600}
.chip[aria-pressed=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.bar input[type=search],.bar select,input.f,select.f,textarea.f,.in input{background:#15171a;border-color:#2a2d32;color:var(--ink)}
.spool{background:var(--card);border-color:#24262b;border-radius:18px;padding:16px}
.spool:hover{box-shadow:0 10px 28px #0008}
.spool .n{font:800 24px/1.05 var(--disp);margin:3px 0 6px}
.spool .w{font:900 32px/1 var(--disp)}
.spool .w{white-space:normal}
.spool .w small{display:block;margin-top:5px;font:500 13px Inter,system-ui,sans-serif}
.badge{background:#3a1a10;color:#ff8a5b}
.badge.nfc{background:#24262b;color:#c9c5bd}
.badge.inslot{background:#3a1a10;color:var(--acc)}
.badge.weigh{background:#2a1f4a;color:#c4b5fd}
.phead h2{font:900 clamp(34px,5vw,48px)/.9 var(--disp);text-transform:uppercase}
.printer,.panel,.emptyState{background:var(--card);border-color:#24262b;border-radius:18px}
.ptop h3{font:800 28px/1 var(--disp);text-transform:uppercase}
.panel h3{font:800 24px/1 var(--disp);text-transform:uppercase;margin-bottom:12px}
.slot{background:#0f1012;border-color:#24262b}
.slot .sw b{font:800 20px/1 var(--disp)}
.emptyState h2,.sheet h2{font:800 clamp(28px,3.5vw,36px)/1 var(--disp)}
.sheet{background:#15171a;border:1px solid #2a2d32}
.ov{background:#000c}
.x{background:#24262b;color:var(--ink)}
.facts div,.act form,.steps li{background:#1e2024}
.facts b{font:800 28px/1 var(--disp)}
.r .tr{background:#24262b}.r .tr i{background:var(--ink)}
.toast{background:var(--ink);color:var(--bg)}
.offline{background:var(--acc);color:#0d0e10;font-weight:700}
/* ===== Ende Filamentor-Design ===== */
@media(min-width:1200px){.kpis{grid-template-columns:repeat(6,minmax(0,1fr))}}
</style>
</head>
<body>
<div class="offline" id="offline">Gerät nicht erreichbar – versuche erneut …</div>
<header>
  <div class="wrap top">
    <div class="brand">
      <svg width="40" height="40" viewBox="0 0 44 44" aria-hidden="true"><circle cx="22" cy="22" r="18" fill="none" stroke="#24262b" stroke-width="7"/><circle cx="22" cy="22" r="18" fill="none" stroke="var(--acc)" stroke-width="7" stroke-dasharray="90 113" transform="rotate(-90 22 22)"/><circle cx="22" cy="22" r="7" fill="var(--ink)"/></svg>
      <div><h1>Filamentor</h1><small id="dev">Waage mit NFC</small></div>
    </div>
    <div class="tabs" role="tablist">
      <button role="tab" id="tabShelf" aria-selected="true">Lager</button>
      <button role="tab" id="tabStats" aria-selected="false">Übersicht</button>
    </div>
    <button class="btn icon" id="setBtn" aria-label="Einstellungen" title="Einstellungen">⚙</button>
    <button class="btn pri" id="addBtn">+ Spule</button>
  </div>
</header>

<section class="scale" aria-label="Waage">
  <div class="wrap scaleIn">
    <div>
      <div class="read"><b id="wVal">– g</b><span id="wSub"></span></div>
      <div class="stab"><i class="dot" id="wDot"></i><span id="wStab">Warte auf Waage …</span></div>
      <div class="sbtns">
        <button class="btn" id="tareBtn">Tara</button>
        <button class="btn" id="calBtn">Kalibrieren</button>
        <button class="btn pri" id="bookBtn" disabled>Jetzt buchen</button>
        <label><input type="checkbox" id="autoChk"> Automatisch buchen</label>
      </div>
    </div>
    <div>
      <div class="tag" id="tagBox"></div>
      <div class="msg" id="msg" role="status"></div>
    </div>
  </div>
</section>
<div class="kpis" id="kpis"></div>

<main class="wrap">
  <section id="vShelf">
    <div class="bar">
      <input type="search" id="q" placeholder="Suchen: Hersteller, Farbe, Ort, NFC …" aria-label="Suchen">
      <select id="fLoc" aria-label="Lagerort"></select>
      <select id="sort" aria-label="Sortierung">
        <option value="rest">Restmenge ↑</option><option value="restd">Restmenge ↓</option>
        <option value="upd">Zuletzt geändert</option><option value="brand">Hersteller</option><option value="mat">Material</option>
      </select>
      <label class="tog"><input type="checkbox" id="hideEmpty" checked> Leere ausblenden</label>
    </div>
    <div class="chips" id="matChips"></div>
    <div class="shelf" id="shelf"></div>
  </section>

  <section id="vStats" hidden>
    <div class="stats">
      <div class="panel"><h3>Bestand nach Material</h3><div class="rows" id="byMat"></div></div>
      <div class="panel"><h3>Bestand nach Lagerort</h3><div class="rows" id="byLoc"></div></div>
      <div class="panel"><h3>Fast leer (unter 15 %)</h3><div class="rows" id="low"></div></div>
      <div class="panel"><h3>Verbrauch letzte 30 Tage</h3><div class="rows" id="use30"></div></div>
      <div class="panel" style="grid-column:1/-1">
        <h3>Datensicherung</h3>
        <p class="note">Export als JSON-Datei. Beim Import werden Spulen mit gleicher ID überschrieben. Exporte aus der Claude-App „Filamentor“ lassen sich hier direkt einlesen.</p>
        <div class="btns" style="margin:10px 0">
          <a class="btn" href="/api/export" download="filamentor.json">Export herunterladen</a>
          <label class="btn">Datei importieren<input type="file" id="impFile" accept=".json,application/json" hidden></label>
        </div>
        <textarea class="f" id="io" aria-label="JSON zum Importieren" placeholder="… oder JSON hier einfügen"></textarea>
        <div class="btns" style="margin-top:10px"><button class="btn" id="impBtn">Text importieren</button></div>
      </div>
    </div>
  </section>
</main>

<div class="ov" id="ov"><div class="sheet" id="sheet" role="dialog" aria-modal="true"></div></div>
<div class="toast" id="toast"><span id="toastT"></span><button id="toastU" hidden>Rückgängig</button></div>
<datalist id="dlBrand"></datalist><datalist id="dlLoc"></datalist>

<script>
{
const MATS={PLA:1.24,'PLA+':1.24,PETG:1.27,ABS:1.04,ASA:1.07,TPU:1.21,PA:1.14,PC:1.20,PVA:1.23,HIPS:1.04,Andere:1.24};
const $=s=>document.querySelector(s);
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=(v,d=0)=>{const n=parseFloat(String(v??'').replace(',','.'));return isFinite(n)?n:d};
const fmt=(n,d=0)=>Number(n).toLocaleString('de-DE',{maximumFractionDigits:d,minimumFractionDigits:d});
const hexOk=h=>/^#[0-9a-f]{6}$/i.test(h)?h:'#888888';
const uid=()=>Date.now().toString(36)+Math.random().toString(36).slice(2,7);
const pct=s=>s.net>0?Math.max(0,Math.min(1,s.remaining/s.net)):0;
const metres=s=>{const d=MATS[s.material]||1.24,r=num(s.diameter,1.75)/20;return s.remaining/d/(Math.PI*r*r)/100};
const nameOf=s=>`${s.brand||''} ${s.material||''} ${s.colorName||''}`.trim();

let spools=[],filterMat='',undoFn=null,toastTm,rev=-1,st={},curId=null,sheetMode='',tagKey='';

async function api(p,body){
  const r=await fetch(p,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const t=await r.text();let j={};try{j=t?JSON.parse(t):{}}catch(e){j={error:t}}
  if(!r.ok)throw new Error(j.error||j.msg||('HTTP '+r.status));return j;
}
async function load(){try{spools=await api('/api/spools');render();if(sheetMode==='detail'&&curId)openDetail(curId)}catch(e){}}
async function save(s){
  s.updated=Date.now();
  try{const r=await api('/api/spools',s);const i=spools.findIndex(x=>x.id===r.id);if(i<0)spools.push(r);else spools[i]=r;render();return r}
  catch(e){toast('Speichern fehlgeschlagen: '+e.message);throw e}
}
async function remove(id){await api('/api/spools/delete',{id});spools=spools.filter(x=>x.id!==id);render()}

/* ---------- Waage-Live ---------- */
async function poll(){
  try{
    st=await api('/api/scale');$('#offline').classList.remove('on');
    if(st.rev!==rev){rev=st.rev;await load()}
    renderScale();
  }catch(e){$('#offline').classList.add('on')}
  setTimeout(poll,700);
}
function renderScale(){
  $('#wVal').textContent=st.cal?fmt(st.w,1)+' g':'nicht kalibriert';
  $('#wSub').textContent='';
  $('#wDot').classList.toggle('on',!!st.stable);
  $('#wStab').textContent=!st.cal?'Bitte einmal kalibrieren':st.stable?'Stabil':'Messung läuft …';
  if(document.activeElement!==$('#autoChk'))$('#autoChk').checked=!!st.auto;
  const s=spools.find(x=>x.id===st.spool);
  $('#bookBtn').disabled=!(s&&st.cal&&st.w>30);
  $('#msg').textContent=st.msg||'';
  const key=[st.uid,st.spool,st.pending,st.nfc,s?s.remaining:'',st.booked].join('|');
  if(key!==tagKey){tagKey=key;renderTag(s)}
  const live=$('#tagLive');if(live&&s)live.textContent=st.cal&&st.w>30?`Auf der Waage: ${fmt(Math.max(0,st.w-num(s.tare)))} g Filament`:'Spule auf die Waage legen';
  document.querySelectorAll('.spool').forEach(b=>b.classList.toggle('onscale',b.dataset.id===st.spool));
}
function renderTag(s){
  const box=$('#tagBox');
  if(!st.nfc){box.innerHTML='<div><div class="k">NFC</div><h2>Kein NFC-Leser gefunden</h2><div class="k">Verkabelung und I2C-Modus des PN532 prüfen, dann neu starten.</div></div>';return}
  if(st.pending){const p=spools.find(x=>x.id===st.pending);box.innerHTML=`<div><div class="k">Tag beschreiben</div><h2>Jetzt Tag auflegen</h2><div class="k">${esc(p?nameOf(p):'')}</div><div class="row"><button class="btn" data-t="cancel">Abbrechen</button></div></div>`;return}
  if(!st.uid){box.innerHTML='<div><div class="k">NFC</div><h2>Kein Tag erkannt</h2><div class="k">Spule mit dem NFC-Tag kurz ans NFC-Feld rechts vorne halten, dann auflegen. Bekannte Spulen werden automatisch gebucht, sobald das Gewicht stabil ist.</div></div>';return}
  if(s){box.innerHTML=`${ring(s,88)}<div><div class="k">Tag ${esc(st.uid)}${st.booked?' · gebucht':''}</div><h2>${esc(nameOf(s))}</h2><div class="big">Gespeichert: ${fmt(s.remaining)} g</div><div class="k" id="tagLive"></div><div class="row"><button class="btn" data-t="open">Details</button></div></div>`;return}
  box.innerHTML=`<div style="flex:1"><div class="k">Unbekannter Tag ${esc(st.uid)}${st.payload?' · ID '+esc(st.payload):''}</div><h2>Welche Spule ist das?</h2>
   <div class="row"><select class="f" id="assignSel" style="max-width:280px">${spools.filter(x=>x.remaining>0).sort((a,b)=>nameOf(a).localeCompare(nameOf(b))).map(x=>`<option value="${esc(x.id)}">${esc(nameOf(x))}${x.nfc?' (hat Tag)':''}</option>`).join('')||'<option value="">Noch keine Spulen</option>'}</select>
   <button class="btn" data-t="assign">Zuweisen</button><button class="btn pri" data-t="new">Neue Spule</button></div></div>`;
}
$('#tagBox').addEventListener('click',async e=>{
  const b=e.target.closest('[data-t]');if(!b)return;
  try{
    if(b.dataset.t==='cancel')await api('/api/nfc/cancel',{});
    if(b.dataset.t==='open')openDetail(st.spool);
    if(b.dataset.t==='assign'){const id=$('#assignSel').value;if(!id)return;await api('/api/nfc/assign',{id});toast('Tag zugewiesen');}
    if(b.dataset.t==='new'){const s=blank();s.nfc=st.uid;openForm(s,true,true)}
    tagKey='';
  }catch(err){toast(err.message)}
});
$('#tareBtn').addEventListener('click',async()=>{$('#tareBtn').disabled=true;try{await api('/api/tare',{});toast('Tara gesetzt')}catch(e){toast(e.message)}$('#tareBtn').disabled=false});
$('#bookBtn').addEventListener('click',async()=>{try{const r=await api('/api/book',{id:st.spool});toast(r.msg)}catch(e){toast(e.message)}});
$('#autoChk').addEventListener('change',async e=>{try{await api('/api/settings',{autoBook:e.target.checked})}catch(err){toast(err.message)}});
$('#calBtn').addEventListener('click',()=>{sheetMode='cal';openOv(`<div class="shHead"><h2>Waage kalibrieren</h2><button class="x" data-a="close" aria-label="Schließen">×</button></div>
  <ol class="steps"><li><b>1. Waage leeren</b><br><span class="note">Nichts auf der Waage, dann Tara drücken.</span><div class="btns" style="margin-top:8px"><button class="btn" data-a="tare">Tara</button></div></li>
  <li><b>2. Referenzgewicht auflegen</b><br><span class="note">Etwas mit genau bekanntem Gewicht, z. B. eine volle 1-kg-Packung Zucker oder ein Prüfgewicht. Mindestens 100 g für gute Genauigkeit.</span>
  <form id="fCal" class="in" style="margin-top:8px"><input id="calG" inputmode="decimal" placeholder="Gewicht in g" required><button class="btn pri">Kalibrieren</button></form></li>
  <li><b>3. Prüfen</b><br><span class="note">Gewicht abnehmen und erneut auflegen – die Anzeige oben sollte nun stimmen.</span></li></ol>`)});
$('#setBtn').addEventListener('click',async()=>{
  let s={};try{s=await api('/api/settings')}catch(e){return toast(e.message)}
  sheetMode='set';openOv(`<div class="shHead"><h2>Einstellungen</h2><button class="x" data-a="close" aria-label="Schließen">×</button></div>
  <form id="fSet"><div class="grid2">
   <label class="full" style="flex-direction:row;align-items:center;gap:8px"><input type="checkbox" name="autoBook" ${s.autoBook?'checked':''}> Automatisch buchen, wenn bekannte Spule stabil auf der Waage liegt</label>
   <label>Mindeständerung zum Buchen (g)<input class="f" type="number" name="minDelta" min="0" max="100" value="${esc(s.minDelta)}"></label>
  </div><div class="btns" style="margin-bottom:22px"><button class="btn pri">Speichern</button></div></form>
  <h3>WLAN</h3><p class="note">Gerät verbindet sich nach dem Speichern neu. Findet es das WLAN nicht, startet es als Access Point „Filamentor“ (192.168.4.1).</p>
  <form id="fWifi"><div class="grid2"><label>Netzwerkname (SSID)<input class="f" name="ssid" value="${esc(s.ssid)}" autocomplete="off"></label><label>Passwort<input class="f" name="pass" type="password" autocomplete="new-password"></label></div>
  <div class="btns" style="margin-bottom:22px"><button class="btn">Speichern &amp; neu starten</button></div></form>
  <h3>Gerät</h3><dl class="meta"><dt>Adresse</dt><dd>${esc(s.ip)}${s.ap?' (Access Point)':''}</dd><dt>NFC-Leser</dt><dd>${s.nfc?'verbunden':'nicht gefunden'}</dd>
  <dt>Kalibrierung</dt><dd>${s.cal?'Faktor '+esc(fmt(s.factor,2)):'nicht kalibriert'}</dd><dt>Spulen</dt><dd>${esc(s.spools)}</dd>
  <dt>Speicher</dt><dd>${esc(fmt(s.fsUsed/1024))} von ${esc(fmt(s.fsTotal/1024))} KB · freier RAM ${esc(fmt(s.heap/1024))} KB</dd><dt>Firmware</dt><dd>${esc(s.version||'–')}</dd></dl>
  <h3>Firmware-Update</h3><p class="note">Neue Version als .bin-Datei einspielen (firmware.bin oder die Datei aus dem Webinstaller). Deine Spulen bleiben erhalten – vorher trotzdem kurz exportieren.</p>
  <form id="fFw"><div class="grid2"><label class="full">Firmware-Datei<input class="f" type="file" name="fw" accept=".bin" required></label></div>
  <div class="btns"><button class="btn" id="fwBtn">Installieren</button></div><p class="note" id="fwState" role="status"></p></form>`);
});
async function installFw(form){
  const f=form.fw.files[0];if(!f)return;const st=$('#fwState'),btn=$('#fwBtn');btn.disabled=true;st.textContent='Lade hoch … nicht ausschalten';
  const fd=new FormData();fd.append('fw',f,f.name);
  try{const r=await fetch('/api/update',{method:'POST',body:fd});const j=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(j.error||('HTTP '+r.status));
    st.textContent='Installiert – Gerät startet neu …';
    const t0=Date.now();const wait=async()=>{try{const s=await api('/api/settings');location.reload();return}catch(e){}if(Date.now()-t0<60000)setTimeout(wait,2000);else st.textContent='Neustart dauert ungewöhnlich lange – Seite später neu laden.'};setTimeout(wait,4000);
  }catch(e){st.textContent='Fehler: '+e.message;btn.disabled=false}
}

/* ---------- Regal ---------- */
function ring(s,size){
  const r=size*0.4,c=2*Math.PI*r,p=pct(s),h=hexOk(s.hex),sw=size*0.17,m=size/2;
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true">
  <circle cx="${m}" cy="${m}" r="${r}" fill="none" stroke="#8884" stroke-width="${sw}"/>
  <circle cx="${m}" cy="${m}" r="${r}" fill="none" stroke="${h}" stroke-width="${sw}" stroke-dasharray="${c*p} ${c}" transform="rotate(-90 ${m} ${m})" stroke-linecap="${p>0.02?'round':'butt'}"/>
  <circle cx="${m}" cy="${m}" r="${r+sw/2}" fill="none" stroke="#8887" stroke-width="1"/><circle cx="${m}" cy="${m}" r="${r-sw/2}" fill="none" stroke="#8885" stroke-width="1"/>
  <circle cx="${m}" cy="${m}" r="${size*0.13}" fill="var(--card)" stroke="#8886"/><circle cx="${m}" cy="${m}" r="${size*0.05}" fill="${h}"/></svg>`;
}
function visible(){
  const q=$('#q').value.trim().toLowerCase(),loc=$('#fLoc').value,he=$('#hideEmpty').checked;
  const l=spools.filter(s=>(!filterMat||s.material===filterMat)&&(!loc||s.location===loc)&&(!he||s.remaining>0)&&
    (!q||[s.brand,s.material,s.colorName,s.location,s.nfc,s.notes].join(' ').toLowerCase().includes(q)));
  const cmp={rest:(a,b)=>pct(a)-pct(b),restd:(a,b)=>pct(b)-pct(a),upd:(a,b)=>(b.updated||0)-(a.updated||0),
    brand:(a,b)=>(a.brand||'').localeCompare(b.brand||''),mat:(a,b)=>(a.material||'').localeCompare(b.material||'')}[$('#sort').value];
  return l.sort(cmp);
}
function render(){
  const act=spools.filter(s=>s.remaining>0),kg=act.reduce((a,s)=>a+s.remaining,0)/1000;
  const val=act.reduce((a,s)=>a+(s.net>0?num(s.price)*s.remaining/s.net:0),0),low=act.filter(s=>pct(s)<0.15).length;
  const all=spools.length,total=spools.reduce((a,s)=>a+num(s.price),0),noPrice=spools.filter(s=>!(num(s.price)>0)).length;
  $('#kpis').innerHTML=`<div class="kpi"><b>${all}</b><span>Spulen gesamt</span></div><div class="kpi"><b>${act.length}</b><span>Spulen mit Rest</span></div><div class="kpi"><b>${fmt(kg,2)} kg</b><span>auf Lager</span></div><div class="kpi"><b>${fmt(total,2)} €</b><span>Gesamtwert (Einkauf)${noPrice?` · ${noPrice} ohne Preis`:''}</span></div><div class="kpi"><b>${fmt(val,2)} €</b><span>Restwert</span></div><div class="kpi ${low?'alert':''}"><b>${low}</b><span>fast leer</span></div>`;
  const mats=[...new Set(spools.map(s=>s.material))].sort();
  $('#matChips').innerHTML=['',...mats].map(m=>`<button class="chip" data-m="${esc(m)}" aria-pressed="${filterMat===m}">${m?esc(m):'Alle'}</button>`).join('');
  const locs=[...new Set(spools.map(s=>s.location).filter(Boolean))].sort(),cur=$('#fLoc').value;
  $('#fLoc').innerHTML='<option value="">Alle Lagerorte</option>'+locs.map(l=>`<option ${l===cur?'selected':''}>${esc(l)}</option>`).join('');
  $('#dlLoc').innerHTML=locs.map(l=>`<option value="${esc(l)}">`).join('');
  $('#dlBrand').innerHTML=[...new Set(['Bambu Lab','Prusament','Polymaker','eSun','Sunlu','Elegoo','Extrudr','Das Filament','Recycling Fabrik',...spools.map(s=>s.brand)])].filter(Boolean).map(b=>`<option value="${esc(b)}">`).join('');
  const v=visible();
  $('#shelf').innerHTML=v.length?v.map(s=>`<button class="spool ${s.remaining<=0?'empty':''} ${s.id===st.spool?'onscale':''}" data-id="${esc(s.id)}">
    ${ring(s,76)}<div style="flex:1"><div class="t">${esc(s.brand)} · ${esc(s.material)} · ${esc(s.diameter)} mm</div>
    <div class="n">${esc(s.colorName||'Ohne Namen')}${pct(s)<0.15&&s.remaining>0?'<span class="badge">fast leer</span>':''}${s.nfc?'<span class="badge nfc">NFC</span>':''}</div>
    <div class="w">${fmt(s.remaining)} g <small>${fmt(pct(s)*100)} % · ${fmt(metres(s))} m</small></div>
    <div class="loc">${esc(s.location||'Kein Lagerort')}</div></div></button>`).join('')
   :spools.length?'<div class="emptyState"><h2>Nichts gefunden</h2><p>Kein Treffer für diese Filter.</p></div>'
   :'<div class="emptyState"><h2>Dein Regal ist leer</h2><p>Leg eine Spule mit NFC-Tag auf die Waage und tippe oben auf „Neue Spule“ – oder lege sie hier ohne Tag an.</p><button class="btn pri" data-a="add">+ Erste Spule</button></div>';
  if(!$('#vStats').hidden)renderStats();
  tagKey='';
}
function rows(el,data,unit,dec){
  const max=Math.max(1,...data.map(d=>d[1]));
  el.innerHTML=data.length?data.map(([k,v,c])=>`<div class="r"><span title="${esc(k)}">${esc(k)}</span><div class="tr"><i style="width:${v/max*100}%;${c?'background:'+hexOk(c):''}"></i></div><span>${fmt(v,dec)} ${unit}</span></div>`).join(''):'<p class="note">Noch keine Daten.</p>';
}
function group(key){const m={};spools.forEach(s=>{if(s.remaining>0){const k=s[key]||'—';m[k]=(m[k]||0)+s.remaining/1000}});return Object.entries(m).sort((a,b)=>b[1]-a[1])}
function renderStats(){
  rows($('#byMat'),group('material'),'kg',2);rows($('#byLoc'),group('location'),'kg',2);
  rows($('#low'),spools.filter(s=>s.remaining>0&&pct(s)<0.15).sort((a,b)=>pct(a)-pct(b)).map(s=>[`${s.brand} ${s.colorName}`,s.remaining,s.hex]),'g',0);
  const since=Date.now()-30*864e5,u={};
  spools.forEach(s=>(s.log||[]).forEach(e=>{if(e.t>=since&&e.d<0)u[s.material]=(u[s.material]||0)-e.d}));
  rows($('#use30'),Object.entries(u).sort((a,b)=>b[1]-a[1]),'g',0);
}

/* ---------- Dialoge ---------- */
function openOv(html){$('#sheet').innerHTML=html;$('#ov').classList.add('on');document.body.style.overflow='hidden'}
function closeOv(){$('#ov').classList.remove('on');document.body.style.overflow='';curId=null;sheetMode=''}
function logEntry(s,d,k){s.log=[...(s.log||[]),{t:Date.now(),d:Math.round(d),k}].slice(-15)}
const kinds={wiegen:'Gewogen',waage:'Waage',verbrauch:'Verbrauch',korrektur:'Korrektur',neu:'Angelegt'};
function openDetail(id){
  const s=spools.find(x=>x.id===id);if(!s)return closeOv();
  if(sheetMode==='detail'&&curId===id&&$('#sheet').contains(document.activeElement)&&document.activeElement.tagName==='INPUT')return;
  curId=id;sheetMode='detail';
  const log=[...(s.log||[])].sort((a,b)=>(b.t||0)-(a.t||0)).slice(0,8);
  openOv(`<div class="shHead">${ring(s,96)}<div><div class="sub">${esc(s.brand)} · ${esc(s.material)} · ${esc(s.diameter)} mm</div><h2>${esc(s.colorName||'Ohne Namen')}</h2><div class="sub">${esc(s.location||'Kein Lagerort')}</div></div><button class="x" data-a="close" aria-label="Schließen">×</button></div>
  <div class="facts"><div><b>${fmt(s.remaining)} g</b><span>Rest von ${fmt(s.net)} g</span></div><div><b>${fmt(metres(s))} m</b><span>Restlänge</span></div><div><b>${fmt(pct(s)*100)} %</b><span>Füllstand</span></div></div>
  <div class="btns" style="margin-bottom:14px"><button class="btn pri" data-a="scalebook">Gewicht von Waage buchen</button><button class="btn" data-a="assign">Aufgelegten Tag zuweisen</button><button class="btn" data-a="write">Auf NFC-Tag schreiben</button></div>
  <div class="act">
    <form id="fWeigh"><label for="gross">Manuell gewogen</label><div class="in"><input id="gross" inputmode="decimal" placeholder="Brutto g" required><button class="btn">OK</button></div><span class="hint">Abzüglich Leerspule ${fmt(s.tare)} g</span></form>
    <form id="fUse"><label for="used">Verbrauch buchen</label><div class="in"><input id="used" inputmode="decimal" placeholder="g aus Slicer" required><button class="btn">−</button></div><span class="hint">Druckauftrag abziehen</span></form>
  </div>
  <dl class="meta">${s.temp?`<dt>Drucktemperatur</dt><dd>${esc(s.temp)}</dd>`:''}
   ${s.price?`<dt>Preis</dt><dd>${fmt(num(s.price),2)} € · ${fmt(s.net>0?num(s.price)/s.net*1000:0,2)} €/kg</dd>`:''}
   ${s.bought?`<dt>Gekauft</dt><dd>${esc(new Date(s.bought).toLocaleDateString('de-DE'))}</dd>`:''}
   <dt>NFC-Tag</dt><dd>${esc(s.nfc||'keiner')}</dd>${s.notes?`<dt>Notizen</dt><dd>${esc(s.notes)}</dd>`:''}<dt>Farbcode</dt><dd>${esc(hexOk(s.hex).toUpperCase())}</dd></dl>
  ${log.length?`<h3>Verlauf</h3><ul class="log">${log.map(e=>`<li><span>${esc(kinds[e.k]||e.k)} · ${e.t?esc(new Date(e.t).toLocaleString('de-DE',{dateStyle:'short',timeStyle:'short'})):'ohne Zeit'}</span><span>${e.d>0?'+':''}${fmt(e.d)} g</span></li>`).join('')}</ul>`:''}
  <div class="btns"><button class="btn" data-a="edit">Bearbeiten</button><button class="btn" data-a="dup">Duplizieren</button><button class="btn ghost danger" data-a="del">Löschen</button></div>`);
}
function openForm(s,isNew,fromScale){
  sheetMode='form';curId=s.id;
  const f=(k,l,t='text',x='')=>`<label>${l}<input class="f" name="${k}" type="${t}" value="${esc(s[k]??'')}" ${x}></label>`;
  openOv(`<div class="shHead"><h2>${isNew?'Neue Spule':'Spule bearbeiten'}</h2><button class="x" data-a="${isNew?'close':'back'}" aria-label="Schließen">×</button></div>
  <form id="fEdit"><div class="grid2">
    ${f('brand','Hersteller','text','list="dlBrand" required')}
    <label>Material<select class="f" name="material">${Object.keys(MATS).map(m=>`<option ${m===s.material?'selected':''}>${m}</option>`).join('')}</select></label>
    ${f('colorName','Farbname','text','placeholder="z. B. Galaxy Black"')}
    <label>Farbe<input class="f" type="color" name="hex" value="${esc(hexOk(s.hex))}"></label>
    <label>Durchmesser<select class="f" name="diameter">${['1.75','2.85'].map(d=>`<option value="${d}" ${String(s.diameter)===d?'selected':''}>${d} mm</option>`).join('')}</select></label>
    ${f('net','Nettogewicht (g)','number','min="1" step="1" required')}
    ${f('tare','Leerspule (g)','number','min="0" step="1"')}
    ${fromScale?'<label>Restgewicht<span class="note" style="font-weight:400;padding-top:10px">wird von der Waage übernommen</span></label>':f('remaining','Restgewicht (g)','number','min="0" step="1"')}
    ${f('location','Lagerort','text','list="dlLoc" placeholder="z. B. AMS Slot 2, Trockenbox A"')}
    ${f('temp','Drucktemperatur','text','placeholder="z. B. 200–220 °C"')}
    ${f('price','Preis (€)','number','min="0" step="0.01"')}
    ${f('bought','Kaufdatum','date')}
    ${f('nfc','NFC-Tag-UID','text','placeholder="wird beim Zuweisen gesetzt"')}
    <label class="full">Notizen<textarea class="f" name="notes" style="min-height:70px;font:inherit">${esc(s.notes||'')}</textarea></label>
  </div><div class="btns"><button class="btn pri">${isNew?'Anlegen':'Speichern'}</button><button type="button" class="btn ghost" data-a="${isNew?'close':'back'}">Abbrechen</button></div></form>`);
  $('#fEdit').dataset.isNew=isNew?'1':'';$('#fEdit').dataset.fromScale=fromScale?'1':'';
}
const blank=()=>({id:uid(),brand:'',material:'PLA',colorName:'',hex:'#3a7bd5',diameter:'1.75',net:1000,tare:200,remaining:1000,location:'',temp:'',price:'',bought:new Date().toISOString().slice(0,10),nfc:'',notes:'',log:[]});

function toast(t,undo){$('#toastT').textContent=t;undoFn=undo||null;$('#toastU').hidden=!undo;$('#toast').classList.add('on');clearTimeout(toastTm);toastTm=setTimeout(()=>{$('#toast').classList.remove('on');undoFn=null},5000)}
$('#toastU').addEventListener('click',()=>{if(undoFn)undoFn();undoFn=null;$('#toast').classList.remove('on')});

/* ---------- Ereignisse ---------- */
$('#addBtn').addEventListener('click',()=>openForm(blank(),true,false));
['#q','#fLoc','#sort','#hideEmpty'].forEach(s=>$(s).addEventListener('input',render));
$('#matChips').addEventListener('click',e=>{const b=e.target.closest('.chip');if(b){filterMat=b.dataset.m;render()}});
$('#shelf').addEventListener('click',e=>{const b=e.target.closest('.spool');if(b)return openDetail(b.dataset.id);if(e.target.closest('[data-a=add]'))openForm(blank(),true,false)});
function tab(stats){$('#tabShelf').setAttribute('aria-selected',!stats);$('#tabStats').setAttribute('aria-selected',stats);$('#vShelf').hidden=stats;$('#vStats').hidden=!stats;if(stats)renderStats()}
$('#tabShelf').addEventListener('click',()=>tab(false));$('#tabStats').addEventListener('click',()=>tab(true));
$('#ov').addEventListener('click',e=>{if(e.target===$('#ov'))closeOv()});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&$('#ov').classList.contains('on'))closeOv()});
$('#sheet').addEventListener('click',async e=>{
  const a=e.target.closest('[data-a]');if(!a||a.tagName==='FORM')return;const s=spools.find(x=>x.id===curId);
  try{switch(a.dataset.a){
    case 'close':closeOv();break;
    case 'back':openDetail(curId);break;
    case 'tare':await api('/api/tare',{});toast('Tara gesetzt');break;
    case 'edit':openForm({...s},false,false);break;
    case 'dup':{const c={...JSON.parse(JSON.stringify(s)),id:uid(),remaining:s.net,nfc:'',log:[]};logEntry(c,c.net,'neu');await save(c);openDetail(c.id);toast('Neue volle Spule angelegt');break}
    case 'scalebook':{const r=await api('/api/book',{id:s.id});toast(r.msg);break}
    case 'assign':await api('/api/nfc/assign',{id:s.id});toast('Tag zugewiesen');break;
    case 'write':await api('/api/nfc/write',{id:s.id});closeOv();toast('Tag jetzt auf den Leser legen …');break;
    case 'del':{const bak=JSON.parse(JSON.stringify(s));closeOv();await remove(s.id);toast('Spule gelöscht',()=>save(bak));break}
  }}catch(err){toast(err.message)}
});
$('#sheet').addEventListener('submit',async e=>{
  e.preventDefault();const s=spools.find(x=>x.id===curId);
  try{
  if(e.target.id==='fWeigh'){const g=num($('#gross').value,NaN);if(!isFinite(g))return;const nr=Math.max(0,Math.round(g-num(s.tare)));const c={...s};logEntry(c,nr-s.remaining,'wiegen');c.remaining=nr;await save(c);openDetail(c.id);toast(`Restgewicht: ${fmt(nr)} g`)}
  if(e.target.id==='fUse'){const g=num($('#used').value,NaN);if(!isFinite(g)||g<=0)return;const c={...s};const nr=Math.max(0,Math.round(s.remaining-g));logEntry(c,nr-s.remaining,'verbrauch');c.remaining=nr;await save(c);openDetail(c.id);toast(`${fmt(g)} g abgebucht`)}
  if(e.target.id==='fCal'){const g=num($('#calG').value,NaN);if(!isFinite(g))return;await api('/api/calibrate',{grams:g});toast('Kalibriert');closeOv()}
  if(e.target.id==='fFw'){installFw(e.target);return}
  if(e.target.id==='fSet'){const fd=new FormData(e.target);await api('/api/settings',{autoBook:fd.has('autoBook'),minDelta:Math.round(num(fd.get('minDelta'),2))});toast('Gespeichert');closeOv()}
  if(e.target.id==='fWifi'){const fd=Object.fromEntries(new FormData(e.target));if(!fd.ssid)return toast('SSID fehlt');await api('/api/wifi',fd);openOv('<h2>Gerät startet neu</h2><p class="note">Verbinde dein Handy/PC mit demselben WLAN und öffne http://filamentor.local – oder die neue IP-Adresse (siehe Display oder seriellen Monitor).</p>')}
  if(e.target.id==='fEdit'){
    const fd=Object.fromEntries(new FormData(e.target)),isNew=!!e.target.dataset.isNew,fromScale=!!e.target.dataset.fromScale;
    const base=isNew?blank():{...s};
    const o={...base,...fd,id:base.id,net:num(fd.net,1000),tare:num(fd.tare,0),hex:hexOk(fd.hex),nfc:(fd.nfc||'').trim().toUpperCase()};
    o.remaining=Math.max(0,num(fd.remaining,fromScale?o.net:base.remaining));
    if(isNew){logEntry(o,o.remaining,'neu');const r=await save(o);closeOv();
      if(fromScale&&st.cal&&st.w>30){try{const b=await api('/api/book',{id:r.id});toast(b.msg)}catch(err){toast('Angelegt – Buchen: '+err.message)}}else toast('Spule angelegt')}
    else{if(o.remaining!==s.remaining)logEntry(o,o.remaining-s.remaining,'korrektur');await save(o);openDetail(o.id);toast('Gespeichert')}
  }}catch(err){toast(err.message)}
});
async function importText(t){
  let arr;try{arr=JSON.parse(t)}catch(e){return toast('Kein gültiges JSON')}
  if(!Array.isArray(arr))return toast('Erwartet wird eine Liste von Spulen');
  arr=arr.filter(x=>x&&typeof x==='object').map(x=>({...x,log:Array.isArray(x.log)?[...x.log].sort((a,b)=>(a.t||0)-(b.t||0)).slice(-15):[]}));
  try{const r=await api('/api/import',arr);toast(r.imported+' Spulen importiert');await load()}catch(e){toast(e.message)}
}
$('#impBtn').addEventListener('click',()=>importText($('#io').value));
$('#impFile').addEventListener('change',async e=>{const f=e.target.files[0];if(f)importText(await f.text());e.target.value=''});
render();load();poll();
}
</script>
</body>
</html>
)FILAMENTOR_HTML";
