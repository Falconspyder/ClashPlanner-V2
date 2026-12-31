"use strict";
const $=id=>document.getElementById(id);
const fmt=n=>Number(n||0).toLocaleString("en-US",{maximumFractionDigits:0});
const compact=n=>Intl.NumberFormat("en-US",{notation:"compact",maximumFractionDigits:1}).format(n||0);
const pct=n=>Math.round(n*100)+"%";
const esc=x=>String(x??"").replace(/[&<>"']/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[m]));
let current=null,activeTab="overview",initialSettings=false,shotURL=null,requesting=false;
const titles={overview:"Operations dashboard",learning:"Learning engine",settings:"Simulation settings",companion:"Resource companion",history:"Simulation history"};

async function api(path,data){
  const options=data===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)};
  const r=await fetch(path,options);const result=await r.json();
  if(!r.ok)throw new Error(result.error||"Request failed");return result;
}
function notice(message,error=false){const n=$("notice");n.textContent=message;n.classList.toggle("error",error);n.hidden=false}
function clearNotice(){$("notice").hidden=true}
async function change(path,data,message){
  if(requesting)return;requesting=true;
  try{clearNotice();const result=await api(path,data);if(result.data)render(result);if(message)notice(message);return result}
  catch(e){notice(e.message,true)}
  finally{requesting=false}
}
function tab(name){
  document.querySelectorAll(".tab").forEach(x=>x.hidden=x.id!==name);
  document.querySelectorAll(".nav").forEach(x=>x.classList.toggle("active",x.dataset.tab===name));
  activeTab=name;$("pageTitle").textContent=titles[name];
  if(name==="settings"&&current)fillSettings(current.data.settings);
  if(name==="overview"&&current)requestAnimationFrame(()=>draw(current.data));
}
document.querySelectorAll(".nav").forEach(b=>b.addEventListener("click",()=>tab(b.dataset.tab)));
function drawBase(canvas){
  const box=canvas.getBoundingClientRect(),d=window.devicePixelRatio||1;
  const w=box.width,h=box.height;if(w<2||h<2)return null;
  canvas.width=Math.round(w*d);canvas.height=Math.round(h*d);
  const ctx=canvas.getContext("2d");ctx.scale(d,d);return {ctx,w,h};
}
function drawMap(data){
  const obj=drawBase($("sectorMap"));if(!obj)return;
  const {ctx,w,h}=obj;let chosen=data.last_candidates.find(x=>x.id===data.last_outcome?.sector);
  const cw=Math.min((w-32)/12,(h-28)/8),x0=(w-12*cw)/2,y0=(h-8*cw)/2;
  ctx.fillStyle="#142332";ctx.fillRect(x0,y0,12*cw,8*cw);
  ctx.strokeStyle="#294050";ctx.lineWidth=.7;
  for(let x=0;x<=12;x++){ctx.beginPath();ctx.moveTo(x0+x*cw,y0);ctx.lineTo(x0+x*cw,y0+8*cw);ctx.stroke()}
  for(let y=0;y<=8;y++){ctx.beginPath();ctx.moveTo(x0,y0+y*cw);ctx.lineTo(x0+12*cw,y0+y*cw);ctx.stroke()}
  if(!chosen){ctx.fillStyle="#9eb0bf";ctx.textAlign="center";ctx.font="13px Segoe UI, sans-serif";ctx.fillText("Run an episode to generate a sector",w/2,h/2);return}
  for(const c of chosen.caches){
    const x=x0+(c.x+.5)*cw,y=y0+(c.y+.5)*cw;
    ctx.fillStyle="#79c5c6";ctx.fillRect(x-cw*.23,y-cw*.23,cw*.46,cw*.46);
  }
  for(const t of chosen.hazards){
    const x=x0+(t.x+.5)*cw,y=y0+(t.y+.5)*cw;
    ctx.fillStyle="#e48c7c";ctx.beginPath();ctx.arc(x,y,cw*.19+t.threat*cw*.021,0,Math.PI*2);ctx.fill();
    if(cw>21){ctx.font="bold 10px Segoe UI";ctx.textAlign="center";ctx.textBaseline="middle";ctx.fillStyle="#17212a";ctx.fillText(String(t.threat),x,y)}
  }
}
function drawChart(data){
  const obj=drawBase($("yieldChart"));if(!obj)return;const {ctx,w,h}=obj;
  const rows=data.history.slice(-50),p={l:46,r:13,t:17,b:20};
  const max=Math.max(1,...rows.map(x=>x.score))*1.15;const range=Math.max(1,rows.length-1);
  ctx.font="10px Segoe UI";ctx.textAlign="right";ctx.strokeStyle="#304453";ctx.fillStyle="#9eb0bf";
  for(let i=0;i<=3;i++){let y=p.t+(h-p.t-p.b)*i/3;ctx.beginPath();ctx.moveTo(p.l,y);ctx.lineTo(w-p.r,y);ctx.stroke();ctx.fillText(compact(max*(1-i/3)),p.l-6,y+3)}
  if(rows.length===0){ctx.textAlign="center";ctx.fillText("No outcomes yet",w/2,h/2);return}
  const coords=rows.map((r,i)=>[p.l+i*(w-p.l-p.r)/range,h-p.b-(h-p.t-p.b)*r.score/max]);
  ctx.strokeStyle="#f0c469";ctx.lineWidth=2.1;ctx.beginPath();coords.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.stroke();
  ctx.fillStyle="#f0c469";const [x,y]=coords[coords.length-1];ctx.beginPath();ctx.arc(x,y,3.8,0,Math.PI*2);ctx.fill();
}
function draw(data){if(activeTab!=="overview")return;drawMap(data);drawChart(data)}
function render(payload){
  current=payload;const d=payload.data,s=d.settings,o=d.last_outcome;
  $("status").classList.toggle("running",payload.running);
  $("statusText").textContent=payload.running?"Running · "+fmt(payload.remaining)+" left":"Paused";
  $("start").disabled=payload.running;$("pause").disabled=!payload.running;$("step").disabled=payload.running;
  $("ore").textContent=compact(d.ore);$("energy").textContent=compact(d.energy);
  $("ore").title=fmt(d.ore);$("energy").title=fmt(d.energy);
  $("oreBar").style.width=Math.min(100,d.ore/s.storage_cap*100)+"%";
  $("energyBar").style.width=Math.min(100,d.energy/s.storage_cap*100)+"%";
  const busy=d.crews.filter(Boolean).length;
  $("crews").textContent=busy+" / 6";$("crewNote").textContent="Target "+s.crew_target+" occupied";
  $("barriers").textContent=fmt(d.barriers);$("barrierNote").textContent="Target "+fmt(s.max_barriers);
  $("episodeCount").textContent=fmt(d.episode)+" episodes";$("clock").textContent=fmt(d.clock)+" simulated min";
  $("crewSub").textContent=fmt(d.crew_completions)+" completed · "+(6-busy)+" free";
  $("crewList").innerHTML=d.crews.map((j,i)=>'<div class="crew"><span class="crew-id">Crew '+(i+1)+'</span><span class="crew-task '+(j?"":"crew-free")+'">'+esc(j?.task||"Available")+'</span><span class="crew-time">'+(j?Math.max(0,Math.ceil(j.finish-d.clock))+" min":"—")+'</span></div>').join("");
  $("outcomeEmpty").hidden=!!o;$("outcome").hidden=!o;
  if(o){
    $("strategy").textContent=o.strategy;$("decision").textContent=o.explored?"Exploration sample":"Highest estimated decision value";
    $("gainOre").textContent=fmt(o.ore_gain);$("gainEnergy").textContent=fmt(o.energy_gain);$("fraction").textContent=pct(o.fraction);
    $("duration").textContent=o.minutes.toFixed(1)+" min";$("reward").textContent=compact(o.score);$("wallGain").textContent=fmt(o.barriers_added);
    const c=d.last_candidates.find(c=>c.id===o.sector);
    $("mapSub").textContent=o.sector+" · risk "+pct(c.risk)+" · outer caches "+pct(c.edge_share);
    $("mapFooter").textContent=fmt(c.ore)+" ore · "+fmt(c.energy)+" energy · "+c.hazards.length+" hazards";
  }else{$("mapSub").textContent="Run one episode to generate a synthetic sector.";$("mapFooter").textContent="Awaiting simulation data"}
  $("avgReward").textContent=d.history.length?compact(d.history.reduce((a,x)=>a+x.score,0)/d.history.length)+" avg":"—";
  $("observations").textContent=fmt(Object.values(d.models).reduce((sum,r)=>sum+r.n,0));
  $("contexts").textContent=new Set(Object.keys(d.models).map(x=>x.split("|")[0])).size;
  $("exploreRate").textContent=pct(s.exploration);$("learningMode").textContent=s.learning?"Enabled":"Frozen";
  $("candidateRows").innerHTML=d.last_candidates.length?d.last_candidates.map(c=>'<tr><td>'+esc(c.id)+'</td><td>'+pct(c.risk)+'</td><td>'+pct(c.edge_share)+'</td><td>'+esc(c.best.strategy)+'</td><td>'+fmt(c.best.score)+'</td></tr>').join(""):'<tr><td colspan="5">No candidate data yet.</td></tr>';
  $("modelRows").innerHTML=Object.keys(d.models).length?Object.entries(d.models).sort().map(([k,r])=>{let [context,strategy]=k.split("|");return '<tr><td>'+esc(context==="HE"?"High risk · outer":context==="HI"?"High risk · inner":context==="LE"?"Low risk · outer":"Low risk · inner")+'</td><td>'+esc(strategy)+'</td><td>'+fmt(r.n)+'</td><td>'+pct(r.mean)+'</td></tr>'}).join(""):'<tr><td colspan="4">No learned observations yet.</td></tr>';
  $("historyRows").innerHTML=d.history.length?d.history.slice().reverse().map(r=>'<tr><td>'+r.episode+'</td><td>'+esc(r.strategy)+'</td><td>'+fmt(r.ore_gain)+'</td><td>'+fmt(r.energy_gain)+'</td><td>'+fmt(r.score)+'</td><td>'+r.barriers_added+'</td></tr>').join(""):'<tr><td colspan="6">No history yet.</td></tr>';
  if(!initialSettings){fillSettings(s);$("seed").value=d.seed;initialSettings=true}
  if(payload.error)notice(payload.error,true);
  if(activeTab==="overview")requestAnimationFrame(()=>draw(d));
}
function fillSettings(s){
  const form=$("settingsForm");
  Object.entries(s).forEach(([k,v])=>{const e=form.elements.namedItem(k);if(e){if(e.type==="checkbox")e.checked=v;else e.value=v}})
}
function formObject(form){
  const result={};for(const e of form.elements){if(!e.name)continue;result[e.name]=e.type==="checkbox"?e.checked:Number(e.value)}return result;
}
$("start").addEventListener("click",()=>change("/api/run",{episodes:Number($("episodes").value),rate:Number($("rate").value)}));
$("pause").addEventListener("click",()=>change("/api/pause",{}));
$("step").addEventListener("click",()=>change("/api/step",{steps:1}));
$("settingsForm").addEventListener("submit",async e=>{e.preventDefault();await change("/api/settings",formObject(e.target),"Settings saved.")});
$("reset").addEventListener("click",()=>{if(confirm("Clear your simulation history and model?"))change("/api/reset",{seed:Number($("seed").value)},"Simulation reset.")});
$("budgetForm").addEventListener("submit",async e=>{
  e.preventDefault();let r=await change("/api/budget",formObject(e.target));if(!r)return;
  $("budgetResult").hidden=false;$("budgetWalls").textContent=fmt(r.walls);
  $("budgetBuilders").textContent=fmt(r.assign);
  $("budgetBalance").textContent=compact(r.gold_after)+" G / "+compact(r.elixir_after)+" E";
});
$("screenshot").addEventListener("change",()=>{
  const file=$("screenshot").files[0];if(!file)return;
  if(shotURL)URL.revokeObjectURL(shotURL);
  shotURL=URL.createObjectURL(file);$("preview").src=shotURL;$("previewHolder").hidden=false;
});
$("clearShot").addEventListener("click",()=>{
  if(shotURL)URL.revokeObjectURL(shotURL);shotURL=null;$("preview").removeAttribute("src");$("screenshot").value="";$("previewHolder").hidden=true;
});
window.addEventListener("resize",()=>{if(current)draw(current.data)});
async function poll(){try{if(!requesting)render(await api("/api/state"))}catch(e){notice("Local simulator unavailable: "+e.message,true)}finally{setTimeout(poll,750)}}
poll();
