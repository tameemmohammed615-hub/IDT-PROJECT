const $ = (selector, root=document) => root.querySelector(selector);
const $$ = (selector, root=document) => [...root.querySelectorAll(selector)];

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;" }[c]));
}

async function api(path, options={}) {
  const response = await fetch(path, {headers: {"Content-Type":"application/json", ...(options.headers||{})}, ...options});
  if (!response.ok) {
    let message = "Request failed";
    try { message = (await response.json()).error || message; } catch (_) {}
    throw new Error(message);
  }
  return response.headers.get("content-type")?.includes("json") ? response.json() : response.text();
}

function toast(message) {
  const item = document.createElement("div");
  item.className = "eco-toast";
  item.textContent = message;
  $("#toastHost")?.append(item);
  setTimeout(() => item.remove(), 4500);
}

function statusClass(status) { return `status-${status || "OK"}`; }
function wasteIcon(type) {
  return {WET:"🥬",DRY:"📦",RECYCLABLE:"♻️",E_WASTE:"🔋"}[type] || "🗑️";
}
function formatPrediction(bin) {
  if (bin.hours_to_full == null || bin.fill_rate <= 0.2) return "Stable";
  const hours = Math.floor(bin.hours_to_full);
  const mins = bin.hours_to_full === 0 ? 0 : Math.max(1, Math.round((bin.hours_to_full-hours)*60));
  return `Will overflow in ${hours}h ${mins}m`;
}

async function loadCampusConfig() {
  window.campusConfig = await api("/api/config");
  const config = window.campusConfig;
  document.documentElement.style.setProperty("--brand-primary", config.primary_color);
  document.documentElement.style.setProperty("--brand-secondary", config.secondary_color);
  document.documentElement.style.setProperty("--eco-accent", config.accent_color);
  return config;
}

function initTheme() {
  if (localStorage.ecoTheme === "dark") document.body.classList.add("dark");
  $("#themeToggle")?.addEventListener("click", () => {
    document.body.classList.toggle("dark");
    localStorage.ecoTheme = document.body.classList.contains("dark") ? "dark" : "light";
  });
  setInterval(() => { const clock=$("#liveClock"); if(clock) clock.textContent=new Date().toLocaleTimeString(); },1000);
}

async function loadDashboard() {
  if (!$("#dashboardPage")) return;
  const [summary,bins,blocks,alerts] = await Promise.all([
    api("/api/analytics/summary"), api("/api/bins"), api("/api/blocks"), api("/api/alerts")
  ]);
  const kpIs = [
    ["Total Bins",summary.total_bins,"🗑️"],["Avg Fill",`${summary.avg_fill}%`,"📊"],
    ["Bins Full",summary.full_bins,"⚠️"],["Open Alerts",summary.alerts_open,"🔔"],
    ["Collected Today",`${summary.waste_collected_today} kg`,"⚖️"]
  ];
  $("#kpiRow").innerHTML=kpIs.map(([label,value,icon])=>`<div class="kpi card"><div class="kpi-icon">${icon}</div><strong data-count="${String(value).replace(/[^0-9.]/g,"")}">${value}</strong><span>${label}</span></div>`).join("");
  const filter=$("#blockFilter");
  filter.innerHTML='<option value="">All blocks</option>'+blocks.filter(b=>b.type!=="depot").map(b=>`<option value="${b.id}">${escapeHtml(b.name)}</option>`).join("");
  let lastAlertIds=(JSON.parse(localStorage.ecoSeenAlerts||"[]"));
  const newAlerts=alerts.filter(a=>!a.resolved&&!lastAlertIds.includes(a.id));
  newAlerts.forEach(a=>toast(`${a.type}: ${a.message}`));
  localStorage.ecoSeenAlerts=JSON.stringify(alerts.map(a=>a.id));
  renderAlertFeed(alerts);
  const apply=()=>renderBinGrid(bins,{
    block:$("#blockFilter").value, type:$("#typeFilter").value, search:$("#binSearch").value
  });
  ["blockFilter","typeFilter","binSearch"].forEach(id=>{
    $("#"+id).addEventListener(id==="binSearch"?"input":"change",apply);
  });
  apply();
  setInterval(async()=>{
    try { const [fresh,latestSummary]=await Promise.all([api("/api/bins"),api("/api/analytics/summary")]); renderBinGrid(fresh,{
      block:$("#blockFilter").value,type:$("#typeFilter").value,search:$("#binSearch").value
    }); const freshAlerts=await api("/api/alerts"); renderAlertFeed(freshAlerts);
      const values=[latestSummary.total_bins,`${latestSummary.avg_fill}%`,latestSummary.full_bins,latestSummary.alerts_open,`${latestSummary.waste_collected_today} kg`];
      $$("#kpiRow .kpi strong").forEach((el,index)=>el.textContent=values[index]);
    } catch(e){}
  },5000);
}

function renderBinGrid(bins,filters={}) {
  const filtered=bins.filter(b=>
    (!filters.block||String(b.block_id)==String(filters.block)) &&
    (!filters.type||b.waste_type===filters.type) &&
    (!filters.search||b.code.toLowerCase().includes(filters.search.toLowerCase()))
  );
  const binGrid=$("#binGrid")||$("#inventoryGrid");
  binGrid.innerHTML=filtered.length?filtered.map(bin=>{
    const gaugeColor=bin.status==="FULL"?"#dc3545":bin.status==="WARNING"?"#f7b731":"#198754";
    return `<article class="bin-card card ${bin.status.toLowerCase()}">
      <div class="bin-head"><span class="waste-icon">${wasteIcon(bin.waste_type)}</span><span class="status-badge status-${bin.status}">${escapeHtml(bin.status)}</span></div>
      <h6 class="mt-2 mb-1">${escapeHtml(bin.code)}</h6><div class="small text-muted">${escapeHtml(bin.block_name)} · ${bin.waste_type}</div>
      <div class="gauge-wrap"><div class="gauge" style="--gauge-value:${bin.fill_level}%;--gauge-color:${gaugeColor}"><strong>${Math.round(bin.fill_level)}%</strong></div>
      <div class="bin-meta"><span>🔋 ${Math.round(bin.battery_pct)}%</span><strong>${escapeHtml(formatPrediction(bin))}</strong></div></div>
    </article>`;
  }).join(""):`<div class="empty-state card">No bins match these filters.</div>`;
  if($("#binGrid")&&$("#inventoryGrid"))$("#inventoryGrid").innerHTML=binGrid.innerHTML;
}

function renderAlertFeed(alerts) {
  const host=$("#alertFeed"); if(!host)return;
  host.innerHTML=alerts.filter(a=>!a.resolved).length?alerts.filter(a=>!a.resolved).slice(0,12).map(a=>
    `<div class="feed-alert"><strong>${escapeHtml(a.type.replace("_"," "))}</strong><div class="small">${escapeHtml(a.message)}</div></div>`).join(""):
    `<div class="empty-state">No open alerts</div>`;
}

async function initMap() {
  if (!$("#campusMap")) return;
  const [config,blocks]=await Promise.all([loadCampusConfig(),api("/api/blocks")]);
  const map=L.map("campusMap").setView(config.campus_center,config.map_zoom);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:19,attribution:"© OpenStreetMap"}).addTo(map);
  blocks.forEach(b=>{
    const typeColor={academic:config.primary_color,hostel:"#7453a6",food:"#d99b18",facility:config.secondary_color,depot:"#202a33"}[b.type]||config.accent_color;
    const statusBorder=b.worst_status==="FULL"?"#dc3545":b.worst_status==="WARNING"?"#f7b731":"#fff";
    const popup=b.type==="depot"?`<strong>${escapeHtml(b.name)}</strong><br>Route starting point`:
      `<strong>${escapeHtml(b.name)}</strong><br>${b.bins.map(i=>`${escapeHtml(i.code)}: ${Math.round(i.fill_level)}%`).join("<br>")}`;
    if(b.type==="depot"){
      L.marker([b.latitude,b.longitude],{icon:L.divIcon({html:'<div class="depot-marker">♻</div>',className:"",iconSize:[34,34],iconAnchor:[17,17]})}).addTo(map).bindPopup(popup);
    }else{
      L.circleMarker([b.latitude,b.longitude],{radius:10,color:statusBorder,weight:3,fillColor:typeColor,fillOpacity:.95}).addTo(map).bindPopup(popup);
    }
  });
  const route=await api("/api/route?threshold=70");
  const path=route.path;
  if(path.length){
    const coords=path.map(id=>{const b=blocks.find(x=>x.id===id);return b?[b.latitude,b.longitude]:null}).filter(Boolean);
    if(coords.length>1){
      const poly=L.polyline(coords,{color:"#198754",weight:5,opacity:.8,dashArray:"10 8"}).addTo(map);
      poly.on("add",()=>poly.setStyle({dashOffset:"20"}));
      route.stops.forEach((s,i)=>{const b=blocks.find(x=>x.id===s.block_id);if(b)L.marker([b.latitude,b.longitude],{icon:L.divIcon({html:`<div style="background:#198754;color:white;border-radius:50%;width:28px;height:28px;display:grid;place-items:center;border:2px solid white">${i+1}</div>`,className:""})}).addTo(map)});
    }
  }
}

async function initRoute() {
  if (!$("#generateRoute")) return;
  const slider=$("#thresholdSlider"), value=$("#thresholdValue");
  slider.addEventListener("input",()=>value.textContent=slider.value+"%");
  $("#generateRoute").addEventListener("click",generateRoute);
  await generateRoute();
  async function generateRoute(){
    $("#routeStops").innerHTML='<div class="loading"><span class="spinner-border"></span></div>';
    const route=await api(`/api/route?threshold=${slider.value}`);
    $("#routeSummary").innerHTML=[
      ["Distance",`${(route.total_distance_m/1000).toFixed(2)} km`],["Est. Time",`${route.estimated_time_min} min`],
      ["Stops",route.stops.length],["Distance Saved",`${route.distance_saved_pct}%`]
    ].map(([l,v])=>`<div class="summary-item"><span>${l}</span><strong>${v}</strong></div>`).join("");
    $("#routeStops").innerHTML=route.stops.length?route.stops.map((s,i)=>`<div class="route-stop"><div class="route-number">${i+1}</div><div><strong>${escapeHtml(s.block_name)}</strong><div class="route-bins">${s.bins.map(b=>`${b.code} (${b.fill_level}%`) .join(", ")}</div>${s.bins.map(b=>`<button class="btn btn-sm btn-outline-success mt-1 collect-btn" data-bin="${b.id}">Mark ${b.code} collected</button>`).join("")}</div></div>`).join(""):'<div class="empty-state">No urgent bins. Try a lower threshold.</div>';
    $$(".collect-btn").forEach(btn=>btn.addEventListener("click",async()=>{
      await api(`/api/collect/${btn.dataset.bin}`,{method:"POST"});toast("Bin marked collected");generateRoute();
    }));
    if(window.routeChartInstance)window.routeChartInstance.destroy();
    window.routeChartInstance=new Chart($("#routeChart"),{type:"bar",data:{labels:["Naive route","Optimized route"],datasets:[{data:[route.naive_distance_m,route.total_distance_m],backgroundColor:["#adb5bd","#198754"]}]},options:{responsive:true,plugins:{legend:{display:false}}}});
  }
}

async function initAnalytics() {
  if (!$("#trendChart")) return;
  const [trend,blocks,types,heat,bins,summary]=await Promise.all([
    api("/api/analytics/weekly-trend"),api("/api/analytics/by-block"),api("/api/analytics/by-type"),
    api("/api/analytics/hourly-pattern"),api("/api/bins"),api("/api/analytics/summary")
  ]);
  const config=window.campusConfig||await loadCampusConfig();
  new Chart($("#trendChart"),{type:"line",data:{labels:trend.map(x=>x.date),datasets:[{label:"Avg fill %",data:trend.map(x=>x.avg_fill),borderColor:config.secondary_color,backgroundColor:config.secondary_color+"22",fill:true,tension:.35}]},options:{responsive:true}});
  new Chart($("#blockChart"),{type:"bar",data:{labels:blocks.map(x=>x.name),datasets:[{label:"Avg fill %",data:blocks.map(x=>x.avg_fill),backgroundColor:config.primary_color}]},options:{responsive:true,plugins:{legend:{display:false}},scales:{y:{beginAtZero:true,max:100}}}});
  new Chart($("#typeChart"),{type:"doughnut",data:{labels:types.map(x=>x.waste_type),datasets:[{data:types.map(x=>x.litres),backgroundColor:[config.accent_color,"#e0ad35",config.secondary_color,"#7453a6"]}]},options:{responsive:true}});
  const host=$("#heatmap");host.innerHTML='<div></div>'+Array.from({length:24},(_,i)=>`<div class="small text-center">${i}</div>`).join("");
  heat.forEach(row=>{
    host.insertAdjacentHTML("beforeend",`<strong class="small">${row.day}</strong>`);
    row.values.forEach(v=>{const hue=v>80?0:v>60?45:120;host.insertAdjacentHTML("beforeend",`<div class="heat-cell" title="${v}%" style="background:hsl(${hue} 70% ${100-Math.min(55,v*.5)}%)"></div>`)});
  });
  const fastest=[...bins].sort((a,b)=>(b.fill_rate||0)-(a.fill_rate||0)).slice(0,5);
  $("#fastBins").innerHTML=fastest.length?fastest.map(b=>`<div class="feed-alert"><strong>${escapeHtml(b.code)}</strong><span class="float-end">${b.fill_rate}%/h</span><div class="small">${escapeHtml(b.block_name)}</div></div>`).join(""):'<div class="empty-state">No prediction data</div>';
  $("#collectionEfficiency").textContent=summary.full_bins?`${Math.round(summary.waste_collected_today/(summary.full_bins*20)*100)}%`:"100%";
  const recyclable=types.find(t=>t.waste_type==="RECYCLABLE")?.litres||0;
  const total=types.reduce((n,t)=>n+t.litres,0);
  $("#recyclingRate").textContent=`${total?Math.round(recyclable/total*100):0}%`;
}

async function initReports() {
  if (!$("#complaintTable")) return;
  const filter=$("#complaintFilter");
  async function load(){const complaints=await api("/api/complaints"+(filter.value?`?status=${filter.value}`:""));$("#complaintTable").innerHTML=complaints.length?complaints.map(c=>`<tr><td>${c.id}</td><td>${escapeHtml(c.block_name)}</td><td>${escapeHtml(c.category)}</td><td>${escapeHtml(c.description)}</td><td><select class="form-select form-select-sm status-select" data-id="${c.id}"><option ${c.status==="OPEN"?"selected":""}>OPEN</option><option ${c.status==="IN_PROGRESS"?"selected":""}>IN_PROGRESS</option><option ${c.status==="RESOLVED"?"selected":""}>RESOLVED</option></select></td><td>${new Date(c.created_at).toLocaleString()}</td></tr>`).join(""):`<tr><td colspan="6" class="text-center text-muted">No complaints found</td></tr>`;$$(".status-select").forEach(s=>s.addEventListener("change",async()=>{await api(`/api/complaints/${s.dataset.id}`,{method:"PUT",body:JSON.stringify({status:s.value})});toast("Complaint updated");}));}
  filter.addEventListener("change",load);load();
}

async function initAlerts() {
  if (!$("#alertList")) return;
  const filter=$("#alertFilter");
  async function load(){const alerts=await api("/api/alerts"+(filter.value?`?type=${filter.value}`:""));$("#alertList").innerHTML=alerts.length?alerts.map(a=>`<div class="alert-item ${a.resolved?"resolved":""}"><span class="status-badge status-${a.type==="OVERFLOW"?"FULL":"WARNING"}">${escapeHtml(a.type)}</span><div><strong>${escapeHtml(a.bin_code||"Bin")}</strong><div class="small text-muted">${escapeHtml(a.message)}</div></div>${a.resolved?"<span>Resolved</span>":`<button class="btn btn-sm btn-outline-success resolve-alert" data-id="${a.id}">Resolve</button>`}</div>`).join(""):'<div class="empty-state card">No alerts found</div>';$$(".resolve-alert").forEach(b=>b.addEventListener("click",async()=>{await api(`/api/alerts/${b.dataset.id}/resolve`,{method:"POST"});toast("Alert resolved");load();}));}
  filter.addEventListener("change",load);load();
}

async function initStudent() {
  if (!$("#complaintForm")) return;
  const [blocks,score]=await Promise.all([api("/api/blocks"),api("/api/green-score")]);
  $("#complaintBlock").innerHTML='<option value="">Choose block</option>'+blocks.filter(b=>b.type!=="depot").map(b=>`<option value="${b.id}">${escapeHtml(b.name)}</option>`).join("");
  $("#leaderboard").innerHTML=score.map(s=>`<div class="leader-row"><div class="leader-rank">${s.rank}</div><div><strong>${escapeHtml(s.block_name)}</strong><div class="small text-muted">${s.badge||"Participant"}</div></div><div class="leader-score">${s.score}</div></div>`).join("")||'<div class="empty-state">No leaderboard data</div>';
  $("#complaintForm").addEventListener("submit",async e=>{
    e.preventDefault();
    await api("/api/complaints",{method:"POST",body:JSON.stringify({block_id:Number($("#complaintBlock").value),category:$("#complaintCategory").value,description:$("#complaintDescription").value})});
    toast("Complaint submitted successfully");e.target.reset();
  });
}

async function initAdmin() {
  if (!$("#adminBins")) return;
  const [bins,users,blocks]=await Promise.all([api("/api/bins"),api("/api/admin/users"),api("/api/blocks")]);
  $("#adminBins").innerHTML=bins.map(b=>`<tr><td>${escapeHtml(b.code)}</td><td>${escapeHtml(b.block_name)}</td><td>${b.waste_type}</td><td>${Math.round(b.fill_level)}%</td><td><span class="status-badge status-${b.status}">${b.status}</span></td><td>${Math.round(b.battery_pct)}%</td></tr>`).join("");
  $("#adminUsers").innerHTML=users.map(u=>`<tr><td>${escapeHtml(u.name)}</td><td>${escapeHtml(u.email)}</td><td>${u.role}</td><td>${u.zone_id||"—"}</td></tr>`).join("");
  $("#demoBin").innerHTML=bins.map(b=>`<option value="${b.id}">${escapeHtml(b.code)} · ${escapeHtml(b.block_name)}</option>`).join("");
  $$(".speed-options button").forEach(b=>b.addEventListener("click",async()=>{await api("/api/admin/sim-speed",{method:"POST",body:JSON.stringify({speed:Number(b.dataset.speed)})});toast(`Simulation set to ${b.dataset.speed}×`)}));
  $("#fillDemo").addEventListener("click",async()=>{await api(`/api/admin/simulate-fill/${$("#demoBin").value}`,{method:"POST"});toast("Bin filled to 95% — watch for overflow")});
  $("#exportCsv").addEventListener("click",()=>location.href="/api/report/export?format=csv");
  $("#resetDemo").addEventListener("click",async()=>{if(confirm("Reset all demo data?")){await api("/api/admin/reset",{method:"POST"});toast("Demo data reset");setTimeout(()=>location.reload(),500)}});
}

async function initBins() {
  if (!$("#inventoryGrid")) return;
  const bins=await api("/api/bins");renderBinGrid(bins,{});
  setInterval(async()=>renderBinGrid(await api("/api/bins"),{}),5000);
}

document.addEventListener("DOMContentLoaded",()=>{
  initTheme();
  loadCampusConfig().catch(error=>toast(`Campus settings unavailable: ${error.message}`));
  loadDashboard();
  initMap();
  initRoute();
  initAnalytics();
  initReports();
  initAlerts();
  initStudent();
  initAdmin();
  initBins();
});
