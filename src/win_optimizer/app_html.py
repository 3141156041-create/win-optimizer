# Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create)
# SPDX-License-Identifier: MIT · Watermark: MUSE-WM-cb91820c-7c8cf299
"""Clean minimal window HTML (white, light-grey sidebar, capsules)."""

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Windows深度优化</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,"Segoe UI","Microsoft YaHei",sans-serif;background:#fff;color:#1d1d1f}
.wrap{display:flex;min-height:100vh}
.side{width:210px;background:#f5f5f7;border-right:1px solid #e5e5e7;padding:22px 14px;flex:none}
.logo{display:flex;gap:10px;align-items:center;padding:0 8px 18px}
.logo img{width:38px;height:38px;border-radius:10px}
.logo b{font-size:14px;display:block;white-space:nowrap}.logo span{font-size:11px;color:#86868b}
.nav button{display:block;width:100%;text-align:left;border:0;background:none;padding:9px 12px;border-radius:9px;font-size:14px;cursor:pointer;color:#1d1d1f}
.nav button.on{background:#e8e8ed;font-weight:600}
.side select{margin:16px 4px 0;width:calc(100% - 8px);padding:7px;border:1px solid #d2d2d7;border-radius:9px;background:#fff}
.main{flex:1;padding:30px 36px;max-width:920px}
h1{font-size:26px;margin:0 0 6px}.sub{color:#86868b;font-size:14px;margin-bottom:22px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin-bottom:20px}
.card{border:1px solid #e5e5e7;border-radius:14px;padding:18px}
.card .num{font-size:32px;font-weight:700}.card .lab{color:#86868b;font-size:13px;margin-top:4px}
.btn{border:0;background:#0071e3;color:#fff;padding:9px 20px;border-radius:999px;font-size:14px;cursor:pointer}
.btn.grey{background:#e8e8ed;color:#1d1d1f}.btn.red{background:#d70015}
.btn:disabled{opacity:.5}
.row{display:flex;justify-content:space-between;align-items:center;gap:14px;padding:13px 2px;border-bottom:1px solid #f0f0f2}
.row b{font-size:14px}.row small{color:#86868b;display:block;margin-top:2px;font-size:12px}
.pill{font-size:11px;padding:3px 9px;border-radius:999px;background:#f5f5f7;color:#6e6e73;white-space:nowrap}
.pill.high{background:#ffe5e5;color:#d70015}.pill.medium{background:#fff3d6;color:#9a6a00}
input[type=text]{width:100%;padding:11px 14px;border:1px solid #d2d2d7;border-radius:11px;font-size:14px;margin-bottom:12px}
.note{background:#f5f5f7;border-radius:12px;padding:13px 16px;font-size:13px;color:#424245;margin:16px 0;line-height:1.6}
pre{background:#f5f5f7;border-radius:12px;padding:14px;font-size:12px;overflow:auto;white-space:pre-wrap}
label.chk{display:flex;gap:8px;align-items:center;font-size:13px;margin:10px 0}
.hidden{display:none}
@media(prefers-color-scheme:dark){body{background:#1c1c1e;color:#f5f5f7}.side{background:#2c2c2e;border-color:#3a3a3c}
.nav button{color:#f5f5f7}.nav button.on{background:#3a3a3c}.card{border-color:#3a3a3c}
.row{border-color:#2c2c2e}.note,pre{background:#2c2c2e;color:#d1d1d6}
input[type=text]{background:#2c2c2e;border-color:#48484a;color:#f5f5f7}
.btn.grey{background:#3a3a3c;color:#f5f5f7}.side select{background:#2c2c2e;color:#f5f5f7;border-color:#48484a}}
[dir=rtl] .side{border-right:0;border-left:1px solid #e5e5e7}
[dir=rtl] .nav button{text-align:right}
</style></head><body><div class="wrap">
<aside class="side"><div class="logo"><img src="data:image/svg+xml;utf8,__ICON_URI__" alt="">
<div><b id="t-title"></b><span id="t-subname">Windows Deep Optimizer</span></div></div>
<nav class="nav" id="nav"></nav>
<select id="lang"></select></aside>
<main class="main"><h1 id="h1"></h1><div class="sub" id="sub"></div>
<div id="page"></div><div class="note" id="note"></div><pre id="out" class="hidden"></pre>
</main></div>
<script>
const UI=__UI_JSON__;let lang=localStorage.getItem("wo-lang")||"zh-CN";
if(!UI[lang])lang="zh-CN";let page=(location.hash||"#overview").slice(1),data={};
if(!["overview","apps","force","cleanup","startup","backup"].includes(page))page="overview";
const $=id=>document.getElementById(id),t=k=>UI[lang][k]||k;
const PAGES=["overview","apps","force","cleanup","startup","backup"];
async function api(path,body){const r=await fetch(path,{method:body?"POST":"GET",
headers:{"Content-Type":"application/json"},body:body?JSON.stringify(body):undefined});
return r.json()}
function show(o){$("out").classList.remove("hidden");
$("out").textContent=typeof o==="string"?o:JSON.stringify(o,null,1)}
function esc(s){return String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]))}
function renderNav(){$("nav").innerHTML=PAGES.map(p=>
`<button class="${p===page?"on":""}" onclick="go('${p}')">${t(p)}</button>`).join("");
$("t-title").textContent=t("title");document.title=t("title");
$("t-subname").textContent=lang==="zh-CN"?"Windows Deep Optimizer":"Windows深度优化";
$("h1").textContent=t(page);
$("sub").textContent=t("subtitle");
document.documentElement.lang=lang;
document.documentElement.dir=lang==="ar"?"rtl":"ltr"}
async function go(p){page=p;renderNav();$("out").classList.add("hidden");
$("page").innerHTML="<p>"+t("running")+"</p>";
if(p==="overview"){data.health=await api("/api/health");renderOverview()}
else if(p==="apps"){data.apps=await api("/api/apps");renderApps()}
else if(p==="force")renderForce();
else if(p==="cleanup"){[data.clean,data.opts]=await Promise.all(
[api("/api/cleanup"),api("/api/optimizations")]);renderCleanup()}
else if(p==="startup"){data.startup=await api("/api/startup");renderStartup()}
else renderBackup();
$("note").textContent=(data.health&&data.health.demo?t("demo_note")+" · ":"")
+t("restore_tip")+" · "+t("admin_note")}
function renderOverview(){const h=data.health;
$("page").innerHTML=`<div class="cards">
<div class="card"><div class="num">${h.score}</div><div class="lab">${t("score")}</div></div>
<div class="card"><div class="num">${h.risky_apps}</div><div class="lab">${t("risky")}</div></div>
<div class="card"><div class="num">${h.cleanup_mb} MB</div><div class="lab">${t("junk")}</div></div>
<div class="card"><div class="num">${h.startup_suggest}</div><div class="lab">${t("suggest_off")}</div></div></div>
<button class="btn" onclick="rescan()">${t("scan")}</button>
<button class="btn grey" onclick="restorePoint()">${t("create_restore")}</button>
<button class="btn grey" onclick="checkUpdate()">${t("update")}</button>`}
async function rescan(){$("page").innerHTML="<p>"+t("running")+"</p>";
data.health=await api("/api/health",{refresh:true});renderOverview()}
async function restorePoint(){show(await api("/api/restore-point",{confirm:true}))}
async function checkUpdate(){show(await api("/api/update"))}
function renderApps(){const a=data.apps;
$("page").innerHTML=(a.note?`<div class="note">${esc(a.note)}</div>`:"")+
a.apps.map((x,i)=>`<div class="row"><div><b>${esc(x.name)}</b>
<small>${esc(x.publisher||"—")} ${x.size_mb?"· "+x.size_mb+" MB":""} ${esc((x.reasons||[]).join("、"))}</small></div>
<span class="pill ${x.level}">${x.level==="ok"?"OK":t("level_"+x.level)} ${x.score}</span>
<button class="btn ${x.level==="high"?"red":"grey"}" onclick="uninstall(${i})">${t("uninstall")}</button></div>`).join("")}
async function uninstall(i){const app=data.apps.apps[i];
if(!confirm(t("confirm_uninstall")+"\n"+app.name))return;
show(await api("/api/uninstall",{app:app,confirm:true,create_restore:true}))}
function renderForce(){$("page").innerHTML=
`<input type="text" id="fpath" placeholder="${t("path_ph")}">
<button class="btn grey" onclick="plan()">${t("plan")}</button>
<label class="chk"><input type="checkbox" id="closeLock"> ${t("close_locking")}</label>
<label class="chk"><input type="checkbox" id="rebootDel" checked> ${t("reboot_delete")}</label>
<input type="text" id="fword" placeholder="${t("confirm_word")}">
<button class="btn red" onclick="forceDel()">${t("do_delete")}</button>`}
async function plan(){show(await api("/api/force-plan",{path:$("fpath").value}))}
async function forceDel(){show(await api("/api/force-delete",
{path:$("fpath").value,confirm_word:$("fword").value,
close_locking:$("closeLock").checked,schedule_reboot:$("rebootDel").checked}))}
function renderCleanup(){const c=data.clean;
$("page").innerHTML=c.items.map(x=>`<div class="row"><div>
<label class="chk"><input type="checkbox" class="ck" value="${x.key}" ${x.size_mb>0?"checked":""}>
<b>${esc(x.label)}</b></label><small>${x.files} files</small></div>
<span class="pill">${x.size_mb} MB</span></div>`).join("")+
`<p><button class="btn" onclick="cleanNow()">${t("clean_now")}</button></p><h3>${t("cleanup")}</h3>`+
data.opts.items.map(o=>`<div class="row"><div><b>${esc(o[1])}</b><small>${esc(o[2])}</small></div>
<button class="btn grey" onclick="optimize('${o[0]}')">${t("apply")}</button></div>`).join("")}
async function cleanNow(){const keys=[...document.querySelectorAll(".ck:checked")].map(x=>x.value);
if(!confirm(t("clean_now")+"?"))return;
show(await api("/api/cleanup",{keys:keys,confirm:true}));go("cleanup")}
async function optimize(k){if(!confirm(t("apply")+"?"))return;
show(await api("/api/optimize",{key:k,confirm:true}))}
function renderStartup(){$("page").innerHTML=data.startup.items.map(x=>
`<div class="row"><div><b>${esc(x.name)}</b><small>${esc(x.source)} · ${esc(x.command)}</small></div>
${x.suggest?`<span class="pill medium">${t("suggest_off")}</span>`:""}
<button class="btn grey" onclick="disableStartup('${esc(x.name)}')">${t("disable")}</button></div>`).join("")}
async function disableStartup(name){if(!confirm(t("disable")+" "+name+"?"))return;
show(await api("/api/startup/disable",{name:name,confirm:true}));go("startup")}
function renderBackup(){$("page").innerHTML=
`<button class="btn grey" onclick="restorePoint()">${t("create_restore")}</button>
<button class="btn" onclick="restoreAll()">${t("restore_all")}</button>`}
async function restoreAll(){show(await api("/api/restore-backups",{confirm:true}))}
const sel=$("lang");sel.innerHTML=Object.keys(UI).map(l=>
`<option value="${l}" ${l===lang?"selected":""}>${l}</option>`).join("");
sel.onchange=()=>{lang=sel.value;localStorage.setItem("wo-lang",lang);go(page)};
go(page);
setInterval(()=>fetch("/api/ping").catch(()=>{}),4000);
</script></body></html>
"""
