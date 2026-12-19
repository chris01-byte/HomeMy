"use strict";
// Service page of the PMU. Talks only to the service on the Linux PC (same origin), never to the PMU directly.

const $ = (s) => document.querySelector(s);
const $$ = (s) => Array.from(document.querySelectorAll(s));
const HISTORY = 240;                     // 60 s at 4 updates per second
const hist = { v: [], a: [], t: [] };
let stream = null;
let params = [];

// ---- units: the PMU works in integers, the page shows readable units ----------------------------------------
const UNITS = {
  mV: { show: "V", factor: 1000, digits: 3 },
  mA: { show: "A", factor: 1000, digits: 3 },
  dC: { show: "°C", factor: 10, digits: 1 },
};
// German notation: decimal comma, no trailing zeros ("33,5" instead of "33.500").
function de(x, digits) {
  let t = x.toFixed(digits);
  if (t.includes(".")) t = t.replace(/0+$/, "").replace(/\.$/, "");
  return t.replace(".", ",");
}
function toDisplay(p, raw) {
  const u = UNITS[p.einheit];
  return u ? de(raw / u.factor, u.digits) : String(raw);
}
function fromDisplay(p, text) {
  const u = UNITS[p.einheit];
  const x = Number(String(text).replace(",", "."));
  if (!Number.isFinite(x)) return null;
  return Math.round(u ? x * u.factor : x);
}
const unitText = (p) => (UNITS[p.einheit] ? UNITS[p.einheit].show : p.einheit);

// ---- requests ------------------------------------------------------------------------------------------------
async function api(path, body) {
  const opt = body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-PMU-Request": "1" },
    body: JSON.stringify(body),
  };
  const r = await fetch(path, opt);
  const data = await r.json().catch(() => ({}));
  if (r.status === 401 && path !== "/api/login") {
    showLogin();
    throw new Error("Anmeldung nötig");
  }
  if (!r.ok) throw new Error(data.error || `Fehler ${r.status}`);
  return data;
}

function showLogin() {
  if (stream) { stream.close(); stream = null; }
  $("#login").classList.remove("hidden");
  $("#password").focus();
}

$("#loginForm").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  $("#loginError").textContent = "";
  try {
    await api("/api/login", { password: $("#password").value });
    $("#password").value = "";
    $("#login").classList.add("hidden");
    start();
  } catch (e) {
    $("#loginError").textContent = e.message;
  }
});

// ---- tabs ----------------------------------------------------------------------------------------------------
$$("#tabs button").forEach((b) => b.addEventListener("click", () => {
  $$("#tabs button").forEach((x) => x.classList.toggle("active", x === b));
  $$(".tab").forEach((t) => t.classList.toggle("hidden", t.id !== b.dataset.tab));
  if (b.dataset.tab === "params" && params.length === 0) loadParams();
  if (b.dataset.tab === "firmware") pollUpdate();
}));

// ---- live state ----------------------------------------------------------------------------------------------
async function start() {
  try {
    render(await api("/api/state"));
  } catch (e) {
    return;                              // login form is shown
  }
  stream = new EventSource("/api/stream");
  stream.onmessage = (ev) => render(JSON.parse(ev.data));
  stream.onerror = () => {
    $("#conn").textContent = "Dienst nicht erreichbar";
    $("#conn").className = "chip bad";
    api("/api/state").catch(() => {});   // shows the login if the session has expired
  };
}

function li(list, items, empty) {
  list.replaceChildren(...(items.length ? items : [empty]).map((t) => {
    const e = document.createElement("li");
    e.textContent = t;
    return e;
  }));
}

const fmt = (x, d, unit) => (x === null || x === undefined ? "–" : `${x.toFixed(d).replace(".", ",")} ${unit}`);
const MEAS = [
  ["batt_v", "Akku", 2, "V"], ["batt_a", "Akkustrom", 2, "A"], ["soc_pct", "Ladestand", 1, "%"],
  ["charge_a", "Ladestrom", 2, "A"], ["sys_v", "Systembus", 2, "V"], ["motion_v", "Motion-Bus", 2, "V"],
  ["motion_a", "Antriebsstrom", 2, "A"], ["no_load_v", "Akku ohne Last", 2, "V"], ["th20_c", "Platine TH20", 1, "°C"],
  ["th21_c", "Platine TH21", 1, "°C"], ["j15_c", "Bremswiderstand", 1, "°C"], ["ina_c", "Messchip", 1, "°C"],
  ["energy_wh", "Energie seit Start", 2, "Wh"],
];

function render(s) {
  const st = s.status;
  $("#simBadge").classList.toggle("hidden", !s.simulation);
  $("#simTab").classList.toggle("hidden", !s.simulation);
  $("#conn").textContent = s.connected ? "PMU verbunden" : "PMU antwortet nicht";
  $("#conn").className = "chip " + (s.connected ? "ok" : "bad");
  if (st) {
    $("#pmuState").textContent = st.pmu_state_text;
    $("#motionState").textContent = st.motion_text;
    $("#motionState").className = "big " + (st.motion_state === 3 ? "ok-text" : "");
    $("#led").textContent = "LED: " + st.led_text;
    $("#led").className = "chip led led-" + st.led_name;
    const warn = [];
    if (st.uv_stage) warn.push(`Unterspannung Stufe ${st.uv_stage}`);
    if (st.temp_stage) warn.push(`Temperatur Stufe ${st.temp_stage}`);
    if (st.current_stage) warn.push(`Strom Stufe ${st.current_stage}`);
    if (st.ov_warning) warn.push("Überspannung");
    $("#stages").textContent = (warn.length ? warn.join(" · ") : "keine Warnstufe") +
      ` · aktive Ereignisse: ${st.active_events}`;
    li($("#inhibit"), st.inhibit.map((t) => "gesperrt: " + t), "nichts sperrt die Antriebe");
    li($("#requests"), st.requests, "keine");
    $("#unsaved").classList.toggle("hidden", !st.unsaved);
  }
  const m = s.meas || {};
  $("#meas").replaceChildren(...MEAS.filter(([k]) => k in m).map(([k, label, d, unit]) => {
    const c = document.createElement("div");
    c.className = "card tile";
    const a = document.createElement("div"); a.className = "muted"; a.textContent = label;
    const b = document.createElement("div"); b.className = "value"; b.textContent = fmt(m[k], d, unit);
    c.append(a, b);
    return c;
  }));
  push(hist.v, m.batt_v); push(hist.a, m.batt_a);
  const temps = [m.th20_c, m.th21_c].filter((x) => x !== null && x !== undefined);
  push(hist.t, temps.length ? Math.max(...temps) : null);
  if (!$("#overview").classList.contains("hidden")) {
    chart($("#chartV"), hist.v); chart($("#chartA"), hist.a); chart($("#chartT"), hist.t);
  }
  renderEvents(s.events || []);
  if (s.io) {
    li($("#inputs"), Object.entries(s.io.inputs).map(([k, v]) => `${v ? "1" : "0"}  ${k}`), "–");
    li($("#outputs"), Object.entries(s.io.outputs).map(([k, v]) => `${v ? "1" : "0"}  ${k}`)
      .concat([`Chopper aktiv ${s.io.chop_on_ms} ms`, `Chopper-Einschaltungen ${s.io.chop_switch_ons}`]), "–");
  }
  const opt = $(`#linuxState option[value="${s.linux.state}"]`);
  $("#linuxInfo").textContent = `Zustand: ${opt ? opt.textContent : s.linux.state}, ` +
    `Kennzeichen: ${s.linux.flags.join(", ") || "keine"}` +
    (s.linux.heartbeat ? "" : " (kein Lebenszeichen)");
}

function push(arr, x) {
  arr.push(x === undefined ? null : x);
  if (arr.length > HISTORY) arr.shift();
}

function chart(canvas, data) {
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * dpr)) { canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); }
  const g = canvas.getContext("2d");
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  const css = getComputedStyle(document.body);
  g.clearRect(0, 0, w, h);
  const vals = data.filter((x) => x !== null);
  if (vals.length < 2) return;
  let lo = Math.min(...vals), hi = Math.max(...vals);
  if (hi - lo < 0.5) { lo -= 0.25; hi += 0.25; }
  const y = (v) => h - 18 - ((v - lo) / (hi - lo)) * (h - 30);
  g.strokeStyle = css.getPropertyValue("--grid"); g.lineWidth = 1;
  g.fillStyle = css.getPropertyValue("--muted"); g.font = "12px system-ui";
  [lo, (lo + hi) / 2, hi].forEach((v) => {
    g.beginPath(); g.moveTo(40, y(v)); g.lineTo(w, y(v)); g.stroke();
    g.fillText(v.toFixed(1).replace(".", ","), 2, y(v) + 4);
  });
  g.strokeStyle = css.getPropertyValue("--accent"); g.lineWidth = 2; g.beginPath();
  let started = false;
  data.forEach((v, i) => {
    if (v === null) { started = false; return; }
    const x = 40 + ((HISTORY - data.length + i) / (HISTORY - 1)) * (w - 42);   // newest value on the right
    if (started) g.lineTo(x, y(v)); else { g.moveTo(x, y(v)); started = true; }
  });
  g.stroke();
}

function renderEvents(events) {
  const t = $("#eventTable");
  const head = "<tr><th>Zeit</th><th>Schwere</th><th>Ereignis</th><th>Wert</th></tr>";
  if (t.dataset.count === String(events.length) && t.dataset.first === String(events[0]?.time)) return;
  t.dataset.count = events.length; t.dataset.first = events[0]?.time;
  t.innerHTML = head;
  const VERSION_EVENTS = ["UPDATE_INSTALLED", "UPDATE_CONFIRMED", "UPDATE_ROLLED_BACK"];
  events.forEach((e) => {
    const r = t.insertRow();
    const value = VERSION_EVENTS.includes(e.name) ? `Version ${e.value >> 16}.${(e.value >> 8) & 255}.${e.value & 255}`
      : String(e.value);
    [new Date(e.time * 1000).toLocaleTimeString("de-DE"), e.severity_text,
      `${e.text || e.name} (0x${e.code.toString(16).padStart(4, "0")})`, value]
      .forEach((x) => { r.insertCell().textContent = x; });
    r.cells[1].className = "sev" + e.severity;
  });
}

// ---- commands ------------------------------------------------------------------------------------------------
$$("button[data-cmd]").forEach((b) => b.addEventListener("click", async () => {
  if (b.dataset.confirm && !confirm(b.dataset.confirm)) return;
  const args = b.dataset.args ? b.dataset.args.split(",").map(Number) : [];
  $("#cmdResult").textContent = "…";
  try {
    const r = await api("/api/command", { command: b.dataset.cmd, args });
    $("#cmdResult").textContent = `${b.textContent}: ${r.result_text}${r.reason_text ? " – " + r.reason_text : ""}`;
  } catch (e) {
    $("#cmdResult").textContent = `${b.textContent}: ${e.message}`;
  }
}));

// ---- parameters ----------------------------------------------------------------------------------------------
const CLASSES = { schutz: "Schutzgrenzen", betrieb: "Zeiten und Abläufe", kalibrierung: "Abgleich",
  anzeige: "LED-Streifen", kommunikation: "CAN-Takte", info: "Angaben der PMU" };

async function loadParams() {
  $("#paramMsg").textContent = "Lese Einstellungen von der PMU …";
  try {
    const r = await api("/api/params");
    params = r.params;
    const same = r.contract_crc === r.pmu_crc;
    $("#paramMsg").textContent = same ? `${params.length} Einstellungen gelesen.`
      : "Achtung: Die Tabelle der PMU passt nicht zum Vertrag. Ändern ist gesperrt.";
    $("#paramMsg").className = same ? "muted" : "error";
    drawParams();
  } catch (e) {
    $("#paramMsg").textContent = e.message;
    $("#paramMsg").className = "error";
  }
}

function drawParams() {
  const box = $("#paramTable");
  box.replaceChildren();
  Object.entries(CLASSES).forEach(([cls, title]) => {
    const list = params.filter((p) => p.klasse === cls);
    if (!list.length) return;
    const h = document.createElement("h4"); h.textContent = title;
    const t = document.createElement("table"); t.className = "params";
    t.innerHTML = "<tr><th>Einstellung</th><th>aktiv</th><th>gespeichert</th><th>Startwert</th>" +
      "<th>erlaubt</th><th>Einheit</th></tr>";
    list.forEach((p) => {
      const r = t.insertRow();
      if (p.active !== p.stored) r.className = "changed";
      const c0 = r.insertCell();
      c0.textContent = p.bezeichnung;
      const small = document.createElement("div"); small.className = "muted mono";
      small.textContent = `${p.name} · 0x${p.id.toString(16).padStart(4, "0")}`;
      c0.append(small);
      const c1 = r.insertCell();
      if (p.zugriff === "rw") {
        const inp = document.createElement("input");
        inp.value = toDisplay(p, p.active); inp.size = 9; inp.dataset.id = p.id;
        const btn = document.createElement("button"); btn.textContent = "Setzen";
        btn.addEventListener("click", () => writeParam(p, inp));
        inp.addEventListener("keydown", (ev) => { if (ev.key === "Enter") writeParam(p, inp); });
        c1.append(inp, btn);
      } else {
        c1.textContent = toDisplay(p, p.active);
      }
      r.insertCell().textContent = toDisplay(p, p.stored);
      r.insertCell().textContent = toDisplay(p, p.start);
      r.insertCell().textContent = `${toDisplay(p, p.min)} … ${toDisplay(p, p.max)}`;
      r.insertCell().textContent = unitText(p);
    });
    box.append(h, t);
  });
}

async function writeParam(p, inp) {
  const raw = fromDisplay(p, inp.value);
  if (raw === null) { $("#paramMsg").textContent = "Bitte eine Zahl eingeben."; return; }
  if (p.klasse === "schutz" &&
      !confirm(`Schutzgrenze „${p.bezeichnung}“ auf ${toDisplay(p, raw)} ${unitText(p)} ändern?`)) return;
  try {
    const r = await api("/api/param", { id: p.id, value: raw });
    const ok = r.status === 0;
    $("#paramMsg").textContent = `${p.bezeichnung}: ${r.status_text}` + (ok ? "" : ` (PMU behält ${toDisplay(p, r.value)})`);
    $("#paramMsg").className = ok ? "muted" : "error";
    p.active = r.value;
    inp.value = toDisplay(p, r.value);
    inp.closest("tr").className = p.active !== p.stored ? "changed" : "";
  } catch (e) {
    $("#paramMsg").textContent = e.message; $("#paramMsg").className = "error";
  }
}

async function paramOp(path, question) {
  if (question && !confirm(question)) return;
  try {
    const r = await api(path, {});
    $("#paramMsg").textContent = r.status_text; $("#paramMsg").className = r.status === 0 ? "muted" : "error";
  } catch (e) {
    $("#paramMsg").textContent = e.message; $("#paramMsg").className = "error";
  }
  await loadParams();
}
$("#reloadParams").addEventListener("click", loadParams);
$("#saveParams").addEventListener("click", () => paramOp("/api/params/save", "Alle aktiven Werte dauerhaft speichern?"));
$("#revertParams").addEventListener("click", () => paramOp("/api/params/revert", "Ungespeicherte Änderungen verwerfen?"));
$("#restoreParams").addEventListener("click", () => paramOp("/api/params/restore",
  "Alle Einstellungen auf die Startwerte setzen? Sie gelten erst nach „Speichern“ dauerhaft."));

// ---- event log from the PMU flash ---------------------------------------------------------------------------
$("#loadLog").addEventListener("click", async () => {
  $("#logMsg").textContent = "Lese Protokoll von der PMU …";
  try {
    const r = await api("/api/log?count=200");
    const t = $("#logTable");
    t.innerHTML = "<tr><th>Nr.</th><th>Zeit</th><th>Schwere</th><th>Ereignis</th><th>Akku</th></tr>";
    r.entries.slice().reverse().forEach((e) => {
      const row = t.insertRow();
      const when = e.unix_s ? new Date(e.unix_s * 1000).toLocaleString("de-DE")
        : `${de(e.uptime_ms / 1000, 1)} s nach Start`;
      const what = `${e.text || e.name} (0x${e.code.toString(16).padStart(4, "0")})` +
        (e.param_id !== undefined ? `: 0x${e.param_id.toString(16).padStart(4, "0")} ${e.old} → ${e.new}` : "");
      [String(e.seq), when, e.severity_text, what, e.batt_v != null ? `${de(e.batt_v, 2)} V` : "–"]
        .forEach((x) => { row.insertCell().textContent = x; });
      row.cells[2].className = "sev" + e.severity;
    });
    $("#logMsg").textContent = `${r.entries.length} Einträge`;
  } catch (e) {
    $("#logMsg").textContent = e.message;
  }
});

// ---- firmware update ------------------------------------------------------------------------------------------
let updateTimer = null;
async function pollUpdate() {
  clearTimeout(updateTimer);
  try {
    const r = await api("/api/update");
    const u = r.update;
    $("#fwVersion").textContent = r.firmware_version || "–";
    $("#fwProgress").value = u.progress || 0;
    const head = { idle: "", running: "läuft", done: "fertig", failed: "fehlgeschlagen" }[u.state] || u.state;
    $("#fwState").textContent = u.state === "idle" ? "Kein Update gestartet."
      : u.state === "running" ? `Update ${u.version || ""} ${head}: ${u.step}`
      : `Update ${u.version || ""} ${head}. ${u.message}`;
    $("#fwState").className = u.state === "failed" ? "error" : "muted";
    $("#fwStart").disabled = u.state === "running";
    if (u.state === "running" && !$("#firmware").classList.contains("hidden")) updateTimer = setTimeout(pollUpdate, 500);
  } catch (e) {
    $("#fwState").textContent = e.message;
  }
}
$("#fwStart").addEventListener("click", async () => {
  const f = $("#fwFile").files[0];
  if (!f) { $("#fwState").textContent = "Bitte eine Programmdatei wählen."; return; }
  if (!confirm(`Firmware „${f.name}“ (${f.size} Byte) auf die PMU übertragen? Die Antriebe bleiben während des ` +
    "Updates gesperrt.")) return;
  try {
    const r = await fetch("/api/update", {
      method: "POST",
      headers: { "Content-Type": "application/octet-stream", "X-PMU-Request": "1",
        "X-PMU-Version": $("#fwVersionIn").value.trim() },
      body: await f.arrayBuffer(),
    });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || `Fehler ${r.status}`);
    pollUpdate();
  } catch (e) {
    $("#fwState").textContent = e.message;
    $("#fwState").className = "error";
  }
});

// ---- simulation ----------------------------------------------------------------------------------------------
async function sim(cmd) {
  try {
    const r = await api("/api/sim", { cmd });
    $("#simReply").textContent = cmd === "status" ? "" : `${cmd}: ${r.reply}`;
  } catch (e) {
    $("#simReply").textContent = e.message;
  }
}
$$("input[data-sim]").forEach((i) => i.addEventListener("change", () => sim(`${i.dataset.sim} ${i.value}`)));
$$("input[data-simtoggle]").forEach((i) => i.addEventListener("change", () => {
  const on = i.checked !== (i.dataset.invert === "1");
  sim(`${i.dataset.simtoggle} ${on ? 1 : 0}`);
}));
$("#simButton").addEventListener("click", () => sim("button"));
$("#linuxApply").addEventListener("click", async () => {
  const flags = $$("input[data-flag]").filter((i) => i.checked).map((i) => i.dataset.flag);
  try {
    await api("/api/linux", { state: $("#linuxState").value, flags });
    $("#simReply").textContent = "Linux-Zustand übernommen";
  } catch (e) {
    $("#simReply").textContent = e.message;
  }
});

start();
