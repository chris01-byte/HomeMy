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
// A plain number with a decimal comma. Points are refused: "1.000" could mean one or one thousand.
function fromDisplay(p, text) {
  const u = UNITS[p.einheit];
  const t = String(text).trim();
  if (!/^-?\d+(,\d+)?$/.test(t) || (!u && t.includes(","))) return null;
  return Math.round(Number(t.replace(",", ".")) * (u ? u.factor : 1));
}
const unitText = (p) => (UNITS[p.einheit] ? UNITS[p.einheit].show : p.einheit);

// ---- requests ------------------------------------------------------------------------------------------------
async function api(path, body, timeoutMs = 60000) {
  const opt = body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-PMU-Request": "1" },
    body: JSON.stringify(body),
  };
  const r = await fetch(path, { ...opt, signal: AbortSignal.timeout(timeoutMs) });
  const data = await r.json().catch(() => ({}));
  if (r.status === 401 && path !== "/api/login") {
    showLogin();
    throw new Error("Anmeldung nötig");
  }
  if (!r.ok) throw new Error(data.error || `Fehler ${r.status}`);
  return data;
}

function showLogin() {
  if (!$("#login").classList.contains("hidden")) return;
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
// The page must never show an old state as the present one: without a new picture for 1.5 s, and in a hidden tab at
// once, the state is "unknown".
const STALE_MS = 1500;
let lastFrame = 0, motionState = null, starting = false;

async function start() {
  if (starting || document.hidden) return;
  starting = true;
  try {
    render(await api("/api/state", undefined, 2000));
  } catch (e) {
    return;                              // login form is shown, or the timer below tries again
  } finally {
    starting = false;
  }
  if (stream) stream.close();
  stream = new EventSource("/api/stream");
  stream.onmessage = (ev) => render(JSON.parse(ev.data));
}

function unknown(text) {
  $("#conn").textContent = text;
  $("#conn").className = "chip bad";
  $("#pmuState").textContent = "unbekannt";
  $("#motionState").textContent = "unbekannt";
  $("#motionState").className = "big";
  motionState = null;
  document.body.classList.add("stale");
}

setInterval(() => {
  if (document.hidden || performance.now() - lastFrame <= STALE_MS) return;
  if (!lastFrame && !$("#login").classList.contains("hidden")) return;      // nobody is logged in yet
  if (lastFrame) unknown("Keine Verbindung, Anzeige veraltet: Stopp-Taster am Roboter benutzen");
  if (!stream || stream.readyState !== EventSource.CONNECTING || performance.now() - lastFrame > 5000) {
    if (stream) { stream.close(); stream = null; }
    start();
  }
}, 500);

document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    if (stream) { stream.close(); stream = null; }
    if (lastFrame) unknown("Anzeige angehalten");
  } else {
    start();
  }
});

$("#relogin").addEventListener("click", showLogin);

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
  ["charge_a", "Ladestrom", 2, "A"], ["sys_v", "Systembus", 2, "V"], ["motion_v", "Motion-Bus", 2, "V"], ["drive_v", "Räder und Lift", 2, "V"],
  ["motion_a", "Antriebsstrom", 2, "A"], ["no_load_v", "Akku ohne Last", 2, "V"], ["th20_c", "Platine TH20", 1, "°C"],
  ["th21_c", "Platine TH21", 1, "°C"], ["j15_c", "Bremswiderstand", 1, "°C"], ["ina_c", "Messchip", 1, "°C"],
  ["energy_wh", "Energie seit Start", 2, "Wh"],
];

function render(s) {
  const st = s.connected ? s.status : null;
  lastFrame = performance.now();
  document.body.classList.remove("stale");
  $("#relogin").classList.toggle("hidden", s.login !== false);
  $("#simBadge").classList.toggle("hidden", !s.simulation);
  $("#simBadge").textContent = s.dummy ? "PMU-Dummy" : "Simulation";
  $("#dummyBanner").classList.toggle("hidden", !s.dummy);
  $("#simLinux").classList.toggle("hidden", (s.linux || {}).source === "api");       // the robot software reports it itself
  $("#simTab").classList.toggle("hidden", !s.simulation);
  $("#conn").textContent = s.link_error ? s.link_error : "PMU verbunden";
  $("#conn").className = "chip " + (s.link_error ? "bad" : "ok");
  if (!s.connected) unknown("PMU antwortet nicht: Stopp-Taster am Roboter benutzen");
  if (st) {
    motionState = st.motion_state;
    $("#pmuState").textContent = st.pmu_state_text;
    $("#motionState").textContent = st.motion_text + (s.dummy ? " (nur Software)" : "");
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
  // The dummy has no idea whether the motors have power, and 0 V would look as if they had none.
  $("#meas").replaceChildren(...MEAS.filter(([k]) => k in m && !(s.dummy && ["motion_v", "drive_v"].includes(k))).map(([k, label, d, unit]) => {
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
  $("#power").textContent = s.dummy ? "Strom gibt und nimmt nur der Not-Halt-Schalter am Roboter." : `Räder und Lift: ${{ on: "Strom an", off: "Strom aus" }[s.drive_power] || "nicht bekannt"}. ` +
    ({ covered: "Fällt der Rechner aus, gehen nur sie aus, und die Arme halten.",
      holding: `Der Rechner war stumm. Die Arme halten noch höchstens ${Math.ceil((s.hold_left_s || 0) / 60)} min und werden abgelegt.` }[s.hold] || "");
  const le = s.last_motion_enable;
  $("#lastEnable").textContent = le ? `Zuletzt freigegeben von ${le.source}, ${new Date(le.time * 1000).toLocaleTimeString("de-DE")}` : "";
  const opt = $(`#linuxState option[value="${s.linux.state}"]`);
  $("#linuxInfo").textContent = `Zustand: ${opt ? opt.textContent : s.linux.state} ` +
    `(${s.linux.source === "api" ? "von der Robotersoftware" + (s.linux.note ? ", sie " + s.linux.note : "") : "fest eingestellt"}), ` +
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
const STOPS = ["MOTION_STOP_NOW", "MOTION_STOP_PLANNED", "DRIVE_STOP_NOW"];
$$("button[data-cmd]").forEach((b) => b.addEventListener("click", async () => {
  if (b.dataset.confirm && !confirm(b.dataset.confirm)) return;
  const args = b.dataset.args ? b.dataset.args.split(",").map(Number) : [];
  const out = $("#cmdResult"), stop = STOPS.includes(b.dataset.cmd);
  out.className = "";
  out.textContent = "…";
  try {
    const r = await api("/api/command", { command: b.dataset.cmd, args }, 2000);
    let text = `${b.textContent}: ${r.result_text}${r.reason_text ? " – " + r.reason_text : ""}`;
    if (b.dataset.cmd === "FAULT_ACKNOWLEDGE") {
      text = r.detail ? `${r.detail} Fehler quittiert` : "Nichts quittiert: Die Ursache steht noch an, oder es gibt keinen quittierbaren Fehler.";
    }
    out.textContent = text;
    if (r.result > 1) out.className = "error";
  } catch (e) {
    const lost = e.name === "TimeoutError" || e.name === "TypeError";
    out.className = "error";
    out.textContent = `${b.textContent}: ${lost ? "nicht bestätigt" : e.message}${stop ? ". Stopp-Taster am Roboter benutzen!" : ""}`;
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
  if (raw === null) {
    $("#paramMsg").textContent = "Bitte eine Zahl eingeben, mit Komma statt Punkt" + (UNITS[p.einheit] ? "." : " und ohne Nachkommastellen.");
    $("#paramMsg").className = "error";
    return;
  }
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
  const moving = motionState === null ? " Der Zustand der Antriebe ist gerade unbekannt." : motionState ? " Die Antriebe sind gerade nicht gesperrt." : "";
  if (question && !confirm(question + moving)) return;
  try {
    const r = await api(path, {});
    $("#paramMsg").textContent = r.status_text; $("#paramMsg").className = r.status === 0 ? "muted" : "error";
  } catch (e) {
    $("#paramMsg").textContent = e.message; $("#paramMsg").className = "error";
  }
  await loadParams();
}
$("#reloadParams").addEventListener("click", loadParams);
$("#saveParams").addEventListener("click", () => paramOp("/api/params/save", "Alle aktiven Werte dauerhaft speichern? Das geht nur bei gesperrten Antrieben."));
$("#revertParams").addEventListener("click", () => paramOp("/api/params/revert", "Ungespeicherte Änderungen verwerfen? Die gespeicherten Werte gelten sofort."));
$("#restoreParams").addEventListener("click", () => paramOp("/api/params/restore",
  "Alle Einstellungen außer dem Abgleich auf die Startwerte setzen? Sie gelten sofort, dauerhaft erst nach „Speichern“."));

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
  if (!confirm(`Firmware „${f.name}“ (${f.size} Byte) auf die PMU übertragen? Die Arme müssen abgelegt sein. ` +
    "Die Antriebe bleiben während des Updates gesperrt.")) return;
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
    await api("/api/linux", { state: $("#linuxState").value, flags, park: $("#linuxPark").checked });
    $("#simReply").textContent = "Linux-Zustand übernommen";
  } catch (e) {
    $("#simReply").textContent = e.message;
  }
});

// ---- line charts for recordings and trend ----------------------------------------------------------------------
// One unit per chart (never two y-axes); up to three series in the validated colours --s1..--s3, a legend plus the
// series name at the line end, and a crosshair with all values on hover.
function niceTicks(lo, hi, n) {
  if (!(hi > lo)) { lo -= 1; hi += 1; }
  const raw = (hi - lo) / n, mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((x) => x >= raw);
  const ticks = [];
  for (let v = Math.floor(lo / step) * step; v <= hi + step * 0.001; v += step) ticks.push(+v.toFixed(9));
  if (ticks[ticks.length - 1] < hi) ticks.push(+(ticks[ticks.length - 1] + step).toFixed(9));
  return ticks;
}

const charts = [];
window.addEventListener("resize", () => charts.forEach((c) => c.isConnected && c.redraw && c.redraw()));

function lineChart(box, cfg) {
  box.replaceChildren();
  const title = document.createElement("h5");
  title.textContent = cfg.title;
  const legend = document.createElement("div");
  legend.className = "legend";
  if (cfg.series.length > 1) {
    cfg.series.forEach((s, i) => {
      const item = document.createElement("span"), sw = document.createElement("i");
      sw.className = "sw" + (i + 1);
      item.append(sw, s.name);
      legend.append(item);
    });
  }
  const canvas = document.createElement("canvas");
  const tip = document.createElement("div");
  tip.className = "tip hidden";
  box.append(title, legend, canvas, tip);
  const n = cfg.x.length;
  const all = cfg.series.flatMap((s) => s.values).filter((v) => v !== null && v !== undefined);
  const ticks = niceTicks(all.length ? Math.min(...all) : 0, all.length ? Math.max(...all) : 1, 4);
  const lo = ticks[0], hi = ticks[ticks.length - 1];
  let geo = null;

  function draw(hover) {
    const dpr = window.devicePixelRatio || 1, w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w) return;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    const g = canvas.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    const css = getComputedStyle(document.body), v = (name) => css.getPropertyValue(name).trim();
    const L = 44, R = cfg.series.length > 1 ? 92 : 10, T = 8, B = 22;
    const x0 = cfg.x[0], x1 = cfg.x[n - 1];
    const X = (x) => L + ((x - x0) / (x1 - x0 || 1)) * (w - L - R);
    const Y = (y) => T + ((hi - y) / (hi - lo)) * (h - T - B);
    geo = { X, L, R, w };
    g.font = "11px system-ui";
    g.lineWidth = 1;
    ticks.forEach((t) => {
      g.strokeStyle = v("--grid");
      g.beginPath(); g.moveTo(L, Y(t)); g.lineTo(w - R, Y(t)); g.stroke();
      g.fillStyle = v("--muted");
      g.textAlign = "right";
      g.fillText(de(t, cfg.digits), L - 6, Y(t) + 4);
    });
    g.textAlign = "center";                                 /* round x ticks inside the range, never overlapping */
    let right = -Infinity;
    niceTicks(x0, x1, Math.max(3, Math.floor((w - L - R) / 55))).filter((t) => t >= x0 && t <= x1).forEach((t) => {
      const label = cfg.xText(t), half = g.measureText(label).width / 2, cx = X(t);
      if (cx - half < right + 8 || cx - half < 2 || cx + half > w - R + (R > 20 ? -4 : 8)) return;
      g.fillText(label, cx, h - 6);
      right = cx + half;
    });
    if (cfg.marker !== undefined && cfg.marker >= x0 && cfg.marker <= x1) {
      g.strokeStyle = v("--muted");
      g.setLineDash([4, 3]);
      g.beginPath(); g.moveTo(X(cfg.marker), T); g.lineTo(X(cfg.marker), h - B); g.stroke();
      g.setLineDash([]);
      g.textAlign = "left";
      g.fillText("Auslöser", X(cfg.marker) + 4, T + 10);
    }
    g.lineWidth = 2;
    g.lineJoin = "round";
    const ends = [];
    cfg.series.forEach((s, i) => {
      g.strokeStyle = v("--s" + (i + 1));
      g.beginPath();
      let on = false, last = null;
      s.values.forEach((y, j) => {
        if (y === null || y === undefined) { on = false; return; }
        if (on) g.lineTo(X(cfg.x[j]), Y(y)); else { g.moveTo(X(cfg.x[j]), Y(y)); on = true; }
        last = y;
      });
      g.stroke();
      if (last !== null) ends.push({ name: s.name, y: Y(last) });
    });
    if (cfg.series.length > 1) {                            /* names at the line ends, pushed apart */
      ends.sort((a, b) => a.y - b.y);
      for (let k = 1; k < ends.length; k++) ends[k].y = Math.max(ends[k].y, ends[k - 1].y + 13);
      g.fillStyle = v("--text");
      g.textAlign = "left";
      ends.forEach((e) => g.fillText(e.name, w - R + 6, e.y + 4));
    }
    if (hover !== null) {
      const xh = X(cfg.x[hover]);
      g.strokeStyle = v("--muted");
      g.lineWidth = 1;
      g.beginPath(); g.moveTo(xh, T); g.lineTo(xh, h - B); g.stroke();
      cfg.series.forEach((s, i) => {
        const y = s.values[hover];
        if (y === null || y === undefined) return;
        g.beginPath();
        g.arc(xh, Y(y), 4, 0, 2 * Math.PI);
        g.fillStyle = v("--s" + (i + 1));
        g.fill();
        g.lineWidth = 2;
        g.strokeStyle = v("--card");
        g.stroke();
      });
    }
  }

  canvas.addEventListener("mousemove", (ev) => {
    if (!geo || n < 2) return;
    const r = canvas.getBoundingClientRect(), mx = ev.clientX - r.left;
    const xv = cfg.x[0] + ((mx - geo.L) / (geo.w - geo.L - geo.R)) * (cfg.x[n - 1] - cfg.x[0]);
    let idx = 0;
    for (let j = 1; j < n; j++) if (Math.abs(cfg.x[j] - xv) < Math.abs(cfg.x[idx] - xv)) idx = j;
    draw(idx);
    tip.replaceChildren();
    const head = document.createElement("div");
    head.textContent = cfg.xText(cfg.x[idx]);
    tip.append(head);
    cfg.series.forEach((s, i) => {
      const line = document.createElement("div"), sw = document.createElement("i");
      sw.className = "sw" + (i + 1);
      const y = s.values[idx];
      line.append(sw, `${s.name}: ${y === null || y === undefined ? "–" : de(y, cfg.digits)} ${cfg.unit}`);
      tip.append(line);
    });
    tip.classList.remove("hidden");
    const left = geo.X(cfg.x[idx]) + 14;
    tip.style.left = `${left + tip.offsetWidth > box.clientWidth ? left - tip.offsetWidth - 28 : left}px`;
    tip.style.top = "40px";
  });
  canvas.addEventListener("mouseleave", () => { draw(null); tip.classList.add("hidden"); });
  box.redraw = () => draw(null);
  charts.push(box);
  draw(null);
}

// ---- recordings ------------------------------------------------------------------------------------------------
const PMU_STATES = ["startet", "wartet auf Linux", "läuft", "fährt herunter", "Fehler", "Update"];
const MOTION_STATES = ["gesperrt", "warnt und prüft", "gibt frei", "freigegeben", "stoppt geordnet", "hält die Arme ohne Rechner", "nur Arme"];
const INPUT_NAMES = ["MAIN_FAULT_ESP_N", "MOTION_FLT_ESP_N", "MOTION_TEMP_FLT_ESP_N", "CHOP_FAULT_ESP_N", "CHOP_ACTIVE_N",
  "INA_ALERT_N", "MOTION_ARMED_SENSE", "MOTION_PERMIT_SENSE", "CHOP_READY_GPIO_N", "PC_EFUSE_FAULT_GPIO_N", "BUTTON_INT_N", "DRIVE_FLT_ESP_N"];
const OUTPUT_NAMES = ["ESP_MAIN_HOLD", "ESP_MOTION_REQUEST", "ESP_MOTION_RESET", "WDI bedient", "ESP_DRIVE_REQUEST"];
let currentRec = null, currentBlock = "fast";
const when = (unix, uptimeMs) => (unix ? new Date(unix * 1000).toLocaleString("de-DE")
  : `${de(uptimeMs / 1000, 1)} s nach Start (Uhrzeit noch unbekannt)`);

$("#recList").addEventListener("click", async () => {
  $("#recMsg").textContent = "Lese Liste …";
  try {
    const r = await api("/api/recordings");
    const t = $("#recTable");
    t.innerHTML = "<tr><th>Nr.</th><th>Auslöser</th><th>Zeit</th><th>Größe</th><th></th></tr>";
    r.recordings.sort((a, b) => b.seq - a.seq).forEach((rec) => {
      const row = t.insertRow();
      [String(rec.seq), `${rec.text || rec.name} (0x${rec.code.toString(16).padStart(4, "0")})`,
        rec.unix_s ? new Date(rec.unix_s * 1000).toLocaleString("de-DE") : "unbekannt",
        `${de(rec.size / 1024, 1)} KB`].forEach((x) => { row.insertCell().textContent = x; });
      const c = row.insertCell(), show = document.createElement("button");
      show.textContent = "Anzeigen";
      show.addEventListener("click", () => openRecording(rec.slot));
      const csv = document.createElement("a");
      csv.href = `/api/recordings/${rec.slot}.csv`;
      csv.textContent = "CSV";
      const bin = document.createElement("a");
      bin.href = `/api/recordings/${rec.slot}.bin`;
      bin.textContent = "Rohdaten";
      c.append(show, csv, bin);
    });
    $("#recMsg").textContent = r.recordings.length ? `${r.recordings.length} Aufzeichnungen, neueste zuerst.`
      : "Keine Aufzeichnung gespeichert.";
  } catch (e) {
    $("#recMsg").textContent = e.message;
  }
});

async function openRecording(slot) {
  $("#recMsg").textContent = "Lese Aufzeichnung … (am Roboter bis etwa 10 s)";
  try {
    currentRec = await api(`/api/recordings/${slot}`);
    $("#recMsg").textContent = "";
    $("#recView").classList.remove("hidden");
    $("#recTitle").textContent = `Aufzeichnung ${currentRec.seq}: ${currentRec.text || currentRec.name}`;
    $("#recInfo").textContent = `${when(currentRec.unix_s, currentRec.uptime_ms)} · Firmware ${currentRec.firmware_version} · ` +
      (currentRec.header_ok && currentRec.data_ok ? "Prüfsummen in Ordnung" : "Prüfsummen FEHLERHAFT – Daten nicht verlässlich");
    $("#recInfo").className = currentRec.header_ok && currentRec.data_ok ? "muted" : "error";
    drawRecording();
  } catch (e) {
    $("#recMsg").textContent = e.message;
  }
}

$$("button[data-block]").forEach((b) => b.addEventListener("click", () => {
  currentBlock = b.dataset.block;
  $$("button[data-block]").forEach((x) => x.classList.toggle("active", x === b));
  if (currentRec) drawRecording();
}));

function drawRecording() {
  const blk = currentRec[currentBlock], c = blk.columns;
  const xText = (t) => `${de(t, currentBlock === "fast" ? 2 : 1)} s`;
  const common = { x: c.t, xText, marker: 0 };
  lineChart($("#plotV"), { ...common, title: "Spannungen (V)", unit: "V", digits: 2, series: [
    { name: "Akku", values: c.batt_v }, { name: "Motion-Bus", values: c.motion_v }, { name: "Räder/Lift", values: c.drive_v }] });   // Systembus: Tabelle und CSV
  lineChart($("#plotA"), { ...common, title: "Ströme (A)", unit: "A", digits: 2, series: [
    { name: "Akku", values: c.batt_a }, { name: "Antriebe", values: c.motion_a }, { name: "Laden", values: c.charge_a }] });
  lineChart($("#plotT"), { ...common, title: "Temperaturen (°C)", unit: "°C", digits: 1, series: [
    { name: "TH20", values: c.th20_c }, { name: "TH21", values: c.th21_c }, { name: "Bremswid.", values: c.j15_c }] });
  const f = currentRec.fast.columns, i = currentRec.fast.trigger_index;
  const val = (x, d, u) => (x === null || x === undefined ? "–" : `${de(x, d)} ${u}`);
  const bits = (word, names, k) => names.filter((_, b) => ((word >> b) & 1) === k).join(", ") || "keine";
  const rows = [
    ["Akku", val(f.batt_v[i], 2, "V")], ["Akkustrom", val(f.batt_a[i], 2, "A")], ["Systembus", val(f.sys_v[i], 2, "V")],
    ["Motion-Bus", val(f.motion_v[i], 2, "V")], ["Räder und Lift", val(f.drive_v[i], 2, "V")], ["Antriebsstrom", val(f.motion_a[i], 2, "A")],
    ["Ladestrom", val(f.charge_a[i], 2, "A")], ["TH20 / TH21 / Bremswiderstand",
      `${val(f.th20_c[i], 1, "°C")} / ${val(f.th21_c[i], 1, "°C")} / ${val(f.j15_c[i], 1, "°C")}`],
    ["PMU", PMU_STATES[f.pmu_state[i]] || "?"], ["Antriebe", MOTION_STATES[f.motion_state[i]] || "?"],
    ["Stufen Unterspannung / Temperatur / Strom", `${f.uv_stage[i]} / ${f.temp_stage[i]} / ${f.current_stage[i]}`],
    ["Eingänge mit Pegel low (bei …_N heißt das: aktiv)", bits(f.inputs[i], INPUT_NAMES, 0)],
    ["Ausgänge an", bits(f.outputs[i], OUTPUT_NAMES, 1)],
  ];
  const t = $("#recAtTrigger");
  t.replaceChildren();
  rows.forEach(([k, x]) => { const r = t.insertRow(); r.insertCell().textContent = k; r.insertCell().textContent = x; });
}

// ---- trend -----------------------------------------------------------------------------------------------------
$("#trendLoad").addEventListener("click", async () => {
  $("#trendMsg").textContent = "Lese Verlauf …";
  try {
    const r = await api(`/api/trend?count=${$("#trendCount").value}`);
    const e = r.entries;
    if (e.length < 2) { $("#trendMsg").textContent = "Noch zu wenige Einträge."; return; }
    const bySeq = new Map(e.map((x) => [x.seq, x]));
    const timed = e.filter((x) => x.unix_s);
    const longSpan = timed.length > 1 && timed[timed.length - 1].unix_s - timed[0].unix_s > 86400;
    const fmtTime = longSpan ? { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }
      : { hour: "2-digit", minute: "2-digit", second: r.period_s < 60 ? "2-digit" : undefined };
    const xText = (s) => {
      const x = bySeq.get(Math.round(s));
      return x && x.unix_s ? new Date(x.unix_s * 1000).toLocaleString("de-DE", fmtTime) : `Nr. ${Math.round(s)}`;
    };
    const col = (k) => e.map((x) => x[k]);
    const common = { x: col("seq"), xText };
    lineChart($("#trendV"), { ...common, title: "Akku (V)", unit: "V", digits: 2, series: [
      { name: "kleinster", values: col("batt_min_v") }, { name: "Mittel", values: col("batt_mean_v") }] });
    lineChart($("#trendA"), { ...common, title: "Ströme (A)", unit: "A", digits: 1, series: [
      { name: "Akku max.", values: col("batt_max_a") }, { name: "Akku Mittel", values: col("batt_mean_a") },
      { name: "Antriebe max.", values: col("motion_max_a") }] });
    lineChart($("#trendT"), { ...common, title: "Temperaturen, größter Wert (°C)", unit: "°C", digits: 1, series: [
      { name: "Platine", values: col("board_max_c") }, { name: "Bremswid.", values: col("j15_max_c") }] });
    const minutes = (e.length * r.period_s) / 60;
    const span = minutes < 120 ? `${Math.round(minutes)} min` : `${de(minutes / 60, 1)} h`;
    $("#trendMsg").textContent = `${e.length} Einträge, je ${r.period_s} s, zusammen etwa ${span} Betrieb.`;
  } catch (err) {
    $("#trendMsg").textContent = err.message;
  }
});

start();
