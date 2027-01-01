"use strict";
const D = { now: {}, series: [], events: [], params: [], audit: [], opts: {}, ash: {}, blocks: {} };
const $ = s => document.querySelector(s);
const fmtT = t => new Date(t * 1000).toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit" });
const pFill = cm => { const t = D.plevelTh || {}; if (cm == null || !t.full || !t.empty || t.empty <= t.full) return null; return Math.max(0, Math.min(100, Math.round((t.empty - cm) / (t.empty - t.full) * 100))); };
const fmtDur = sec => { const m = Math.floor(sec / 60), h = Math.floor(m / 60); return h ? (m % 60 ? `${h} h ${m % 60} min` : `${h} h`) : `${m} min`; };
const fmtWhen = t => { const d = new Date(t * 1000), today = new Date().toDateString() === d.toDateString(); return (today ? "dalle " : "dal " + d.toLocaleDateString("it-IT", { day: "numeric", month: "short" }) + " alle ") + fmtT(t); };
const fmtTs = t => new Date(t * 1000).toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
const fmtDay = t => { const d = new Date(t * 1000), today = new Date(); return d.toDateString() === today.toDateString() ? fmtT(t) : d.toLocaleDateString("it-IT", { day: "numeric", month: "short" }) + " " + fmtT(t); };
const nf = (v, d = 0) => v == null ? "—" : (+v).toLocaleString("it-IT", { minimumFractionDigits: d, maximumFractionDigits: d });
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const STATE = { 0: "Spenta", 1: "Spenta (timer)", 2: "Controllo prima dell'accensione", 3: "Preriscaldamento", 4: "Accensione: carica il pellet", 5: "Accensione: controllo fiamma", 6: "Accesa", 9: "Raffreddamento acqua", 10: "Fiamma in spegnimento", 11: "Pulizia automatica del braciere", 12: "Raffreddamento" };
const stateName = s => s == null ? "—" : s > 200 ? "In allarme" : (STATE[s] || "Altro stato");
let preview = null;   // anteprima di un allarme dalla guida

/* ---------- server ---------- */
async function api(path, body) {
  const r = await fetch(path, body === undefined ? { credentials: "same-origin" } :
    { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json", "X-Caldaia": "1" }, body: JSON.stringify(body) });
  if (r.status === 401) { showLogin(); throw new Error("login"); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok && r.status !== 403 && r.status !== 429) throw new Error(j.error || "errore " + r.status);
  if (!r.ok) j.ok = false;
  return j;
}
async function load() {
  const s = await api("/api/state");
  Object.assign(D, s);
  renderAll();
}
async function loadHistory() { D.series = await api("/api/history?h=" + rangeH); }

/* ---------- login ---------- */
function showLogin() { $("#app").classList.add("hidden"); $("#login").classList.remove("hidden"); clearInterval(timer); }
let timer = null;
async function showApp() {
  await load();
  $("#login").classList.add("hidden"); $("#app").classList.remove("hidden");
  clearInterval(timer);
  timer = setInterval(async () => { try { await load(); if (!$("#v-andamento").classList.contains("hidden")) renderHistory(true); } catch (e) {} }, 10000);
}
$("#loginForm").addEventListener("submit", async e => {
  e.preventDefault();
  $("#loginErr").textContent = "";
  try {
    const r = await api("/api/login", { user: $("#u").value, password: $("#p").value });
    if (r.ok) { $("#p").value = ""; showApp(); } else $("#loginErr").textContent = r.error || "Accesso non riuscito.";
  } catch (err) { $("#loginErr").textContent = "Server non raggiungibile."; }
});
$("#logout").onclick = async () => { try { await api("/api/logout", {}); } catch (e) {} location.reload(); };

$("#nav").onclick = e => {
  const b = e.target.closest("button"); if (!b) return; const v = b.dataset.v;
  document.querySelectorAll("#nav button").forEach(x => x.classList.toggle("on", x === b));
  document.querySelectorAll("main > section").forEach(s => s.classList.toggle("hidden", s.id !== "v-" + v));
  if (v === "andamento") renderHistory();
  window.scrollTo(0, 0);
};
function segOn(sel, btn) { document.querySelectorAll(sel + " button").forEach(b => b.classList.toggle("on", b === btn)); }
function toast(msg, ms = 3000) { const t = document.createElement("div"); t.className = "toast"; t.textContent = msg; document.body.appendChild(t); setTimeout(() => t.remove(), ms); }
/* ---------- tado° (sola lettura) ---------- */
const TD_DAY = { MONDAY_TO_SUNDAY: "Tutti i giorni", MONDAY_TO_FRIDAY: "Lunedì–venerdì", SATURDAY: "Sabato", SUNDAY: "Domenica", MONDAY: "Lunedì", TUESDAY: "Martedì", WEDNESDAY: "Mercoledì", THURSDAY: "Giovedì", FRIDAY: "Venerdì" };
const TD_DEV = { IB01: "Internet Bridge", RU01: "Termostato Intelligente", RU02: "Termostato Intelligente", BU01: "Ricevitore estensione", BR02: "Ricevitore wireless", VA01: "Testina termostatica", VA02: "Testina termostatica", WR02: "Sensore temperatura" };
const isoT = s => s ? Math.floor(Date.parse(s) / 1000) : null;
const tdRoom = () => ((D.tado || {}).rooms || [])[0];
function tadoTile() {
  const t = D.tado || {}, r = tdRoom();
  if (!t.enabled) return "";
  if (!r) return `<div class="tile"><div class="k">🌡️ Termostato tado°</div><div class="v" style="font-size:22px">${t.connected ? "In attesa" : "Non collegato"}</div><div class="s">${esc(t.error || "prima lettura in corso")}</div></div>`;
  const stale = t.roomsAt && Date.now() / 1000 - t.roomsAt > 50 * 60;
  const target = r.power === "OFF" ? "riscaldamento spento" : r.target != null ? `chiede ${nf(r.target, 1)} °C${r.manual ? " (manuale)" : ""}` : "—";
  return `<div class="tile"><div class="k">🌡️ Termostato tado°</div><div class="v num">${nf(r.temp, 1)}<small> °C</small>${r.hum != null ? `<small style="margin-left:10px">💧 ${nf(r.hum)} %</small>` : ""}</div>
    <div class="s">${esc(target)}${r.link && r.link !== "ONLINE" ? " · ⚠️ termostato non collegato" : ""}</div>
    <div class="s" style="font-size:12px">${stale ? "⚠️ " : ""}letto ${t.roomsAt ? fmtDay(Math.floor(t.roomsAt)) : "—"}${r.tempAt ? " · misura delle " + fmtT(isoT(r.tempAt)) : ""}</div></div>`;
}
let tdDraft = null, tdBusy = false;
const tdUntilTxt = v => v === "next" ? "fino al prossimo cambio del programma" : v === "manual" ? "finché non torni al programma" : `per ${fmtDur(+v * 60)}`;
const tdUntilBody = v => v === "next" || v === "manual" ? { until: v } : { until: "timer", minutes: +v };
function tdShow() { $("#tdVal").textContent = tdDraft == null ? "—" : nf(tdDraft, 1) + " °C"; }
function renderTadoCtl() {
  const t = D.tado || {}, r = tdRoom();
  $("#tadoCtl").classList.toggle("hidden", !(t.enabled && t.connected && r));
  if (!r) return;
  if (tdDraft == null) tdDraft = r.target ?? 20;
  const ov = r.overlay;
  const end = ov ? (ov.until === "MANUAL" ? "finché non torni al programma" : ov.expiry ? "fino alle " + fmtDay(isoT(ov.expiry)) : "") : "";
  $("#tdNow").innerHTML = `<span class="td-line"><span class="dot" style="background:var(${r.power === "OFF" ? "--text-2" : "--good"})"></span>` +
    `${r.power === "OFF" ? "tado° spento" : `tado° chiede ${nf(r.target, 1)} °C`}</span><small class="muted" style="font-weight:500">${r.manual ? `manuale, ${esc(end)}` : "segue il programma"}</small>`;
  $("#tdResume").disabled = !r.manual;
  tdShow();
}
async function tdSend(body) {
  if (tdBusy) return; tdBusy = true;
  toast("Invio a tado°…", 2500);
  try { const r = await api("/api/tado", body); toast(r.info || (r.ok ? "Fatto" : "Non riuscito"), 5000); await load(); }
  catch (e) { toast("Errore: " + e.message, 5000); }
  finally { tdBusy = false; }
}
const TD_WARN = "tado° comanda la caldaia con il contatto del termostato: può accenderla o spegnerla.";
$("#tdMinus").onclick = () => { tdDraft = Math.max(5, (tdDraft ?? 20) - 0.5); tdShow(); };
$("#tdPlus").onclick = () => { tdDraft = Math.min(25, (tdDraft ?? 20) + 0.5); tdShow(); };
$("#tdSet").onclick = () => { const u = $("#tdUntil").value, r = tdRoom() || {};
  ask("Cambiare la temperatura di tado°?", `${r.power === "OFF" ? "spento" : nf(r.target, 1) + " °C"} → ${nf(tdDraft, 1)} °C`, `${tdUntilTxt(u)}. ${TD_WARN}`,
    () => tdSend({ action: "set", temp: tdDraft, ...tdUntilBody(u) })); };
$("#tdOff").onclick = () => { const u = $("#tdUntil").value;
  ask("Spegnere tado°?", "→ spento", `${tdUntilTxt(u)}. Con tado° spento il termostato non chiede calore e la caldaia si spegne.`,
    () => tdSend({ action: "off", ...tdUntilBody(u) })); };
$("#tdResume").onclick = () => ask("Tornare al programma orario?", "manuale → programma", `tado° riprende il programma orario. ${TD_WARN}`,
  () => tdSend({ action: "resume" }));
function renderTado() {
  const box = $("#tadoBox"); if (!box) return;
  const t = D.tado || {};
  if (!t.enabled) { box.innerHTML = `<p class="muted">Integrazione disattivata nella configurazione del server.</p>`; return; }
  const r = tdRoom();
  const devs = (t.devices || []).map(d => `<tr><td>${esc(TD_DEV[d.type] || d.type)}</td><td>${d.online ? "🟢 collegato" : "🔴 non collegato"}${d.since ? `<div class="muted" style="font-size:12px">dal ${fmtDay(isoT(d.since))}</div>` : ""}</td><td>${d.battery ? (d.battery === "NORMAL" ? "buone" : "⚠️ " + esc(d.battery)) : "—"}</td><td class="num">${esc(d.fw || "—")}</td><td>${d.pairing ? "attivo" : d.type && d.type.startsWith("IB") ? "no" : ""}</td></tr>`).join("");
  const sch = Object.values(t.schedule || {})[0];
    const blocks = sch ? sch.blocks.map(b => `<tr><td>${esc(TD_DAY[b.day] || b.day)}</td><td class="num">${b.start}–${b.end === "00:00" ? "24:00" : b.end}</td><td class="r num">${b.power === "OFF" ? "spento" : nf(b.temp, 1) + " °C"}</td></tr>`).join("") : "";
  box.innerHTML = `
    ${!t.connected ? `<p><b>Non collegato.</b> Sul server: <code>sudo -u caldaia python3 /opt/caldaia/app.py tado-accedi</code></p>` : ""}
    ${t.error && t.connected ? `<p style="color:var(--warning)">⚠️ ${esc(t.error)}</p>` : ""}
    ${r ? `<div style="font-weight:600;margin:6px 0">Stanza</div><div class="tablewrap" style="margin-bottom:12px"><table><thead><tr><th>Voce</th><th>Valore</th></tr></thead><tbody>
      <tr><td>Nome</td><td>${esc(r.name)}</td></tr>
      <tr><td>Temperatura / umidità</td><td class="num">${nf(r.temp, 1)} °C / ${r.hum != null ? nf(r.hum) + " %" : "—"}</td></tr>
      <tr><td>Impostazione</td><td>${r.power === "OFF" ? "spento" : nf(r.target, 1) + " °C"}${r.manual ? " · manuale" : " · da programma"}</td></tr>
      <tr><td>Richiesta di calore tado°</td><td class="num">${r.heating != null ? nf(r.heating) + " %" : "—"}</td></tr>
      <tr><td>Casa / fuori casa</td><td>${r.mode === "AWAY" ? "fuori casa" : r.mode === "HOME" ? "in casa" : esc(r.mode || "—")}</td></tr>
      <tr><td>Prossimo cambio</td><td>${r.next && r.next.start ? fmtDay(isoT(r.next.start)) + " → " + (r.next.power === "OFF" ? "spento" : nf(r.next.temp, 1) + " °C") : "—"}</td></tr>
    </tbody></table></div>` : ""}
    ${devs ? `<div style="font-weight:600;margin:6px 0">Dispositivi</div><div class="tablewrap" style="margin-bottom:12px"><table><thead><tr><th>Dispositivo</th><th>Stato</th><th>Batterie</th><th>Firmware</th><th>Abbinamento</th></tr></thead><tbody>${devs}</tbody></table></div>` : ""}
    ${blocks ? `<div style="font-weight:600;margin:6px 0">Programma orario</div><div class="tablewrap" style="margin-bottom:12px;max-height:360px"><table><thead><tr><th>Giorni</th><th>Orario</th><th class="r">Temperatura</th></tr></thead><tbody>${blocks}</tbody></table></div>` : ""}
    <p class="muted" style="font-size:13px;margin:0">Prossima lettura tra circa ${t.interval || 20} minuti: più spesso quando avanzano richieste, e subito quando il termostato accende o spegne la caldaia (dispositivi ogni 6 ore, programma una volta al giorno) per restare sotto il limite di tado° di 100 richieste al giorno · oggi ${t.usedToday ?? 0} di ${t.maxPerDay ?? "—"}${t.rate && t.rate.rimaste != null ? ` · tado° ne conta ancora ${t.rate.rimaste}` : ""}.</p>`;
}
function renderAll() {
  const off = $("#offline");
  off.classList.toggle("hidden", !!D.now.online);
  off.textContent = D.now.t ? `⚠️ Nessun dato dalla caldaia dalle ${fmtDay(D.now.t)}: valori non aggiornati.` : "⚠️ In attesa dei primi dati dalla caldaia…";
  renderHome(); renderAvvisi(); renderSettings(); renderTado(); renderTadoCtl();
}

/* ---------- ADESSO ---------- */
const recentWarnings = mins => D.events.filter(e => e.sev === "warning" && e.t > Date.now() / 1000 - mins * 60);
const alarmFor = code => ALARMS.find(a => a.code === code);
function verdict() {
  const n = D.now;
  if (preview) return { cls: "critical", icon: preview.icon, title: preview.title, text: preview.what, steps: preview.todo };
  if (!n.online) return { cls: "warning", icon: "📶", title: "Caldaia non raggiungibile", text: "Non arrivano dati. Può essere mancata la corrente o internet di casa.", steps: ["Controlla che in casa ci sia corrente.", "Controlla che il router di casa sia acceso.", "Se la caldaia è accesa e funziona, non serve fare altro: i dati torneranno da soli."] };
  if (n.status > 200) {
    const a = alarmFor(n.status);
    return a ? { cls: "critical", icon: a.icon, title: a.title, text: a.what, steps: a.todo }
      : { cls: "critical", icon: "🚨", title: "Allarme della caldaia", text: `Codice ${n.status}. Guarda cosa scrive il pannello della caldaia.`, steps: ["Leggi il codice sul pannello e cercalo nella Guida agli allarmi."] };
  }
  const bl = Object.entries(D.blocks || {});
  if (bl.length) return { cls: "critical", icon: "⛔", title: "Serve un tuo controllo", text: bl.map(([, b]) => b.text).join(" "), unblock: bl.map(([k]) => k) };
  if (n.status === 0 || n.status === 1) return { cls: "warning", icon: "⏸️", title: "Spenta", text: "La caldaia è spenta. Puoi riaccenderla da Impostazioni." };
  if (n.status !== 6 && n.status !== 11) return { cls: "warning", icon: "⏳", title: stateName(n.status), text: "La caldaia sta cambiando fase. Non serve fare nulla." };
  const irr = recentWarnings(60).filter(e => e.kind === "t3drop").length;
  if (irr >= 4) return { cls: "warning", icon: "🔥", title: "Funziona, ma la fiamma è irregolare",
    text: `Nell'ultima ora la fiamma si è abbassata e ripresa ${irr} volte. La caldaia scalda lo stesso, ma rende meno.`,
    steps: ["Alla prossima occasione, a caldaia spenta e fredda, pulisci il braciere e libera i fori.", "Controlla che lo sportello chiuda bene."] };
  return { cls: "good", icon: "✅", title: "Tutto a posto", text: `La caldaia è accesa e scalda a potenza ${n.pwr}.` };
}
function renderHome() {
  const n = D.now, v = verdict();
  const water = n.t1 != null && n.setT ? Math.max(0, Math.min(100, (n.t1 - 20) / (n.setT - 20) * 100)) : 0;
  $("#v-casa").innerHTML = `
    <div class="hero ${v.cls}">
      <div class="big" aria-hidden="true">${v.icon}</div>
      <div>
        <h2>${esc(v.title)}</h2><p>${esc(v.text)}</p>
        ${v.steps ? `<div style="margin-top:10px;font-weight:600">Cosa fare</div><ol>${v.steps.map(s => `<li>${esc(s)}</li>`).join("")}</ol>` : ""}
        ${preview ? `<button class="btn" id="clearSim">Chiudi l'anteprima</button>` : ""}
        ${v.unblock ? `<button class="btn" id="unblock">Ho controllato e sistemato</button>` : ""}
      </div>
    </div>
    <div class="tiles">
      <div class="tile"><div class="k">💧 Acqua dei termosifoni</div><div class="v num">${nf(n.t1)}<small> °C</small></div><div class="s">obiettivo ${n.setT ?? "—"} °C</div><div class="gauge"><i style="width:${water}%"></i></div></div>
      <div class="tile"><div class="k">🔥 Fiamma</div><div class="v">${stateName(n.status)}</div><div class="s">potenza ${n.pwr ?? "—"} di 5</div><div class="dots5">${[1,2,3,4,5].map(i => `<span class="${i <= n.pwr ? "on" : ""}"></span>`).join("")}</div></div>
      <div class="tile"><div class="k">⏱️ Accesa da</div>${(() => { const r = D.runtime || {}, now = Date.now() / 1000;
        const tot = `oggi ${fmtDur(r.todayS || 0)} di lavoro in tutto`;
        if (!r.onSince) return `<div class="v" style="font-size:22px">Spenta</div><div class="s">${tot}</div>`;
        return `<div class="v num">${r.onSinceExact ? "" : "<small>oltre </small>"}${fmtDur(now - r.onSince)}</div><div class="s">${r.onSinceExact ? fmtWhen(r.onSince) : "da prima che l'app iniziasse a registrare"} · ${tot}</div>`; })()}</div>
      ${tadoTile()}
      <div class="tile"><div class="k">🏠 Stanza</div><div class="v num">${nf(n.t5, 1)}<small> °C</small></div><div class="s">sonda ambiente</div></div>
      <div class="tile"><div class="k">🌡️ Termostato</div>${n.thermo == null ? `<div class="v" style="font-size:22px">In verifica</div><div class="s">l'app sta imparando a leggerlo</div>` : `<div class="v" style="font-size:22px">${n.thermo ? "Chiede calore" : "Soddisfatto"}</div><div class="s">${n.thermo ? "la caldaia deve scaldare" : "la casa è in temperatura"}</div>`}</div>
      <div class="tile"><div class="k">🪵 Pellet</div>${D.pelletRate != null ? `<div class="v num">${nf(D.pelletRate, 1)}<small> kg/ora</small></div><div class="s">media delle ultime ore</div>` : `<div class="v" style="font-size:22px">Sto misurando</div><div class="s">serve almeno un'ora di dati</div>`}</div>
      <div class="tile"><div class="k">🪣 Serbatoio pellet</div>${pFill(n.plevel) == null ? `<div class="v" style="font-size:22px">—</div><div class="s">sensore non letto</div>` : `<div class="v num">${pFill(n.plevel)}<small> %</small></div><div class="s">${n.plevel >= (D.plevelTh.low ?? 1e9) ? "livello basso: carica il serbatoio" : "sensore a " + n.plevel + " cm dal pellet"}</div><div class="gauge"><i style="width:${pFill(n.plevel)}%;background:var(${n.plevel >= (D.plevelTh.low ?? 1e9) ? "--warning" : "--good"})"></i></div>`}</div>
      <div class="tile"><div class="k">🧹 Cassetto cenere</div>${ashPct() == null ? `<div class="v" style="font-size:22px">Da tarare</div><div class="s">vai in Impostazioni</div>` : `<div class="v num">${Math.round(ashPct())}<small> %</small></div><div class="gauge"><i style="width:${ashPct()}%;background:var(${ashPct() >= 85 ? "--warning" : "--good"})"></i></div>`}</div>
    </div>
    <details class="tech" ${localStorage.techOpen === "1" ? "open" : ""} ontoggle="localStorage.techOpen = this.open ? 1 : 0"><summary>Dettagli tecnici</summary><div class="techgrid">
      <div><span>Aggiornato</span>${n.t ? fmtTs(n.t) : "—"}</div>
      <div><span>Codice stato</span>${n.status ?? "—"}</div>
      <div><span>Scritta sul pannello</span>${esc(n.display ?? "—")}${(() => { const m = /^\s*(\d+)°(\d)\s+(\d+)°\s*$/.exec(n.display || ""); return m ? `<div class="muted" style="font-size:13px">acqua ${m[1]} °C · potenza ${m[2]} · fumi ${m[3]} °C</div>` : ""; })()}</div>
      <div><span>Acqua T01 / T02</span>${nf(n.t1, 1)} / ${nf(n.t2, 1)} °C</div>
      <div><span>Fumi T03</span>${nf(n.t3)} °C</div>
      <div><span>Tiraggio deltaP</span>${nf(n.dp)} (obiettivo ${n.dp_target ?? "—"} ±${n.dp_tol}%)</div>
      <div><span>Ventola fumi</span>${nf(n.rpm)} giri/min</div>
      <div><span>Coclea</span>${nf(n.feeder_s, 1)} s accesa per ogni ciclo di carico</div>
      <div><span>Pellet bruciato in tutto</span>${n.pellet == null ? "—" : nf(n.pellet) + " kg"}<div class="muted" style="font-size:12px">contato dalla centralina</div></div>
      <div><span>Sensore serbatoio</span>${n.plevel ?? "—"} cm dal pellet</div>
      ${(() => { const b = (n.io || "").split(" ").map(h => parseInt(h, 16)); if (!n.io) return "";
        const nm = x => esc(ioName(x.key).replace(/^[io]0\d · /, "")), on = x => !!(b[x.byte] & x.bit);
        const outs = IO.filter(x => x.kind === "out" && on(x)).map(nm).join(", ") || "nessuna";
        const ins = IO.filter(x => x.say).map(x => esc(on(x) ? x.say[0] : x.say[1])).join("<br>");
        return `<div><span>Cosa è acceso adesso</span>${outs}</div><div><span>Segnali che la caldaia riceve</span>${ins}</div>`; })()}
    </div>${(() => { const c = D.counters; if (!c) return "";
      const d = m => m == null ? "—" : fmtDur(m * 60);
      return `<div style="font-weight:600;font-size:14px;margin-top:4px">Contatori della centralina</div><div class="techgrid">
      <div><span>Accensioni</span>${nf(c.ignitions)}</div>
      <div><span>Accensioni fallite</span>${nf(c.ignFail)}</div>
      <div><span>Surriscaldamenti</span>${nf(c.overTemp)}</div>
      <div><span>Tempo a fiamma accesa</span>${d(c.heatMin)}<div class="muted" style="font-size:12px">ore in cui ha scaldato</div></div>
      <div><span>Tempo in funzione</span>${d(c.powerMin)}<div class="muted" style="font-size:12px">comprese accensione e spegnimento</div></div>
      <div><span>Dall'ultima manutenzione</span>${d(c.serviceMin)}<div class="muted" style="font-size:12px">ore di fiamma dall’ultimo azzeramento del tecnico</div></div>
      </div>
      <p class="muted" style="font-size:12px;margin:0 0 12px">Letti dalla centralina; il significato viene dal codice pubblico Palazzetti. Se sono bassi, la centralina è stata azzerata di recente (per esempio in manutenzione).</p>`; })()}</details>`;
  const c = $("#clearSim"); if (c) c.onclick = () => { preview = null; renderAll(); };
  const u = $("#unblock"); if (u) u.onclick = () => ask("Hai controllato?", "✔", "Conferma solo se hai svuotato il braciere o il cassetto e la caldaia è a posto. Il riavvio automatico tornerà attivo.", async () => { for (const k of v.unblock) await api("/api/unblock", { key: k }); load(); });
}

/* ---------- ANDAMENTO ---------- */
const CHARTS = [
  { title: "Temperatura dell'acqua", sub: "°C · la linea tratteggiata è l'obiettivo", unit: "°C", dec: 1, target: () => D.now.setT, targetLabel: "obiettivo", series: [{ k: "t1", name: "Acqua", c: "--series-1" }] },
  { title: "Temperatura dei fumi", sub: "°C · quando scende di colpo la fiamma si è abbassata", unit: "°C", dec: 0, series: [{ k: "t3", name: "Fumi", c: "--series-1" }] },
  { title: "Pellet nel serbatoio", sub: "% · letto dal sensore a ultrasuoni; 100 = soglia di pieno, 0 = soglia di vuoto. Confrontalo con i fumi qui sopra", unit: "%", dec: 0, target: () => pFill((D.plevelTh || {}).low), targetLabel: "livello basso", series: [{ k: "pfill", name: "Serbatoio", c: "--series-1" }] },
  { title: "Regolarità della fiamma", sub: "tiraggio misurato e obiettivo che la centralina si dà · quando il misurato salta sopra l'obiettivo la centralina rallenta la ventola", unit: "", dec: 0, series: [{ k: "dp", name: "Tiraggio misurato", c: "--series-1" }, { k: "dpt", name: "Obiettivo", c: "--series-2" }] },
  { title: "Ventola fumi", sub: "giri al minuto · circa 2.830 è il massimo: se resta lì la ventola non ha più margine", unit: "giri", dec: 0, series: [{ k: "rpm", name: "Ventola", c: "--series-1" }] },
  { title: "Temperatura della stanza", sub: "°C", unit: "°C", dec: 1, series: [{ k: "t5", name: "Stanza", c: "--series-1" }] },
];
let rangeH = 3, viewMode = "chart";
$("#range").onclick = e => { if (e.target.dataset.h == null) return; rangeH = +e.target.dataset.h; segOn("#range", e.target); renderHistory(); };
$("#viewmode").onclick = e => { if (!e.target.dataset.m) return; viewMode = e.target.dataset.m; segOn("#viewmode", e.target); renderHistory(); };
async function renderHistory(quiet) {
  if (viewMode !== "analysis") try { await loadHistory(); } catch (e) { return; }
  const pts = D.series;
  pts.forEach(p => p.pfill = pFill(p.plevel));
  $("#histCharts").classList.toggle("hidden", viewMode !== "chart");
  $("#histTable").classList.toggle("hidden", viewMode !== "table");
  $("#anBox").classList.toggle("hidden", viewMode !== "analysis");
  if (viewMode === "analysis") { if (!quiet || !AN || Date.now() - anAt > 120000) loadAnalysis(); return; }
  if (pts.length < 2) { $("#histCharts").innerHTML = `<div class="card"><p class="muted">Non ci sono ancora abbastanza dati per questo periodo.</p></div>`; $("#histTable").innerHTML = ""; return; }
  if (viewMode === "table") return renderHistTable(pts);
  const box = $("#histCharts"); box.innerHTML = "";
  const strip = document.createElement("div"); strip.className = "card"; strip.style.gridColumn = "1 / -1";
  strip.innerHTML = `<h3>Com'è andata</h3><div class="sub">ogni tratto è un periodo: acceso, pulizia del braciere, fiamma irregolare, spento</div>`;
  const s = document.createElement("div"); s.className = "strip";
  const warnT = D.events.filter(e => e.sev === "warning").map(e => e.t);
  const segs = [];
  const step = pts[1].t - pts[0].t;
  pts.forEach(p => {
    const irr = warnT.some(t => Math.abs(t - p.t) < 90);
    const key = p.status > 200 ? "alarm" : p.status === 0 || p.status === 1 ? "off" : p.status === 11 ? "clean" : irr ? "irr" : p.status === 6 ? "ok" : "other";
    const last = segs[segs.length - 1];
    if (last && last.key === key && p.t - last.end < 4 * step) last.end = p.t + step; else segs.push({ key, start: p.t, end: p.t + step, pwr: p.pwr });
  });
  const COL = { ok: ["--good", "Accesa, regolare"], irr: ["--warning", "Fiamma irregolare"], clean: ["--series-1", "Pulizia braciere"], off: ["--line", "Spenta"], alarm: ["--critical", "Allarme"], other: ["--text-2", "Accensione / spegnimento"] };
  s.innerHTML = segs.map(g => `<div title="${fmtT(g.start)}–${fmtT(g.end)} · ${COL[g.key][1]} · potenza ${g.pwr ?? "—"}" style="flex:${g.end - g.start};background:var(${COL[g.key][0]})"></div>`).join("");
  strip.appendChild(s);
  const used = [...new Set(segs.map(g => g.key))];
  strip.insertAdjacentHTML("beforeend", `<div class="legend">${used.map(k => `<span><i class="area" style="background:var(${COL[k][0]})"></i>${COL[k][1]}</span>`).join("")}${D.events.filter(e => e.kind === "power" && e.t >= pts[0].t).map(e => `<span>${fmtT(e.t)}: ${esc(e.title.toLowerCase())}</span>`).join("")}</div>`);
  box.appendChild(strip);
  CHARTS.forEach(cfg => box.appendChild(lineChart(cfg, pts)));
}
function lineChart(cfg, pts) {
  const card = document.createElement("div"); card.className = "card";
  const legend = cfg.series.length > 1 ? `<div class="legend">${cfg.series.map(s => `<span><span class="dot" style="background:var(${s.c})"></span>${esc(s.name)}</span>`).join("")}</div>` : "";
  card.innerHTML = `<h3>${cfg.title}</h3><div class="sub">${cfg.sub}</div>${legend}<div class="chart"><svg></svg><div class="tip hidden"></div></div>`;
  const svg = card.querySelector("svg"), tip = card.querySelector(".tip"), wrap = card.querySelector(".chart");
  const draw = () => {
    const W = wrap.clientWidth || 500, H = svg.clientHeight || 190, m = { l: 40, r: 10, t: 10, b: 22 };
    const vals = []; cfg.series.forEach(s => pts.forEach(p => p[s.k] != null && vals.push(p[s.k])));
    const band = cfg.band && cfg.band(), target = cfg.target && cfg.target();
    if (band) vals.push(...band); if (target) vals.push(target);
    if (!vals.length) return;
    let lo = Math.min(...vals), hi = Math.max(...vals); const pad = (hi - lo) * .08 || 1; lo -= pad; hi += pad;
    const ticks = niceTicks(lo, hi, 4); lo = Math.min(lo, ticks[0]); hi = Math.max(hi, ticks[ticks.length - 1]);
    const t0 = pts[0].t, t1 = pts[pts.length - 1].t;
    const X = t => m.l + (t - t0) / (t1 - t0 || 1) * (W - m.l - m.r), Y = v => m.t + (hi - v) / (hi - lo) * (H - m.t - m.b);
    let g = "";
    const tdec = ticks.length > 1 && ticks[1] - ticks[0] < 1 ? 1 : 0;   // passo 0,5: senza decimali due righe avrebbero la stessa etichetta
    ticks.forEach(v => g += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--grid)"/><text x="${m.l - 6}" y="${Y(v) + 4}" text-anchor="end">${nf(v, tdec)}</text>`);
    const st = [600, 900, 1800, 3600, 7200, 10800, 21600].find(s => (t1 - t0) / s <= 6) || 21600;
    for (let t = Math.ceil(t0 / st) * st; t <= t1; t += st) g += `<text x="${X(t)}" y="${H - 4}" text-anchor="middle">${fmtT(t)}</text>`;
    if (band) g += `<rect x="${m.l}" width="${W - m.l - m.r}" y="${Y(band[1])}" height="${Y(band[0]) - Y(band[1])}" fill="var(--band)"/>`;
    if (target) g += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(target)}" y2="${Y(target)}" stroke="var(--text-2)" stroke-dasharray="4 4"/><text x="${W - m.r}" y="${Y(target) - 5}" text-anchor="end">${cfg.targetLabel} ${target}</text>`;
    const gapMax = Math.max(180, 4 * ((t1 - t0) / pts.length));
    cfg.series.forEach(s => {
      let d = "", prev = null;
      pts.forEach(p => { if (p[s.k] == null) return; d += (prev && p.t - prev.t <= gapMax ? "L" : "M") + X(p.t).toFixed(1) + " " + Y(p[s.k]).toFixed(1); prev = p; });
      g += `<path d="${d}" fill="none" stroke="var(${s.c})" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
    });
    g += `<line class="xh" y1="${m.t}" y2="${H - m.b}" stroke="var(--text-2)" visibility="hidden"/>`;
    cfg.series.forEach((s, i) => g += `<circle class="hp${i}" r="4.5" fill="var(${s.c})" stroke="var(--surface)" stroke-width="2" visibility="hidden"/>`);
    g += `<rect class="hit" x="${m.l}" y="0" width="${W - m.l - m.r}" height="${H}" fill="transparent"/>`;
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.innerHTML = g;
    const hit = svg.querySelector(".hit"), xh = svg.querySelector(".xh");
    const move = ev => {
      const r = svg.getBoundingClientRect(), x = (ev.touches ? ev.touches[0].clientX : ev.clientX) - r.left;
      const t = t0 + (x - m.l) / (W - m.l - m.r) * (t1 - t0);
      let best = pts[0]; for (const p of pts) if (Math.abs(p.t - t) < Math.abs(best.t - t)) best = p;
      xh.setAttribute("x1", X(best.t)); xh.setAttribute("x2", X(best.t)); xh.setAttribute("visibility", "visible");
      cfg.series.forEach((s, i) => { const c = svg.querySelector(".hp" + i); if (best[s.k] == null) return c.setAttribute("visibility", "hidden"); c.setAttribute("cx", X(best.t)); c.setAttribute("cy", Y(best[s.k])); c.setAttribute("visibility", "visible"); });
      tip.innerHTML = `<b>${fmtT(best.t)} · ${best.status === 6 ? "potenza " + best.pwr : stateName(best.status).toLowerCase()}</b>` + cfg.series.map(s => `<div class="row"><span class="dot" style="background:var(${s.c})"></span>${s.name} <span class="num">${nf(best[s.k], cfg.dec)} ${cfg.unit}</span></div>`).join("");
      tip.classList.remove("hidden");
      tip.style.left = (X(best.t) + 12 + tip.offsetWidth > W ? X(best.t) - tip.offsetWidth - 12 : X(best.t) + 12) + "px"; tip.style.top = "4px";
    };
    const leave = () => { tip.classList.add("hidden"); xh.setAttribute("visibility", "hidden"); svg.querySelectorAll("circle").forEach(c => c.setAttribute("visibility", "hidden")); };
    hit.addEventListener("mousemove", move); hit.addEventListener("touchmove", move, { passive: true }); hit.addEventListener("mouseleave", leave); hit.addEventListener("touchend", leave);
  };
  requestAnimationFrame(draw); new ResizeObserver(() => requestAnimationFrame(draw)).observe(wrap);
  return card;
}
function niceTicks(lo, hi, n) {
  const raw = (hi - lo) / n, mag = Math.pow(10, Math.floor(Math.log10(raw))), st = [1, 2, 2.5, 5, 10].map(x => x * mag).find(x => x >= raw);
  const out = []; for (let v = Math.ceil(lo / st) * st; v <= hi + 1e-9; v += st) out.push(+v.toFixed(6)); return out;
}
function renderHistTable(pts) {
  $("#histTable").innerHTML = `<table><thead><tr><th>Ora</th><th>Stato</th><th class="r">Potenza</th><th class="r">Acqua °C</th><th class="r">Fumi °C</th><th class="r">Stanza °C</th><th class="r">Tiraggio</th><th class="r">Obiettivo</th><th class="r">Ventola giri</th><th class="r">Serbatoio %</th></tr></thead><tbody>${pts.slice().reverse().map(p => `<tr><td class="num">${fmtTs(p.t)}</td><td>${stateName(p.status)}</td><td class="r num">${p.pwr ?? "—"}</td><td class="r num">${nf(p.t1, 1)}</td><td class="r num">${nf(p.t3)}</td><td class="r num">${nf(p.t5, 1)}</td><td class="r num">${nf(p.dp)}</td><td class="r num">${nf(p.dpt)}</td><td class="r num">${nf(p.rpm)}</td><td class="r num">${nf(p.pfill)}</td></tr>`).join("")}</tbody></table>`;
}

/* ---------- AVVISI ---------- */
const SEVNAME = { critical: "Allarme", warning: "Da controllare", info: "Informazione" };
const ICON = { dp: "🔥", t3drop: "🔥", status: "🔥", power: "⚙️", gap: "📶", offline: "📶", online: "📶", alarm: "🚨", flame: "🪣", off: "⏸️", power_cut: "⚡", restart: "🔁", restart_block: "⛔", ash: "🧹" };
$("#avTab").onclick = e => { const t = e.target.dataset.t; if (!t) return; segOn("#avTab", e.target); $("#avOggi").classList.toggle("hidden", t !== "oggi"); $("#avGuida").classList.toggle("hidden", t !== "guida"); };
$("#clearEvents").onclick = () => ask("Cancella notifiche", "Tutti gli avvisi e gli allarmi mostrati finora spariscono dall'elenco",
  "Restano salvati per le analisi. Se la caldaia è ancora in allarme, lo vedi comunque nella pagina «Adesso».",
  async () => { const r = await api("/api/events/clear", {}); toast(r.ok ? "Notifiche cancellate" : (r.info || "Non riuscito")); load(); }, "Cancella");
function renderAvvisi() {
  const day = Date.now() / 1000 - 86400;
  const crit = D.events.filter(e => e.sev === "critical" && e.t > day);
  const badge = $("#badge"); badge.textContent = crit.length || ""; badge.classList.toggle("hidden", !crit.length);
  $("#clearEvents").disabled = !D.events.length;
  const groups = {};
  D.events.filter(e => e.t > day).forEach(e => { (groups[e.title] = groups[e.title] || []).push(e); });
  const drops = D.events.filter(e => e.kind === "t3drop" && e.t > day).length;
  $("#avOggi").innerHTML = `
    ${Object.keys(groups).length ? `<h2 style="margin-top:0">Ultime 24 ore</h2><div class="group-sum">${Object.entries(groups).map(([k, v]) => `<div><span>${ICON[v[0].kind] || "•"} ${esc(k)}</span><b class="num">${v.length} ${v.length === 1 ? "volta" : "volte"}</b></div>`).join("")}</div>` : `<p class="muted">Nelle ultime 24 ore non è successo niente di particolare.</p>`}
    ${crit.length ? "" : `<p class="muted">Nessun allarme nelle ultime 24 ore.${drops ? ` La fiamma però si è abbassata ${drops} volte: alla prossima pulizia controlla bene il braciere.` : ""}</p>`}
    <h2>Elenco (ultimi 7 giorni)</h2>
    <div class="evlist">${D.events.slice().reverse().slice(0, 200).map(e => `
      <div class="ev ${e.sev}"><div class="ico" aria-hidden="true">${ICON[e.kind] || "•"}</div><div>
        <div class="t">${esc(e.title)}</div><div class="d">${esc(e.detail)}</div>
        <div class="meta"><span class="sev ${e.sev}">${SEVNAME[e.sev]}</span><span class="num">${fmtDay(e.t)}</span>${e.tech ? `<span>${esc(e.tech)}</span>` : ""}</div>
      </div></div>`).join("") || `<p class="muted">Ancora nessun evento.</p>`}</div>`;
  $("#avGuida").innerHTML = `<p class="muted" style="margin-top:0">Cosa vuol dire ogni allarme e cosa fare. Se un allarme compare, lo trovi anche nella pagina «Adesso». «Anteprima» mostra come appare, senza toccare la caldaia.</p>
    <div class="evlist">${ALARMS.map((a, i) => alarmCard(a, i)).join("")}</div>`;
  document.querySelectorAll("[data-sim]").forEach(b => b.onclick = () => { preview = ALARMS[+b.dataset.sim]; renderAll(); document.querySelector('#nav button[data-v="casa"]').click(); });
}
function alarmCard(a, i) {
  return `<div class="ev ${a.sev}"><div class="ico" aria-hidden="true">${a.icon}</div><div>
    <div class="t">${esc(a.title)}</div><div class="d">${esc(a.what)}</div>
    ${a.detect ? `<div class="d" style="margin-top:6px;font-size:14px">🔎 Come lo riconosce l'app: ${esc(a.detect)}</div>` : ""}<div style="margin-top:8px;font-weight:600;font-size:15px">Cosa fare</div><ol>${a.todo.map(s => `<li>${esc(s)}</li>`).join("")}</ol>
    <div class="meta"><span class="sev ${a.sev}">${SEVNAME[a.sev]}</span>${a.display !== "—" ? `<span>sul pannello: ${a.display}</span>` : ""}${a.verified ? "" : `<span class="tag" title="Significato preso dai manuali Palazzetti, non ancora visto su questa caldaia">da verificare</span>`}
    <button class="btn" data-sim="${i}" style="padding:4px 10px;font-size:13px">Anteprima</button></div>
  </div></div>`;
}

/* ---------- IMPOSTAZIONI ---------- */
let tDraft = null, paramsEditable = false, busy = false;
const isOn = () => D.now.status != null && D.now.status !== 0 && D.now.status !== 1 && D.now.status < 200;
async function send(body, okMsg) {
  if (busy) return; busy = true;
  toast("Invio alla caldaia…", 2500);
  try {
    const r = await api("/api/cmd", body);
    toast(r.ok ? okMsg : (r.info || "Non riuscito"), 4500);
    await load();
    return r;
  } catch (e) { toast("Errore: " + e.message, 4500); }
  finally { busy = false; }
}
function renderSettings() {
  const o = D.opts;
  $("#onoffState").innerHTML = isOn() ? `<span class="dot" style="background:var(--good)"></span>Accesa` : D.now.status > 200 ? `<span class="dot" style="background:var(--critical)"></span>In allarme` : `<span class="dot" style="background:var(--text-2)"></span>Spenta`;
  const ob = $("#onoffBtn"); ob.textContent = isOn() ? "Spegni" : "Accendi"; ob.className = "btn big " + (isOn() ? "danger" : "go");
  ob.onclick = () => isOn()
    ? ask("Spegnere la caldaia?", "Spegni", "La fiamma si spegne e la caldaia fa il ciclo di raffreddamento. Il riavvio automatico non la riaccende.", () => send({ what: "onoff", value: 0 }, "Spegnimento confermato dalla caldaia"))
    : ask("Accendere la caldaia?", "Accendi", (Object.keys(D.blocks || {}).length ? "Attenzione: " + Object.values(D.blocks).map(b => b.text).join(" ") + " " : "") + "Il braciere deve essere vuoto e pulito.", () => send({ what: "onoff", value: 1, force: true }, "Accensione confermata dalla caldaia"));
  $("#pwBtns").innerHTML = [1, 2, 3, 4, 5].map(n => `<button data-p="${n}" class="${n === D.now.pwr ? "on" : ""}">${n}</button>`).join("");
  $("#pwBtns").onclick = e => {
    const n = +e.target.dataset.p; if (!n || n === D.now.pwr) return;
    ask("Cambiare la potenza?", `${D.now.pwr} → ${n}`, "", () => send({ what: "power", value: n }, `Potenza ${n} confermata dalla caldaia`));
  };
  if (tDraft == null || $("#tSave").classList.contains("hidden")) tDraft = D.now.setT;   // non cancella una modifica in corso
  showT();
  document.querySelectorAll("[data-opt]").forEach(c => { c.checked = !!o[c.dataset.opt]; c.onchange = () => saveOpt({ [c.dataset.opt]: c.checked }); });
  $("#triesVal").textContent = o.tries;
  document.querySelectorAll("[data-tries]").forEach(b => b.onclick = () => saveOpt({ tries: Math.max(1, Math.min(5, o.tries + +b.dataset.tries)) }));
  if (document.activeElement !== $("#mail")) $("#mail").value = o.mail || "";
  $("#mail").onchange = () => saveOpt({ mail: $("#mail").value.trim() }, "Indirizzo salvato");
  $("#mailNote").classList.toggle("hidden", !!D.mailReady);
  $("#mailTest").onclick = async () => { const r = await api("/api/testmail", {}); toast(r.ok ? "Email inviata: controlla la posta" : r.info, 5000); };
  const rm = o.readMode || "precisa";
  document.querySelectorAll("[data-rm]").forEach(b => { b.classList.toggle("on", b.dataset.rm === rm); b.onclick = () => b.dataset.rm !== rm && saveOpt({ readMode: b.dataset.rm }, "Frequenza cambiata: la lettura riparte tra pochi secondi"); });
  renderAsh(); if (!document.querySelector("#pTable input:focus")) renderParamTable(); renderAudit(); renderIO(); renderAssist();
}
/* ---------- link di assistenza per il tecnico ---------- */
let asHours = 24;
const hTxt = h => h < 24 ? `${h} ore` : h === 24 ? "24 ore" : `${h / 24} giorni`;
function renderAssist() {
  const tech = !!D.tech;
  $("#assistCard").classList.toggle("hidden", tech);
  $("#mailCard").classList.toggle("hidden", tech);
  $("#techBar").classList.toggle("hidden", !tech); renderInstall();
  if (tech) { $("#techBar").innerHTML = `<span>🛠️ Accesso per l'assistenza${D.techUntil ? ", valido fino al " + esc(fmtDay(D.techUntil)) : ""}. Ogni modifica viene registrata.</span>`; return; }
  $("#asHours").innerHTML = (D.assistHours || [2, 24, 72]).map(h => `<button data-h="${h}" class="${h === asHours ? "on" : ""}">${hTxt(h)}</button>`).join("");
  const act = (D.support || []).filter(s => s.state === "attivo"), old = (D.support || []).filter(s => s.state !== "attivo").slice(0, 5);
  $("#asList").innerHTML = (act.length ? `<div style="font-weight:600;margin-bottom:4px">Link attivi</div>` : "") +
    act.map(s => `<div class="as-row"><div><b>${esc(s.email)}</b><div class="muted">fino al ${esc(fmtDay(s.exp))} · ${s.used ? `usato ${s.used} ${s.used === 1 ? "volta" : "volte"}` : "non ancora aperto"}${s.note ? " · " + esc(s.note) : ""}</div></div><button class="btn small" data-rev="${s.id}">Revoca</button></div>`).join("") +
    (old.length ? `<details style="margin-top:8px"><summary class="muted">Link passati</summary>${old.map(s => `<div class="as-row"><div>${esc(s.email)}<div class="muted">${esc(s.state)} · creato il ${esc(fmtDay(s.created))}</div></div></div>`).join("")}</details>` : "");
  document.querySelectorAll("[data-rev]").forEach(b => b.onclick = () => {
    const s = act.find(x => x.id === +b.dataset.rev);
    ask("Revocare il link?", s.email, "Il tecnico esce subito dall'app e il link non funziona più.", async () => { const r = await api("/api/support/revoke", { id: s.id }); toast(r.info || "Fatto", 4000); load(); }, "Revoca");
  });
}
$("#asHours").onclick = e => { const h = +e.target.dataset.h; if (h) { asHours = h; renderAssist(); } };
$("#asSend").onclick = () => {
  const email = $("#asMail").value.trim(), note = $("#asNote").value.trim();
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { toast("Scrivi l'email del tecnico"); $("#asMail").focus(); return; }
  ask("Richiedere assistenza?", `${email} · ${hTxt(asHours)}`, "Chi riceve il link può entrare nell'app e modificare la caldaia fino alla scadenza. Mandalo solo a chi ti fidi.", async () => {
    $("#asSend").disabled = true; toast("Invio in corso…", 3000);
    try { const r = await api("/api/support/create", { email, note, hours: asHours }); toast(r.info || (r.ok ? "Inviato" : "Non riuscito"), 6000); if (r.ok) { $("#asMail").value = ""; $("#asNote").value = ""; } await load(); }
    finally { $("#asSend").disabled = false; }
  }, "Invia");
};
async function saveOpt(obj, msg = "Salvato") { const r = await api("/api/options", obj); toast(r.ok ? msg : r.info); load(); }
function showT() { $("#tVal").textContent = (tDraft ?? "—") + " °C"; $("#tSave").classList.toggle("hidden", tDraft === D.now.setT); }
$("#tMinus").onclick = () => { tDraft = Math.max(60, tDraft - 1); showT(); };
$("#tPlus").onclick = () => { tDraft = Math.min(85, tDraft + 1); showT(); };
$("#tSave").onclick = () => ask("Cambiare la temperatura dell'acqua?", `${D.now.setT} °C → ${tDraft} °C`, "", async () => { const v = tDraft; await send({ what: "setp", value: v }, `Temperatura ${v} °C confermata dalla caldaia`); tDraft = D.now.setT; showT(); });

/* cassetto cenere: si stima dai kg di pellet bruciati; la capienza si impara premendo "È pieno adesso" */
const ashPct = () => D.ash.cap && D.ash.kg != null ? Math.min(100, D.ash.kg / D.ash.cap * 100) : null;
function renderAsh() {
  const p = ashPct(), kg = D.ash.kg, cap = D.ash.cap;
  const col = p == null ? "--text-2" : p >= 100 ? "--critical" : p >= 85 ? "--warning" : "--good";
  const rate = D.pelletRate || 2.3;
  $("#ashBox").innerHTML = p == null
    ? `<p class="muted" style="margin:6px 0 0">Non ancora tarato. Da quando l'app conta, la caldaia ha bruciato circa <b class="num">${nf(kg, 0)} kg</b> di pellet.
       Svuota il cassetto e premi «L'ho svuotato». Quando un giorno lo trovi pieno, premi «È pieno adesso»: da quel momento so quanta cenere ci sta e ti avviso prima che si riempia.</p>`
    : `<div class="ash-bar" role="img" aria-label="Cassetto pieno al ${Math.round(p)}%"><i style="width:${p}%;background:var(${col})"></i></div>
       <div style="display:flex;justify-content:space-between;font-size:14px" class="muted num"><span>pieno al <b style="color:var(--text)">${Math.round(p)}%</b></span><span>${nf(kg, 0)} di ${nf(cap, 0)} kg di pellet</span></div>
       <p class="muted" style="margin:8px 0 0;font-size:14px">${p >= 100 ? "⛔ Pieno: la caldaia non viene riaccesa in automatico finché non lo svuoti." : p >= 85 ? "⚠️ Quasi pieno: svuotalo presto." : `Ancora circa ${nf((cap - kg) / rate / 24, 0)} giorni se la caldaia va sempre.`}</p>`;
  $("#ashBox").insertAdjacentHTML("beforeend", `<div class="ash-btns"><button class="btn primary" id="ashEmpty">L'ho svuotato</button><button class="btn" id="ashFullBtn">È pieno adesso</button></div>`);
  $("#ashEmpty").onclick = () => ask("Hai svuotato il cassetto cenere?", "0 kg", "Il conteggio riparte da zero.", async () => { await api("/api/ash", { action: "empty" }); toast("Cassetto azzerato"); load(); });
  $("#ashFullBtn").onclick = () => ask("Il cassetto è pieno adesso?", `capienza ≈ ${nf(kg, 0)} kg di pellet`, "Userò questo valore per avvisarti quando sarà quasi pieno (all'85%). Poi svuotalo e premi «L'ho svuotato».", async () => { const r = await api("/api/ash", { action: "full" }); toast(r.ok ? "Capienza salvata" : "Non ancora abbastanza dati"); load(); });
}

/* parametri tecnici: modificabili solo dopo l'avviso */
$("#editParams").onchange = e => {
  if (!e.target.checked) { paramsEditable = false; return renderParamTable(); }
  e.target.checked = false;
  ask("Modificare i parametri tecnici?", "⚠️", "Questi valori regolano aria, pellet, tempi di accensione e sicurezze. Un valore sbagliato può far funzionare male la caldaia, sporcarla di più o mandarla in allarme. Cambia un parametro alla volta: il valore di prima resta nel registro delle modifiche. La caldaia rifiuta da sola i valori fuori dai suoi limiti.",
    () => { paramsEditable = true; $("#editParams").checked = true; renderParamTable(); }, "Ho capito, abilita");
};
$("#reloadParams").onclick = async () => { toast("Lettura dei parametri… (circa un minuto)", 4000); const r = await api("/api/readparams", {}); toast(`Letti ${r.n} parametri`); load(); };
let PCAT = {}, openPar = null;
fetch("params.json").then(r => r.json()).then(j => { PCAT = j; if (D.params.length) renderParamTable(); }).catch(() => {});
const SRC = { O: "osservato su questa caldaia", D: "PDF parametri DC15", M: "manuale Fumis ALPHA", F: "tabella Fumis di un'altra caldaia", "?": "nessuna fonte" };
function parHelp(p, c) {
  const lim = p.lim && p.lim[1] ? `${p.lim[0]}–${p.lim[1]}` : "non ancora letti (premi «Rileggi dalla caldaia»)";
  const out = c.range && (p.value < c.range[0] || p.value > c.range[1]);
  return `<div class="phelp">
    <p><b>A cosa serve.</b> ${esc(c.help)}</p>
    <p><b>Come usarlo.</b> ${esc(c.use)}</p>
    <div class="pmeta"><span>Valore attuale <b class="num">${p.value}${c.unit ? " " + esc(c.unit) : ""}</b></span><span>Valori accettati dalla caldaia <b class="num">${lim}</b></span>${p.dc15_before != null ? `<span>Fabbrica DC15 <b class="num">${p.dc15_before}</b> · tabella git <b class="num">${p.dc15_after}</b></span>` : ""}<span>Registro ${p.addr}</span></div>
    ${out ? `<p class="warnline">⚠️ Il valore attuale (${p.value}) è fuori dal campo ${c.range[0]}–${c.range[1]} della tabella di riferimento: su questa caldaia il parametro potrebbe avere un significato diverso. Non modificarlo senza conferma.</p>` : ""}
    <p class="muted" style="font-size:13px">Fonte: ${c.src.split(" ").map(k => SRC[k] || k).join(", ")}${/[FM]/.test(c.src) && !/[OD]/.test(c.src) ? ". Il significato non è ancora verificato su questa caldaia." : "."}</p></div>`;
}
function renderParamTable() {
  if (!D.params.length) { $("#pTable").innerHTML = `<tbody><tr><td class="muted">Parametri non ancora letti: premi «Rileggi dalla caldaia».</td></tr></tbody>`; return; }
  let html = `<thead><tr><th>PAR</th><th>Descrizione</th><th class="r">Valore</th></tr></thead><tbody>`, group = null;
  D.params.forEach(p => {
    const c = PCAT[p.n] || { name: p.name || "Parametro", group: "Altro", help: "Nessuna descrizione.", use: "Non modificarlo.", src: "?" };
    if (c.group !== group) { group = c.group; html += `<tr class="pgroup"><td colspan="3">${esc(group)}</td></tr>`; }
    const diff = p.dc15_after != null && p.dc15_after !== p.value;
    html += `<tr class="prow${openPar === p.n ? " open" : ""}" data-open="${p.n}"><td class="num">${p.n}</td><td class="wrap">${esc(c.name)} <span class="chev">${openPar === p.n ? "▴" : "▾"}</span></td><td class="r num">${paramsEditable ? `<input type="number" data-par="${p.n}" value="${p.value}" min="${p.lim ? p.lim[0] : 0}" max="${p.lim && p.lim[1] ? p.lim[1] : 255}">` : `<b>${p.value}</b>`}${diff ? ` <span class="tag">diverso</span>` : ""}</td></tr>`;
    if (openPar === p.n) html += `<tr class="pdetail"><td colspan="3">${parHelp(p, c)}</td></tr>`;
  });
  $("#pTable").innerHTML = html + `</tbody>`;
  document.querySelectorAll("[data-open]").forEach(tr => tr.onclick = e => { if (e.target.tagName === "INPUT") return; const n = +tr.dataset.open; openPar = openPar === n ? null : n; renderParamTable(); });
  document.querySelectorAll("[data-par]").forEach(inp => inp.onchange = () => {
    const p = D.params.find(x => x.n === +inp.dataset.par), v = +inp.value, c = PCAT[p.n] || {};
    if (!(v >= 0 && v <= 255) || v === p.value) { inp.value = p.value; return; }
    if (p.lim && p.lim[1] && (v < p.lim[0] || v > p.lim[1])) { toast(`La caldaia accetta solo da ${p.lim[0]} a ${p.lim[1]}`); inp.value = p.value; return; }
    ask(`Cambiare PAR${p.n}?`, `${p.value} → ${v}`, `${c.name || p.name || "Parametro"}. ${c.use || ""}`, async () => { await send({ what: "param", n: p.n, value: v }, `PAR${p.n} = ${v} confermato dalla caldaia`); renderParamTable(); }, "Conferma", () => { inp.value = p.value; });
  });
}

/* ingressi e uscite: byte 0 di 0x203C = ingressi, byte 2 = uscite (un bit ciascuno) */
const IO = [
  { key: "i1", byte: 0, bit: 0x01, kind: "in", name: "i01 · sensore porta", note: "sempre attivo finora: da confermare aprendo lo sportello", say: ["Sportello chiuso", "Sportello aperto?"] },
  { key: "i2", byte: 0, bit: 0x02, kind: "in", name: "i02 · pressostato / sicurezza", note: "attivo a caldaia in funzione, spento a caldaia ferma", say: ["Tiraggio a posto", "Tiraggio fermo (normale a caldaia spenta)"] },
  { key: "i3", byte: 0, bit: 0x04, kind: "in", name: "i03 · termostato esterno", note: "confermato: attivo = il termostato non chiede calore", onTxt: "attivo · non chiede calore", offTxt: "spento · chiede calore", say: ["Termostato non chiede calore", "Termostato chiede calore"] },
  { key: "i4", byte: 0, bit: 0x08, kind: "in", name: "i04 · non collegato", note: "mai visto attivo" },
  { key: "x5", byte: 0, bit: 0x10, kind: "in", name: "segnale da identificare", note: "cambia ogni ~20 s anche durante lo spegnimento" },
  { key: "o1", byte: 2, bit: 0x01, kind: "out", name: "o01 · candeletta di accensione", note: "confermato: accesa solo all'inizio dell'accensione" },
  { key: "o2", byte: 2, bit: 0x02, kind: "out", name: "o02 · ventola fumi", note: "accesa per tutto il funzionamento e lo spegnimento" },
  { key: "o3", byte: 2, bit: 0x04, kind: "out", name: "o03 · motore di pulizia (probabile)", note: "circa 2 minuti, insieme a una pulizia del braciere" },
  { key: "o4", byte: 2, bit: 0x08, kind: "out", name: "o04 · coclea della caldaia", note: "si accende e spegne a ogni carico del braciere" },
  { key: "o5", byte: 2, bit: 0x10, kind: "out", name: "o05 · circolatore" },
  { key: "o6", byte: 2, bit: 0x20, kind: "out", name: "o06 · caricatore pellet / coclea esterna (Feeder 2)", note: "circa 2 minuti; riempie il serbatoio, il livello del sensore sale" },
];
function renderIO() {
  const b = (D.now.io || "").split(" ").map(h => parseInt(h, 16));
  const row = x => {
    const on = b.length > x.byte ? !!(b[x.byte] & x.bit) : null, nm = (D.ioNames || {})[x.key];
    return `<tr><td class="wrap"><div class="muted" style="font-size:12px">${x.kind === "in" ? "Ingresso" : "Uscita"}</div><b>${esc(nm || x.name)}</b>${nm ? `<div class="muted" style="font-size:12px">${esc(x.name)}</div>` : ""}${x.note ? `<div class="muted" style="font-size:12px">${esc(x.note)}</div>` : ""}</td>
      <td class="iostate">${on == null ? "—" : `<span class="dot" style="background:var(${on ? "--good" : "--line"});margin-right:6px"></span>${on ? x.onTxt || "attivo" : x.offTxt || "spento"}`}</td>
      <td class="r"><button class="btn small" data-ioname="${x.key}">Rinomina</button></td></tr>`;
  };
  $("#ioTable").innerHTML = `<thead><tr><th>Nome</th><th>Adesso</th><th></th></tr></thead><tbody>${IO.map(row).join("")}</tbody>`;
  document.querySelectorAll("[data-ioname]").forEach(bt => bt.onclick = async () => {
    const x = IO.find(i => i.key === bt.dataset.ioname), cur = (D.ioNames || {})[x.key] || "";
    const v = prompt(`Nuovo nome per «${x.name}» (vuoto = nome predefinito)`, cur);
    if (v == null) return;
    await api("/api/ionames", { key: x.key, name: v }); toast("Nome salvato"); load();
  });
  $("#panelLog").innerHTML = (D.panel || []).length ? `<thead><tr><th>Quando</th><th>Registro</th><th>Dati</th></tr></thead><tbody>${D.panel.map(p => `<tr><td class="num">${fmtTs(p.t)}</td><td class="num">0x${p.addr}</td><td class="num">${p.data}</td></tr>`).join("")}</tbody>`
    : `<tbody><tr><td class="muted">Nessun comando del pannello registrato finora.</td></tr></tbody>`;
  renderOutTest();
}
/* test delle uscite: una uscita alla volta per N secondi, spenta a tempo dal router */
const otSecs = {};
let otEnd = 0, otTick = null;
function renderOutTest() {
  const T = D.outTest; if (!T) return;
  const off = D.now.status === 0, fumi = D.now.t3, act = T.active, en = $("#otEnable").checked;
  $("#otCold").textContent = T.coldFumi;
  otEnd = act ? Date.now() + act.left * 1000 : 0;
  const why = o => !D.now.online ? "caldaia non collegata" : !off ? "solo a caldaia spenta"
    : o.cold && (fumi == null || fumi >= T.coldFumi) ? `fumi a ${fumi ?? "?"} °C: aspetta che si raffreddi` : act ? "un'altra prova è in corso" : "";
  const choices = o => [5, 10, 20, 30, 60, 120, 300].filter(v => v <= o.max);
  $("#otTable").innerHTML = `<thead><tr><th>Uscita</th><th class="r">Durata</th></tr></thead><tbody>` + T.outputs.map(o => {
    const w = why(o), sel = otSecs[o.mask] || Math.min(10, o.max), on = act && act.mask === o.mask;
    return `<tr><td class="wrap"><b>${esc(o.name)}</b><div class="muted" style="font-size:12px">massimo ${o.max} s${o.cold ? " · solo a caldaia fredda" : ""}${w && !on ? " · " + esc(w) : ""}</div></td>
      <td class="r ot"><select data-otsecs="${o.mask}">${choices(o).map(v => `<option value="${v}"${v === sel ? " selected" : ""}>${v} s</option>`).join("")}</select>
      ${on ? `<b>accesa</b>` : `<button class="btn small" data-ot="${o.mask}"${!en || w ? " disabled" : ""}>Prova</button>`}</td></tr>`;
  }).join("") + `</tbody>`;
  document.querySelectorAll("[data-otsecs]").forEach(el => el.onchange = () => { otSecs[el.dataset.otsecs] = +el.value; });
  document.querySelectorAll("[data-ot]").forEach(bt => bt.onclick = () => {
    const o = T.outputs.find(x => x.mask === +bt.dataset.ot), secs = otSecs[o.mask] || Math.min(10, o.max);
    ask("Test delle uscite", `${o.name} accesa per ${secs} secondi`,
      o.mask === 8 ? "La coclea fa cadere pellet nel braciere: svuotalo prima di riaccendere." : "Si spegne da sola allo scadere del tempo.",
      () => send({ what: "outtest", value: o.mask, secs }, `${o.name} accesa per ${secs} secondi`), "Accendi");
  });
  $("#otStop").disabled = !D.now.online;
  clearInterval(otTick);
  const tick = () => {
    const left = Math.max(0, Math.round((otEnd - Date.now()) / 1000)), o = act && T.outputs.find(x => x.mask === act.mask);
    $("#otActive").classList.toggle("hidden", !act);
    if (act) $("#otActive").textContent = left > 0 ? `In prova: ${o ? o.name : "uscita"} — si spegne tra ${left} s` : `In prova: ${o ? o.name : "uscita"} — spegnimento in corso…`;
  };
  tick(); if (act) otTick = setInterval(tick, 1000);
}
$("#otEnable").onchange = () => renderOutTest();
$("#otStop").onclick = () => send({ what: "outtest", value: 0 }, "Uscite spente");

function renderAudit() {
  $("#audit").innerHTML = `<thead><tr><th>Quando</th><th>Chi</th><th>Cosa</th><th class="r">Da</th><th class="r">A</th><th>Esito</th></tr></thead><tbody>` +
    (D.audit.length ? D.audit.map(a => `<tr><td class="num">${fmtDay(a.t)}</td><td>${esc(a.user)}</td><td class="wrap">${esc(a.what)}</td><td class="r num">${esc(a.old)}</td><td class="r num">${esc(a.new)}</td><td>${a.result === "OK" ? "✅" : "❌ " + esc(a.result)}</td></tr>`).join("")
      : `<tr><td colspan="6" class="muted">Nessuna modifica.</td></tr>`) + `</tbody>`;
}
let onYes = null, onNo = null;
/* ---------- installa come app ---------- */
let installEvt = null;
const isStandalone = () => matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
const isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
const isMobile = isIOS || /android|mobile/i.test(navigator.userAgent);
const INSTALL_HOW = isIOS
  ? "In Safari tocca il pulsante Condividi (il quadrato con la freccia in su), poi «Aggiungi alla schermata Home» e «Aggiungi»."
  : "Apri il menu del browser (i tre puntini ⋮) e scegli «Installa app» oppure «Aggiungi a schermata Home».";
addEventListener("beforeinstallprompt", e => { e.preventDefault(); installEvt = e; renderInstall(); });
addEventListener("appinstalled", () => { installEvt = null; localStorage.setItem("installHide", "1"); renderInstall(); toast("App installata: la trovi tra le app del telefono", 5000); });
function renderInstall() {
  const inst = isStandalone();
  $("#installBar").classList.toggle("hidden", inst || D.tech || localStorage.getItem("installHide") === "1" || !(installEvt || isMobile));
  $("#installTxt").textContent = inst ? "✓ Stai già usando l'app installata."
    : installEvt ? "Installa «Caldaia»: avrai l'icona sul telefono e si aprirà a schermo intero, come un'app."
    : "Per avere l'icona sul telefono. " + INSTALL_HOW;
  $("#installBtn").classList.toggle("hidden", inst);
}
async function doInstall() {
  if (installEvt) {
    const e = installEvt; installEvt = null;
    e.prompt();
    const r = await e.userChoice.catch(() => ({}));
    if (r.outcome !== "accepted") installEvt = null;
    renderInstall();
  } else ask("Installa l'app", isIOS ? "iPhone / iPad" : "Dal menu del browser", INSTALL_HOW, null, "Ho capito");
}
$("#installGo").onclick = doInstall;
$("#installBtn").onclick = doInstall;
$("#installNo").onclick = () => { localStorage.setItem("installHide", "1"); renderInstall(); toast("Puoi installarla quando vuoi da Impostazioni"); };
renderInstall();
function ask(title, change, note, fn, yesLabel = "Conferma", noFn = null) {
  $("#cTitle").textContent = title; $("#cChange").textContent = change;
  $("#cNote").textContent = note || "";
  $("#cYes").textContent = yesLabel; onYes = fn; onNo = noFn; $("#confirm").showModal();
}
$("#cNo").onclick = () => { $("#confirm").close(); onNo && onNo(); };
$("#cYes").onclick = () => { $("#confirm").close(); onYes && onYes(); };
(async () => {          // arrivo da un link di assistenza: entra senza password
  const tok = new URLSearchParams(location.search).get("assist");
  if (tok) {
    history.replaceState(null, "", "/");
    try {
      const r = await api("/api/support/enter", { token: tok });
      if (!r.ok) { showLogin(); $("#loginErr").textContent = r.error || "Link non valido."; return; }
    } catch (e) { showLogin(); $("#loginErr").textContent = "Server non raggiungibile."; return; }
  }
  showApp().catch(() => {});
})();

/* analisi: cali di fiamma, potenze, ingressi e uscite, registri che cambiano */
let AN = null, anAt = 0;
const ioName = k => { const x = IO.find(i => i.key === k); return (D.ioNames || {})[k] || (x ? x.name : k); };
async function loadAnalysis() {
  const h = rangeH > 0 ? rangeH : Math.max(1, (Date.now() / 1000 - new Date().setHours(0, 0, 0, 0) / 1000) / 3600);
  try { AN = await api(`/api/analysis?h=${h}`); anAt = Date.now(); } catch (e) { return; }
  renderAnalysis();
}
function renderAnalysis() {
  if (!AN) return;
  const yes = v => v ? "sì" : "—";
  $("#anPower").innerHTML = AN.byPower.length ? `<thead><tr><th>Potenza</th><th class="r">Ore in funzione</th><th class="r">Cali di fiamma</th><th class="r">Cali all'ora</th><th class="r">Fumi medi</th><th class="r">Ventola al massimo</th></tr></thead><tbody>${AN.byPower.map(p =>
    `<tr><td class="num">${p.pwr}</td><td class="r num">${nf(p.hours, 1)}</td><td class="r num">${p.drops}</td><td class="r num">${nf(p.perHour, 1)}</td><td class="r num">${p.t3} °C</td><td class="r num">${p.rpmMax}% del tempo</td></tr>`).join("")}</tbody>`
    : `<tbody><tr><td class="muted">La caldaia non ha funzionato in questo periodo.</td></tr></tbody>`;
  const causes = {}; AN.drops.forEach(d => causes[d.cause] = (causes[d.cause] || 0) + 1);
  $("#anCauses").innerHTML = AN.drops.length ? Object.entries(causes).sort((a, b) => b[1] - a[1]).map(([c, n]) => `<li><b class="num">${n}</b> · ${esc(c)}</li>`).join("") : "<li>Nessun calo di fiamma in questo periodo.</li>"
  if (AN.drops.length) $("#anCauses").insertAdjacentHTML("beforeend", AN.step && AN.step <= 2
    ? `<li class="muted">Lettura al secondo: la colonna «Coclea partita prima del salto» dice quanti secondi prima del salto del tiraggio era partita la coclea. Se è quasi sempre pochi secondi, il pellet che cade soffoca il braciere.</li>`
    : `<li class="muted">Per vedere se la coclea parte subito prima del salto del tiraggio, in Impostazioni scegli la lettura «Precisa» (un dato al secondo).</li>`);
  $("#anDrops").innerHTML = AN.drops.length ? `<thead><tr><th>Ora</th><th class="r">Pot.</th><th class="r">Fumi</th><th>Causa vista nei dati</th><th class="r">Tiraggio prima → max</th><th class="r">Obiettivo</th><th class="r">Ventola prima → min</th><th class="r">Coclea 3 min prima</th><th class="r">Coclea partita prima del salto</th><th>Carico pellet</th><th>Pulizia</th></tr></thead><tbody>${AN.drops.map(d =>
    `<tr><td class="num">${fmtT(d.t)}</td><td class="r num">${d.pwr}</td><td class="r num">${d.peak} → ${d.low} °C</td><td class="wrap" style="min-width:240px">${esc(d.cause)}</td><td class="r num">${nf(d.dpBefore)} → ${nf(d.dpMax)}</td><td class="r num">${d.dptAround ? (d.dptAround[0] === d.dptAround[1] ? d.dptAround[0] : d.dptAround[0] + "–" + d.dptAround[1]) : "non registrato"}</td><td class="r num">${nf(d.rpmBefore)} → ${nf(d.rpmMin)}</td><td class="r num">${d.auger == null ? "—" : d.auger + "%"}</td><td class="r num">${d.augerLead == null ? "—" : d.augerLead + " s"}</td><td>${yes(d.feeder)}</td><td>${yes(d.clean)}</td></tr>`).join("")}</tbody>` : "";
  $("#anIO").innerHTML = `<thead><tr><th>Nome</th><th class="r">Attivo</th><th class="r">Accensioni</th><th class="r">Durata tipica</th><th class="r">Ultima volta</th></tr></thead><tbody>${AN.io.map(x =>
    `<tr><td class="wrap">${esc(ioName(x.key))}</td><td class="r num">${x.on}% del tempo</td><td class="r num">${x.starts}</td><td class="r num">${x.typical == null ? "—" : x.typical < 120 ? x.typical + " s" : fmtDur(x.typical)}</td><td class="r num">${x.last ? fmtT(x.last) : "—"}</td></tr>`).join("")}</tbody>`;
  const moving = AN.regs.filter(x => x.changes), still = AN.regs.length - moving.length;
  $("#anRegsNote").textContent = AN.scanSince ? `Tutti i byte da 0x2000 a 0x20FF vengono letti a rotazione ogni 5 minuti circa (dati dal ${new Date(AN.scanSince * 1000).toLocaleString("it-IT")}). ${moving.length} byte sono cambiati, ${still} sono rimasti fissi. In cima quelli non ancora capiti.` : "La lettura di tutti i registri è appena partita: i primi risultati tra qualche minuto.";
  $("#anRegs").innerHTML = moving.length ? `<thead><tr><th>Byte</th><th>Significato</th><th class="r">Cambi</th><th class="r">Valori</th><th class="r">Adesso</th><th class="r">Segue i fumi</th><th class="r">Vicino ai cali</th></tr></thead><tbody>${moving.map(x =>
    `<tr><td class="num">${x.addr}</td><td class="wrap">${x.name ? esc(x.name) : `<span class="muted">da capire</span>`}</td><td class="r num">${x.changes}</td><td class="r num">${x.min}–${x.max}</td><td class="r num">${x.last}</td><td class="r num">${x.corrT3 == null ? "—" : nf(x.corrT3, 2)}</td><td class="r num">${!x.dropRatio ? "—" : "×" + nf(x.dropRatio, 1)}</td></tr>`).join("")}</tbody>` : "";
}
