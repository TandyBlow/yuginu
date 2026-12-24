HTML = r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Yuginu R23 卡片角色与构筑适配工具</title>
<style>
:root{--bg:#f7f8fa;--fg:#1c2430;--mut:#5c6b7a;--card:#fff;--line:#d9e0e8;--acc:#2457c5;--ok:#1b7f4b;--warn:#a35b00;--bad:#a12b2b}
@media(prefers-color-scheme:dark){:root{--bg:#141a22;--fg:#e8edf3;--mut:#9fb0c0;--card:#1c2531;--line:#334253;--acc:#7aa7ff;--ok:#57c98b;--warn:#e1a148;--bad:#ef7777}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.55 system-ui,"Microsoft YaHei",sans-serif}
header{padding:12px 16px;border-bottom:1px solid var(--line);display:flex;gap:8px;flex-wrap:wrap;align-items:center;background:var(--card)}
h1{font-size:17px;margin:0 12px 0 0}button,select,input{font:inherit;color:inherit;background:var(--card);border:1px solid var(--line);border-radius:6px;padding:4px 8px}
button{cursor:pointer}button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
nav{display:flex;gap:6px;padding:8px 16px;flex-wrap:wrap;border-bottom:1px solid var(--line)}
main{padding:12px 16px;max-width:1280px;margin:auto}section{display:none}section.on{display:block}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:8px 0}
table{border-collapse:collapse;width:100%;font-size:12.5px}td,th{border:1px solid var(--line);padding:4px 6px;vertical-align:top;text-align:left}
th{background:var(--bg)}.mut{color:var(--mut)}.ok{color:var(--ok)}.warn{color:var(--warn)}.bad{color:var(--bad)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px}.pill{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:1px 7px;margin:2px;font-size:12px}
.matrix td{min-width:34px;text-align:center}.matrix td.hit{cursor:pointer;font-weight:700}.click{cursor:pointer}.click:hover{background:var(--bg)}
pre{white-space:pre-wrap;word-break:break-word;font-size:12px;margin:6px 0}
.bar{height:8px;background:var(--line);border-radius:4px;overflow:hidden;margin-top:3px}.bar>i{display:block;height:100%;background:var(--acc)}
</style></head><body>
<header><h1>Yuginu R23 动态角色分析</h1><span id="presets"></span>
<label class="pill">载入 YDK <input type="file" id="ydkFile" accept=".ydk,.txt" style="border:0;padding:0"></label>
<span id="deckNow" class="mut"></span></header>
<nav id="tabs"><button data-tab="overview" class="on">概览</button><button data-tab="detail">卡片详情</button><button data-tab="matrix">兼容矩阵</button><button data-tab="extra">额外卡组联动</button><button data-tab="hand">起手分析</button><button data-tab="accept">验收报告</button></nav>
<main>
<section id="overview" class="on"></section>
<section id="detail"><div class="grid"><div id="cardList" class="card"></div><div id="cardDetail" class="card mut">点击左侧卡片查看角色、证据与未知项。</div></div></section>
<section id="matrix"></section>
<section id="extra"></section>
<section id="hand"></section>
<section id="accept"></section>
</main>
<script>
const D=__R23_DATA__;let cur=D.deck_order[0]||null,loaded=null,tab="overview";
const $=s=>document.querySelector(s),el=(t,c,h)=>{const e=document.createElement(t);if(c)e.className=c;if(h!==undefined)e.innerHTML=h;return e};
const esc=s=>String(s??"").replace(/[&<>"]/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"}[m]));
const ROLEIDX={};for(const [dk,d] of Object.entries(D.decks)){for(const c of d.cards||[]){const k=String(c.card);(ROLEIDX[k]=ROLEIDX[k]||[]).push({deck:dk,label:d.label,...c});}}
function curDeck(){return loaded?null:D.decks[cur]}
function allCards(){if(loaded)return Object.keys(loaded.main).map(k=>({card:+k,count:loaded.main[k],zone:"main",name:(D.card_db[k]||{}).name||("#"+k)}));const d=curDeck();return d?d.cards:[]}
function deckCards(d){return (d.cards||[]).filter(c=>c.zone==="main")}
function rolesStr(roles){return Object.entries(roles||{}).map(([k,v])=>`<span class="pill">${esc(k)} ${esc(typeof v==="string"?v:v.status)}</span>`).join("")}
function roleOf(cid){if(curDeck()){const c=curDeck().cards.find(x=>String(x.card)===String(cid));if(c)return c}const a=ROLEIDX[String(cid)]||[];return a.length?a[0]:null}
function sel(){return curDeck()|| (()=>{const d=curDeck();return d})()}
function renderPresets(){$("#presets").innerHTML=D.deck_order.map(n=>`<button data-d="${n}" class="${!loaded&&cur===n?"on":""}">${esc(D.decks[n].label||n)}</button>`).join("");document.querySelectorAll("#presets button").forEach(b=>b.onclick=()=>{loaded=null;cur=b.dataset.d;renderAll()});$("#deckNow").textContent=loaded?`已载入 ${loaded.name}：主 ${Object.values(loaded.main).reduce((a,b)=>a+b,0)} / 额外 ${Object.values(loaded.extra).reduce((a,b)=>a+b,0)}`:(curDeck()?`当前分析卡组：${curDeck().label}`:"")}
function renderOverview(){const root=$("#overview");if(loaded){const cs=allCards();root.innerHTML=`<div class="card"><b>${esc(loaded.name)}</b>（任意 YDK 视图；角色取自已分析的卡池，未出现卡片标为未知，不表示无价值）<table><tr><th>卡号</th><th>名称</th><th>数量</th><th>角色（来源卡组）</th></tr>`+cs.map(c=>{const a=ROLEIDX[String(c.card)]||[];return `<tr class="click" data-c="${c.card}"><td>${c.card}</td><td>${esc(c.name)}</td><td>${c.count}</td><td>${a.length?rolesStr(a[0].roles)+` <span class="mut">@${esc(a[0].label)}</span>`:'<span class="mut">未分析/未知</span>'}</td></tr>`}).join("")+`</table></div>`;bindCardClicks();return}
const d=curDeck();if(!d){root.innerHTML="无数据";return}
const p=d.probability||{};const cnt={};for(const r of d.cards||[])for(const [k,v] of Object.entries(r.roles||{}))cnt[k]=(cnt[k]||0)+1;
root.innerHTML=`<div class="grid"><div class="card"><h3>${esc(d.label)}</h3><div>主卡组 ${d.main_count} 张 · 额外 ${d.extra_count} 张 · 共享关系 ${d.edges.length} · 超边 ${d.hyperedges.length} · 冲突 ${d.conflicts.length}</div><div class="mut">每个角色均为带证据/上下文的条件判断，不是永久强度分。</div></div>
<div class="card"><h3>起手概率（精确组合 DP）</h3>${["starter_any","starter_direct","extender_any","extender_pre","plus_earner"].map(k=>`<div>${k}：${(100*(p.present_prob?.[k]||0)).toFixed(1)}%<div class="bar"><i style="width:${100*(p.present_prob?.[k]||0)}%"></i></div></div>`).join("")}<div>动点+补点同时上手：${(100*(p.joint?.starter_and_extender||0)).toFixed(1)}%，任意有用角色：${(100*(p.any_useful_prob||0)).toFixed(1)}%</div></div></div>
<div class="card"><h3>角色概览（非互斥）</h3>${Object.entries(cnt).sort().map(([k,v])=>`<span class="pill">${esc(k)}: ${v}</span>`).join("")}</div>
<div class="card"><h3>资源冲突</h3>${d.conflicts.map(c=>`<div>· <b>${esc(c.category)}</b>：${esc(c.description)}</div>`).join("")||"无"}</div>`}
function renderDetail(){const list=$("#cardList");const cs=allCards();list.innerHTML=`<h3>卡片列表</h3><table><tr><th>卡号</th><th>名称</th><th>角色</th></tr>`+cs.map(c=>{const r=roleOf(c.card);return `<tr class="click" data-c="${c.card}"><td>${c.card}</td><td>${esc(c.name)}</td><td>${r?rolesStr(r.roles):'<span class="mut">未分析</span>'}</td></tr>`}).join("")+`</table>`;bindCardClicks()}
function showCard(cid){const r=roleOf(cid);const box=$("#cardDetail");if(!r){box.innerHTML=`<b>${esc((D.card_db[String(cid)]||{}).name||cid)}</b><div class="mut">该卡不在已分析卡组中；未知不等于无价值。</div>`;return}
const conds=r.role_conditions||{};box.innerHTML=`<h3>${esc(r.name)} <span class="mut">(${r.card})</span></h3><div class="mut">${esc(r.identity||"")}</div><p>${rolesStr(r.roles)}</p><p>总体状态：${esc(r.overall_status)} · 语义状态：${esc(r.semantic_status)}</p>
${Object.entries(r.roles||{}).map(([k,v])=>`<div><b>${esc(k)}</b> [${esc(v)}] ${esc((conds[k]||[]).join("；"))}</div>`).join("")}
<div class="mut">上下文有效路径：${esc(JSON.stringify(r.contexts_effective||{}))}</div><div class="mut">未建模：${esc(JSON.stringify((r.unmodeled||[]).slice(0,6)))}</div>`}
function bindCardClicks(){document.querySelectorAll(".click[data-c]").forEach(tr=>tr.onclick=()=>{showCard(+tr.dataset.c);if(tab!=="detail"){switchTab("detail")}})}
function switchTab(t){tab=t;document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("on",b.dataset.tab===t));document.querySelectorAll("main section").forEach(s=>s.classList.toggle("on",s.id===t))}
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>switchTab(b.dataset.tab));
function renderMatrix(){const d=curDeck();const root=$("#matrix");if(!d){root.innerHTML='<div class="card">载入任意 YDK 时仅提供卡片角色总览；矩阵基于预设卡组预计算。</div>';return}
const deg={};for(const e of d.edges){deg[e.provider]=(deg[e.provider]||0)+1;deg[e.beneficiary]=(deg[e.beneficiary]||0)+1}
const top=[...new Set(d.edges.flatMap(e=>[e.provider,e.beneficiary]))].sort((a,b)=>(deg[b]||0)-(deg[a]||0)).slice(0,16);
const keys={};for(const e of d.edges){keys[e.provider+">"+e.beneficiary]=e}
let h=`<div class="card"><h3>方向性兼容矩阵 M[i→j]（行=提供者，列=受益者；↑↓ 表示方向）</h3><div class="mut">点击有关系的格子查看证据。方向：i 作为目标/素材/手牌条件帮助 j；← 表示列帮助行。</div><div style="overflow:auto"><table class="matrix"><tr><th>提供者↓ / 受益者→</th>${top.map(c=>`<th title="${esc((D.card_db[String(c)]||{}).name||c)}">${esc(((D.card_db[String(c)]||{}).name||c).slice(0,5))}</th>`).join("")}</tr>`;
for(const i of top){h+=`<tr><th>${esc(((D.card_db[String(i)]||{}).name||i).slice(0,7))}</th>`;for(const j of top){const a=keys[i+">"+j],b=keys[j+">"+i];h+=`<td class="${a?'hit':''}" data-e="${a?i+'>'+j:''}" title="${a?esc(a.kinds.join('/')):''}">${a?'→':''}${b?'←':''}</td>`}h+="</tr>"}
h+=`</table></div><div id="edgeDetail" class="mut"></div></div><div class="grid"><div class="card"><h3>超边（多卡共享条件/目标）</h3>${d.hyperedges.slice(0,40).map(x=>`<div>· [${esc(x.kind)}] ${esc(x.target_name||x.target)} → ${esc((x.members||[]).map(m=>((D.card_db[String(m)]||{}).name||m)).join("、"))} <span class="mut">${esc(x.filter||x.condition||"")}</span></div>`).join("")}</div><div class="card"><h3>资源冲突类别</h3>${d.conflicts.map(c=>`<div>· <b>${esc(c.category)}</b>：${esc(c.description)}</div>`).join("")||"无"}</div></div>`;
root.innerHTML=h;root.querySelectorAll("td.hit").forEach(td=>td.onclick=()=>{const e=keys[td.dataset.e];if(e)$("#edgeDetail").innerHTML=`<b>${esc(e.provider_name)} → ${esc(e.beneficiary_name)}</b>：${esc(e.kinds.join("・"))}<pre>${esc(JSON.stringify(e.evidence,null,1))}</pre>`})}
function renderExtra(){const d=curDeck();const root=$("#extra");if(!d){root.innerHTML='<div class="card">额外联动基于预设卡组预计算。</div>';return}
const ex=d.extra_structure?.extras||{};let h=`<div class="card"><h3>主卡组 × 额外卡组联动</h3><table><tr><th>额外卡</th><th>素材文本</th><th>主卡组素材候选</th><th>示例组合</th></tr>`;
for(const [cid,v] of Object.entries(ex)){h+=`<tr><td>${esc(v.name)} <span class="mut">(${cid})</span></td><td>${esc(v.text||"")}</td><td>${(v.per_part||[]).map(p=>`${esc(p.raw||"")}: ${esc((p.members||[]).map(m=>((D.card_db[String(m)]||{}).name||m)).join("、"))}`).join("<br>")}</td><td>${esc(JSON.stringify(v.example_combos||[]))}</td></tr>`}
h+=`</table></div><div class="grid"><div class="card"><h3>素材候选重叠</h3>${(d.extra_structure?.overlap||[]).slice(0,20).map(o=>`<div>· ${esc(o.names?.join(" / ")||o.extras)} 共享：${esc((o.overlap_names||[]).join("、"))}</div>`).join("")}</div>`;
const imp=d.extra_impact;h+=`<div class="card"><h3>移除/替换反事实</h3>${imp&&!imp.error?`<div>移除 <b>${esc(imp.remove_name)}</b> → 加入 <b>${esc(imp.add_name)}</b>；重算受影响主卡 ${imp.affected_main_cards?.length||0} 张，角色变化 ${imp.role_deltas?.length||0} 张</div>`+(imp.role_deltas||[]).map(x=>`<div>· ${esc(x.name)}：新增 ${esc(JSON.stringify(x.added_roles))}，失去 ${esc(JSON.stringify(x.removed_roles))}，状态变化 ${esc(JSON.stringify(x.changed_status))}</div>`).join(""):`<div class="mut">${esc(imp?.error||"未计算")}</div>`}</div></div>`;root.innerHTML=h}
function renderHand(){const d=curDeck();const root=$("#hand");const cards=d?deckCards(d):[];const p=d?.probability||{};
root.innerHTML=`<div class="card"><h3>起手/手牌分析（无永久强度分）</h3><div class="mut">选择当前预设卡组中的手牌，或输入卡号。仅依据已建模角色与手牌条件；未知不等于无价值。</div><div style="margin:6px 0"><label>手牌卡号：<input id="handInput" placeholder="如 36521307,16360142"> <button id="handGo">分析手牌</button></label></div>
<div class="mut" id="handPick">${cards.map(c=>`<label class="pill"><input type="checkbox" value="${c.card}"> ${esc(c.name)}</label>`).join("")}</div></div>
<div class="grid"><div class="card"><h3>精确起手概率（5 张）</h3>${["starter_any","starter_direct","starter_pseudo","extender_any","extender_pre","plus_earner","interaction","revive_utility"].map(k=>`<div>${k}：${(100*(p.present_prob?.[k]||0)).toFixed(1)}%<div class="bar"><i style="width:${100*(p.present_prob?.[k]||0)}%"></i></div></div>`).join("")}<div>动点+补点：${(100*(p.joint?.starter_and_extender||0)).toFixed(1)}%；>=1 个动态/辅助核心卡分布：${esc(JSON.stringify(p.primary_role_card_distribution||{}))}</div></div><div class="card" id="handResult"><span class="mut">尚未分析手牌。</span></div></div>`;
$("#handGo").onclick=()=>{const txt=$("#handInput").value.split(/[,\s]+/).filter(Boolean);let ids=txt.map(x=>+x).filter(Boolean);if(!ids.length)ids=[...document.querySelectorAll("#handPick input:checked")].map(x=>+x.value);evalHand(ids)};
document.querySelectorAll("#handPick input").forEach(x=>x.onchange=()=>{const ids=[...document.querySelectorAll("#handPick input:checked")].map(x=>+x.value);evalHand(ids)})}
function evalHand(ids){const d=curDeck();const facts=ids.map(cid=>{const r=roleOf(cid);const rn=r?Object.keys(r.roles||{}):[];return {cid,r,rn,direct:rn.includes("starter_direct"),pseudo:rn.includes("starter_pseudo"),indirect:rn.includes("starter_indirect"),pre:rn.includes("extender_pre"),post:rn.includes("extender_post"),brick:rn.includes("brick_in_hand")}});
const partners={};for(const h of (d?.hyperedges||[])){if(h.kind==="hand_cost_partner")(partners[h.target]=partners[h.target]||new Set()).add(...(h.members||[]))}
const direct=facts.filter(f=>f.direct).map(f=>f.cid),pseudo=facts.filter(f=>f.pseudo&&(f.cid in partners?ids.some(o=>o!==f.cid&&partners[f.cid].has(o)):false)).map(f=>f.cid),pre=facts.filter(f=>f.pre).map(f=>f.cid),brick=facts.filter(f=>f.brick).map(f=>f.cid);
const pairs=[];for(const a of facts)for(const b of facts){if(a.cid===b.cid)continue;if(a.direct&&b.pre)pairs.push(`${a.cid}动点 → ${b.cid}补点`);if(a.pseudo&&partners[a.cid]?.has(b.cid))pairs.push(`${a.cid}伪动点 + ${b.cid}手牌条件`)}
$("#handResult").innerHTML=`<h3>手牌评估</h3>`+facts.map(f=>`<div>· <b>${esc(f.r?.name||D.card_db[String(f.cid)]?.name||f.cid)}</b>：${f.rn.length?rolesStr(f.r?.roles||{}):'<span class="mut">未分析/未知</span>'}</div>`).join("")+`<p>直接动点：${direct.join("、")||"无"}；满足条件伪动点：${pseudo.join("、")||"无"}；前后置补点：${pre.join("、")||"无"}；手牌废件：${brick.join("、")||"无"}</p><p>兼容组合：${pairs.join("；")||"未观测到已建模组合"}</p><div class="mut">未观测到组合不等于无价值；未建模条件保留未知状态。</div>`}
function renderAccept(){const a=D.acceptance||{};const root=$("#accept");if(!a.user){root.innerHTML='<div class="card">尚无验收报告，请运行 run_r23 acceptance。</div>';return}
const tbl=(rows)=>`<table><tr><th>编号/卡</th><th>名称</th><th>预期</th><th>预测角色</th><th>结果</th><th>缺口/意外</th></tr>`+rows.map(r=>`<tr class="${r.matched?'':'warn'}"><td>${esc(r.case||r.card)}</td><td>${esc(r.name)}</td><td>${esc((r.expected_present||[]).join(","))}</td><td>${esc(Object.entries(r.predicted_roles||{}).map(([k,v])=>k+":"+v).join(","))}</td><td>${r.matched?"通过":"冲突"}</td><td>${esc(JSON.stringify({miss:r.missing_expected,unexpected:r.unexpected_roles}))}</td></tr>`).join("")+`</table>`;
root.innerHTML=`<div class="card"><h3>用户验收（A-N） ${a.user.summary?.matched}/${a.user.summary?.total}</h3>${tbl(a.user.rows||[])}</div><div class="card"><h3>独立留出集 ${a.heldout.summary?.matched}/${a.heldout.summary?.total}</h3>${tbl(a.heldout.rows||[])}</div>`}
function renderAll(){renderPresets();renderOverview();renderDetail();renderMatrix();renderExtra();renderHand();renderAccept()}
$("#ydkFile").onchange=e=>{const f=e.target.files[0];if(!f)return;f.text().then(t=>{const main={},extra={};let sec="main";for(const raw of t.split(/\r?\n/)){const l=raw.trim();if(!l)continue;if(l.startsWith("#")){sec=l==="#extra"?"extra":l==="#side"?"side":"main";continue}const m=l.match(/^(\d+)/);if(!m||sec==="side")continue;const k=String(+m[1]);(sec==="extra"?extra:main)[k]=((sec==="extra"?extra:main)[k]||0)+1}loaded={name:f.name,main,extra};renderAll()})};
renderAll();
</script></body></html>"""
