/* Bedienung: Wiedergabe der Fahrten, Kurven, Logs, Arbeitsstand. */
{
const $ = id => document.getElementById(id), neu = (art, text, klasse) => { const e = document.createElement(art); if (text != null) e.textContent = text; if (klasse) e.className = klasse; return e; };
const zahl = (w, s = 2) => w.toLocaleString('de-DE', {minimumFractionDigits: s, maximumFractionDigits: s});
const uhr = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
const LIDAR = [0.160, 0, 0.1638];
let szene = null, zuhause = null, fahrt = null, t = 0, laeuft = false, tempo = 1, letzte = 0, letzterScan = -1, letzteWolke = -1, letzteKarte = -1, letzterPlan = -1, letzteSpur = -1, dran = -1;

/* ---------- Reiter ---------- */
const reiter = ['fahrt', 'logs', 'stand'];
function zeigeReiter(name) {
  reiter.forEach(r => { $(r).hidden = r !== name; $('t-' + r).setAttribute('aria-selected', r === name); });
  if (name === 'fahrt') kurven(); if (name === 'logs') folge(true);
}
reiter.forEach((r, i) => {
  $('t-' + r).onclick = () => zeigeReiter(r);
  $('t-' + r).onkeydown = e => { const d = {ArrowRight: 1, ArrowLeft: -1}[e.key]; if (d) { const n = reiter[(i + d + 3) % 3]; zeigeReiter(n); $('t-' + n).focus(); } };
});

/* ---------- Kamera und Ebenen ---------- */
const BLICKE = [['folgen', 'Folgen'], ['oben', 'Oben'], ['frei', 'Frei'], ['robotersicht', 'Kamerasicht']];
function blick(art) { szene?.blick(art); [...$('blick').children].forEach(b => b.setAttribute('aria-pressed', b.dataset.art === art)); malen = true; }
BLICKE.forEach(([art, text]) => { const b = neu('button', text); b.dataset.art = art; b.onclick = () => blick(art); $('blick').append(b); });
const EBENEN = [['stl', 'Kleiner Lidar (STL-27L)', '#ff4b55', true], ['l2', 'Unitree L2', '#35bdf2', true], ['karte', 'Karte des Roboters', '#ffd13c', false],
  ['spur', 'Gefahrener Weg', '#ff6a2b', true], ['plan', 'Geplanter Weg', '#ffe08a', true], ['waende', 'Wände in voller Höhe', '#f2ece1', false]];
EBENEN.forEach(([name, text, farbe, an]) => {
  const l = neu('label'), c = neu('input'), i = neu('i'); c.type = 'checkbox'; c.checked = an; c.id = 'e-' + name; i.style.background = farbe; l.append(c, i, text);
  c.onchange = () => { szene?.ebene(name, c.checked); malen = true; }; $('ebenen').lastElementChild.append(l);
});

/* ---------- Fahrt laden ---------- */
const f32 = s => new Float32Array(roh(s)), entrollen = (s, n) => { const a = new Uint8Array(roh(s)), z = new Uint8Array(n); let k = 0; for (let i = 0; i < a.length; i += 2) { z.fill(a[i], k, k + a[i + 1]); k += a[i + 1]; } return z; };
async function holen(pfad, was) {
  const a = await fetch(pfad); if (!a.ok) throw new Error(`${was} nicht gefunden (${a.status})`);
  if (!a.body?.getReader) return a.json();
  const l = a.body.getReader(), teile = []; let n = 0;
  for (;;) { const {done, value} = await l.read(); if (done) break; teile.push(value); n += value.length; if (was) $('laden').textContent = `${was} laden: ${zahl(n / 1e6, 1)} MB`; }
  return JSON.parse(await new Blob(teile).text());
}
const wohnungen = {};
async function einziehen(name) {
  wohnungen[name] ??= await holen(`daten/${name}.json`, 'Wohnung');
  if (zuhause !== wohnungen[name]) { zuhause = wohnungen[name]; szene.zuhause(zuhause); }
}
async function ladeFahrt(e, beginn = 0) {
  $('laden').hidden = false; laeuft = false; knopf();
  try {
    const d = await holen('daten/fahrten/' + e.datei, 'Fahrt'); await einziehen(d.zuhause || 'zuhause_1'); szene.dazu(d.dazu || []); szene.traegt(d.traegt);
    for (const k in d.spur) if (typeof d.spur[k] === 'string') d.spur[k] = f32(d.spur[k]);
    if (d.scans) d.scans.mm = new Uint16Array(roh(d.scans.mm));
    if (d.l2) { d.l2.p = new Int16Array(roh(d.l2.p)); d.l2.ab = [0]; d.l2.n.forEach((n, i) => d.l2.ab.push(d.l2.ab[i] + n)); }
    for (const w of d.menschen?.wer || []) for (const k in w) w[k] = f32(w[k]);
    for (const b of Object.values(d.arme || {})) b.grad = new Int16Array(roh(b.grad));
    (d.karten || []).forEach(k => k.zellen = entrollen(k.zellen, k.b * k.h));
    fahrt = Object.assign(d, {eintrag: e}); szene.bewegteArme(d.arme, lage); t = Math.min(beginn, d.dauer); letzterScan = letzteWolke = letzteKarte = letzterPlan = letzteSpur = dran = -1;
    $('zeit').max = d.dauer; $('start').disabled = false; $('verlauf').hidden = false;
    $('marken').replaceChildren(...(d.marken || []).map(m => { const i = neu('i', null, m[1]); i.style.left = 100 * m[0] / d.dauer + '%'; i.title = m[2]; return i; }));
    szene.scan(null, LIDAR, null); szene.wolke(null); szene.zeigeKarte(null); szene.plan([]); szene.spur([]);
    ergebnis(); logsBauen(); liste(); stellen(); blick(szene.art()); kurven(); $('laden').hidden = true;
  } catch (f) { $('laden').textContent = 'Die Fahrt lässt sich nicht laden: ' + f.message; }
}

/* ---------- Wiedergabe ---------- */
const suche = (zeiten, z) => { let a = 0, b = zeiten.length; while (a < b) { const m = (a + b) >> 1; if (zeiten[m] <= z) a = m + 1; else b = m; } return a - 1; };
const an = (feld, z) => { const s = fahrt.spur[feld]; if (!s || !s.length) return 0; const i = Math.min(s.length - 1, Math.max(0, z / fahrt.takt)), k = Math.floor(i), r = i - k, n = Math.min(s.length - 1, k + 1); let d = s[n] - s[k]; if (feld === 'yaw') d = Math.atan2(Math.sin(d), Math.cos(d)); return s[k] + d * r; };
const lage = z => ({x: an('x', z), y: an('y', z), yaw: an('yaw', z), nick: an('nick', z), roll: an('roll', z), hoehe: an('hoehe', z), radL: an('radL', z), radR: an('radR', z)});
/* Zwischen zwei Lagen gleitet, wer geht; Drehung und Schritt gelten ab der nächsten. */
const menschen = z => (fahrt.menschen?.wer || []).map(w => {
  const i = Math.min(w.x.length - 1, z / fahrt.menschen.takt), k = Math.floor(i), n = Math.min(w.x.length - 1, k + 1), m = f => w[f][k] + (w[f][n] - w[f][k]) * (i - k);
  return {x: m('x'), y: m('y'), weg: m('weg'), yaw: w.yaw[k], geht: w.geht[k]};
});
let malen = true;
function stellen() {
  if (!fahrt || !szene) return; const p = lage(t); szene.stelle(p); szene.armeJetzt(t); szene.menschen(menschen(t)); malen = true;
  if (fahrt.scans) {
    const s = fahrt.scans, i = suche(s.t, t);
    if (i !== letzterScan) {
      letzterScan = i;
      if (i < 0) szene.scan(null, LIDAR, null); else {
        const q = lage(s.t[i]), c = Math.cos(q.yaw), w = Math.sin(q.yaw), ox = q.x + c * LIDAR[0], oy = q.y + w * LIDAR[0], xyz = [], rand = new Float32Array(s.n * 2).fill(NaN);
        for (let k = 0; k < s.n; k++) { const m = s.mm[i * s.n + k]; if (!m) continue; const a = s.winkel0 + k * s.schritt + q.yaw, r = m / 1000, x = ox + r * Math.cos(a), y = oy + r * Math.sin(a); rand[2 * k] = x; rand[2 * k + 1] = y; xyz.push(x, y, LIDAR[2]); }
        szene.scan(new Float32Array(xyz), [ox, oy, LIDAR[2]], rand);
      }
    }
  }
  if (fahrt.l2) {
    const s = fahrt.l2; let i = suche(s.t, t);
    // Fällt der L2 aus, verschwinden seine Punkte. Zwischen zwei Wolken liegt sonst immer etwa dieselbe Zeit.
    s.pause ??= s.t.slice(1).map((z, k) => z - s.t[k]).sort((a, b) => a - b)[s.t.length >> 1] || 1;
    if (i >= 0 && t - s.t[i] > 2 * s.pause + 0.5) i = -1;
    if (i !== letzteWolke) { letzteWolke = i; if (i < 0) szene.wolke(null); else { const a = s.p.subarray(3 * s.ab[i], 3 * s.ab[i + 1]), o = new Float32Array(a.length); for (let k = 0; k < a.length; k++) o[k] = a[k] * s.schritt; szene.wolke(o); } }
  }
  if (fahrt.karten?.length) { const i = suche(fahrt.karten.map(k => k.t), t); if (i !== letzteKarte) { letzteKarte = i; szene.zeigeKarte(fahrt.karten[i]); } }
  if (fahrt.plaene?.length) { const i = suche(fahrt.plaene.map(k => k.t), t); if (i !== letzterPlan) { letzterPlan = i; szene.plan(i < 0 ? [] : fahrt.plaene[i].xy); } }
  const n = Math.floor(t / fahrt.takt / 4);
  if (n !== letzteSpur) { letzteSpur = n; const xy = []; for (let i = 0; i <= n * 4 && i < fahrt.spur.x.length; i += 4) { const x = fahrt.spur.x[i], y = fahrt.spur.y[i], l = xy.length; if (!l || Math.hypot(x - xy[l - 2], y - xy[l - 1]) > 0.02) xy.push(x, y); } szene.spur(xy); }
  $('zeit').value = t; $('uhr').textContent = `${uhr(t)} / ${uhr(fahrt.dauer)}`;
  const W = [[zahl(Math.abs(an('v', t))), 'm/s'], [zahl(an('abstand', t)), 'm Abstand'], [raum(p.x, p.y), 'hier']];
  if (!$('werte').children.length) W.forEach(() => { const d = neu('div'); d.append(neu('b'), neu('span')); $('werte').append(d); });
  W.forEach(([w, n], i) => { const [b, s] = $('werte').children[i].children; if (b.textContent !== w) b.textContent = w; if (s.textContent !== n) s.textContent = n; });
  if (!$('logs').hidden) folge(false); if (!$('fahrt').hidden) kurven();
}
const raum = (x, y) => { const r = zuhause?.raeume.find(r => x >= r.box[0] && x <= r.box[1] && y >= r.box[2] && y <= r.box[3]); return r ? r.titel : 'Tür'; };
function knopf() { $('zeichen').setAttribute('d', laeuft ? 'M6 4h4v16H6zM14 4h4v16h-4z' : 'M7 4l13 8-13 8z'); $('start').setAttribute('aria-label', laeuft ? 'Anhalten' : 'Abspielen'); }
$('start').disabled = true;
$('start').onclick = () => { if (!fahrt) return; if (!laeuft && t >= fahrt.dauer - 0.05) t = 0; laeuft = !laeuft; letzte = performance.now(); knopf(); };
$('zeit').oninput = e => { t = +e.target.value; stellen(); };
$('tempo').onclick = () => { tempo = {1: 2, 2: 5, 5: 10, 10: 1}[tempo]; $('tempo').textContent = tempo + '×'; };
$('bild').onkeydown = e => { if (e.key === ' ') { e.preventDefault(); $('start').click(); } };
function bildschleife(j) {
  if (laeuft && fahrt) { t = Math.min(fahrt.dauer, t + (j - letzte) / 1000 * tempo); if (t >= fahrt.dauer) { laeuft = false; knopf(); } stellen(); }
  letzte = j; szene.malen(); requestAnimationFrame(bildschleife);
}

/* ---------- Kurven ---------- */
function kurve(id, reihen, hoch, einheit) {
  const c = $(id), b = c.clientWidth, h = c.clientHeight, d = Math.min(devicePixelRatio || 1, 2); if (!b) return; if (c.width !== b * d) { c.width = b * d; c.height = h * d; }
  const x = c.getContext('2d'), st = getComputedStyle(document.body), leise = getComputedStyle($('uhr').parentElement.parentElement.nextElementSibling.querySelector('h3')).color, L = 34, R = 6, O = 8, U = 18, X = z => L + z / fahrt.dauer * (b - L - R), Y = w => O + (1 - Math.min(1, w / hoch)) * (h - O - U);
  x.setTransform(d, 0, 0, d, 0, 0); x.clearRect(0, 0, b, h); x.font = '12px Archivo, sans-serif'; x.fillStyle = leise; x.strokeStyle = leise; x.lineWidth = 1;
  for (const w of [0, hoch]) { x.globalAlpha = 0.35; x.beginPath(); x.moveTo(L, Y(w)); x.lineTo(b - R, Y(w)); x.stroke(); x.globalAlpha = 1; x.fillText(zahl(w, w && w < 1 ? 2 : 0), 0, Y(w) + 4); }
  x.fillText('0:00', L, h - 3); x.textAlign = 'right'; x.fillText(uhr(fahrt.dauer), b - R, h - 3); x.textAlign = 'left';
  for (const [feld, farbe, breite] of reihen) { const s = fahrt.spur[feld]; if (!s) continue; x.strokeStyle = farbe === 'ink' ? st.color : farbe; x.lineWidth = breite; x.beginPath(); const m = Math.max(1, Math.floor(s.length / b / 1.5)); for (let i = 0; i < s.length; i += m) x[i ? 'lineTo' : 'moveTo'](X(i * fahrt.takt), Y(Math.abs(s[i]))); x.stroke(); }
  x.strokeStyle = '#ff6a2b'; x.lineWidth = 2; x.beginPath(); x.moveTo(X(t), O - 4); x.lineTo(X(t), h - U); x.stroke();
  let lx = L + 6; for (const [feld, farbe, , name] of reihen) if (name) { x.fillStyle = farbe === 'ink' ? st.color : farbe; x.fillRect(lx, h - 12, 12, 3); x.fillStyle = leise; if (reihen.length > 1) { x.fillText(name, lx + 40, h - 3); lx += 60 + x.measureText(name).width; } }
}
function kurven() { if (!fahrt || $('fahrt').hidden) return; kurve('k-tempo', [['vSoll', '#8aa8a3', 1.5], ['v', 'ink', 2]], fahrt.vMax || 0.15); kurve('k-abstand', [['abstand', 'ink', 2]], 1); }
for (const id of ['k-tempo', 'k-abstand']) { $(id).onpointerdown = $(id).onpointermove = e => { if (!fahrt || !(e.buttons & 1)) return; t = Math.min(fahrt.dauer, Math.max(0, (e.offsetX - 34) / ($(id).clientWidth - 40) * fahrt.dauer)); stellen(); }; $(id).style.touchAction = 'pan-y'; }
const kurvenGroesse = new ResizeObserver(kurven); kurvenGroesse.observe($('k-tempo'));

/* ---------- Ergebnis und Liste ---------- */
let eintraege = [];
function ergebnis() {
  const e = fahrt.eintrag, z = neu('div', null, 'zahlen'); (fahrt.zahlen || []).forEach(([w, n]) => { const d = neu('div'); d.append(neu('b', w), neu('span', n)); z.append(d); });
  $('ergebnis').replaceChildren(neu('h2', e.titel), neu('p', e.text), z);
}
function liste() {
  const zeile = e => { const b = neu('button'); b.append(neu('i', null, e.gut ? 'gut' : 'schlecht'), neu('strong', e.titel), neu('span', `${e.gut ? 'geschafft' : 'nicht geschafft'}, ${e.zeit}`)); if (fahrt?.eintrag === e) b.setAttribute('aria-current', 'true'); b.onclick = () => ladeFahrt(e); return b; };
  const orte = [...new Set(eintraege.map(e => e.ort || ''))];              // nach Wohnungen gegliedert, wenn die Liste sie nennt
  $('liste').replaceChildren(...(eintraege.length ? orte.flatMap(o => [...(o ? [neu('h3', o)] : []), ...eintraege.filter(e => (e.ort || '') === o).map(zeile)])
    : [neu('p', 'Noch keine Fahrt aufgezeichnet. Sobald die erste Fahrt durch ist, erscheint sie hier und lässt sich in der Wohnung abspielen.', 'leer')]));
}

/* ---------- Logs ---------- */
/* „Wichtig“ lässt das An- und Abmelden der ROS-Programme weg, das niemand lesen will. */
const WICHTIG = /door_path|motion_gate|mapping_mode|mission|localization|map_manager|room_manager|controller_server|planner_server|bt_navigator|homemy_l2|governor|latch|collision/, LEBEN = /Passing new path|checker was specified|lifecycle|Creating|Configuring|Activating|Cleaning|Server .*connected|bond|subscribed|Subscribed|Using plugin|Initializ|initializ|Received|parameter/i;
const auswahl = {wichtig: ([, s, q, x]) => s !== 'info' || (WICHTIG.test(q) && !LEBEN.test(x)), auffaellig: ([, s]) => s === 'warn' || s === 'fehler', alle: () => true};
let filter = 'wichtig';
[['wichtig', 'Wichtig'], ['auffaellig', 'Warnungen'], ['alle', 'Alle']].forEach(([f, text]) => { const b = neu('button', text); b.setAttribute('aria-pressed', f === filter); b.onclick = () => { filter = f; [...$('filter').children].forEach(k => k.setAttribute('aria-pressed', k === b)); logsBauen(); folge(true); }; $('filter').append(b); });
let zeilen = [];
function logsBauen() {
  const l = (fahrt?.logs || []).filter(auswahl[filter]); dran = -1;
  zeilen = l.map(([z, s, q, text]) => { const li = neu('li', null, s), r = neu('span'), k = neu('em', q + ' '); r.append(k, text); li.append(neu('span', uhr(z)), r); li.z = z; li.onclick = () => { t = z; stellen(); }; return li; });
  $('zeilen').replaceChildren(...(zeilen.length ? zeilen : [neu('p', fahrt ? 'Keine Einträge in dieser Auswahl.' : 'Die Logs gehören zu einer Fahrt. Noch ist keine aufgezeichnet.', 'leer')]));
}
function folge(sofort) {
  if (!zeilen.length) return; const i = suche(zeilen.map(z => z.z), t + 0.01); if (i === dran && !sofort) return; dran = i;
  zeilen.forEach((z, k) => { z.classList.toggle('dran', k === i); z.classList.toggle('kommt', k > i); });
  const z = zeilen[Math.max(0, i)], p = $('logs'); p.scrollTop = z.offsetTop - p.offsetTop - p.clientHeight * 0.45;
}

/* ---------- Arbeitsstand aus der Datenbank ---------- */
const ZEICHEN = {fertig: 'M4 12l5 5L20 6', laeuft: 'M12 3a9 9 0 1 0 9 9', offen: 'M12 4a8 8 0 1 0 .01 0', wartet: 'M8 5v14M16 5v14'};
const wann = iso => { const d = new Date(iso), m = Math.round((Date.now() - d) / 60000); if (isNaN(m)) return ''; if (m < 1) return 'gerade eben'; if (m < 60) return `vor ${m} min`; const heute = d.toDateString() === new Date().toDateString(), h = d.toLocaleTimeString('de-DE', {hour: '2-digit', minute: '2-digit'}); return heute ? `heute ${h}` : `${d.toLocaleDateString('de-DE', {day: 'numeric', month: 'numeric'})} ${h}`; };
let jetzt = null;
function zeigeJetzt() {
  $('jetzt').hidden = !jetzt; if (!jetzt) { $('gerade').replaceChildren(neu('span', document.documentElement.classList.contains('einzeln') ? 'Diese Datei enthält die Fahrten. Den laufenden Arbeitsstand zeigt der Simulator in der Claude-App.' : 'Der Arbeitsstand ist gerade nicht erreichbar.')); return; }
  $('jetzt').classList.toggle('ruht', !jetzt.arbeitet); $('jetzt').lastElementChild.textContent = jetzt.kurz || jetzt.text;
  $('gerade').replaceChildren(neu('span', jetzt.arbeitet ? 'Daran wird gerade gearbeitet' : 'Letzter Stand'), neu('strong', jetzt.kurz || jetzt.text), ...(jetzt.kurz ? [neu('p', jetzt.text)] : []), neu('span', 'Stand ' + wann(jetzt.zeit)));
}
setInterval(() => jetzt && zeigeJetzt(), 30000);
function zeigeSchritte(l) {
  const f = l.filter(s => s.status === 'fertig').length; $('balken').hidden = !l.length; $('balken').firstElementChild.style.width = 100 * f / Math.max(1, l.length) + '%';
  $('schritte').replaceChildren(...l.map(s => { const li = neu('li', null, s.status), d = neu('div'); li.innerHTML = `<svg viewBox="0 0 24 24" role="img" aria-label="${ZEICHEN[s.status] ? s.status.replace('laeuft', 'läuft') : 'offen'}"><path d="${ZEICHEN[s.status] || ZEICHEN.offen}"/></svg>`; d.append(neu('strong', s.titel)); if (s.notiz) d.append(neu('span', s.notiz)); li.append(d); return li; }));
}
/* Wie weit jedes Teil ist: {stand, stufen: [Name, ...], gruppen: [{titel, zeilen: [{teil, stufe (1 bis n), text}]}]} */
function zeigeGesamtbild(g) {
  const e = $('gesamtbild'); e.hidden = !g?.gruppen?.length; if (e.hidden) { e.replaceChildren(); return; }
  const leiste = k => { const b = neu('span', null, 'stufe'); g.stufen.forEach((_, i) => b.append(neu('i', null, i < k ? 'voll' : ''))); return b; };
  const kopf = neu('ol', null, 'leiter'); g.stufen.forEach((s, i) => { const li = neu('li'); li.append(leiste(i + 1), neu('span', s)); kopf.append(li); });
  const teile = g.gruppen.flatMap(q => { const u = neu('ul'); q.zeilen.forEach(z => { const li = neu('li'); li.append(neu('strong', z.teil), leiste(z.stufe), neu('span', z.text), neu('em', g.stufen[z.stufe - 1] || '')); u.append(li); }); return [neu('h3', q.titel), u]; });
  e.replaceChildren(neu('h2', 'Gesamtbild'), neu('p', 'So weit ist jedes Teil, Stand ' + g.stand, 'leer'), kopf, ...teile);
}
function zeigeFragen(l) {
  if (!l.length) { $('fragen').replaceChildren(); return; } const u = neu('ul');
  l.forEach(f => { const li = neu('li'); li.append(neu('strong', f.frage)); if (f.vorschlag) li.append(neu('span', 'Mein Vorschlag: ' + f.vorschlag)); u.append(li); });
  $('fragen').replaceChildren(neu('h2', 'Offene Fragen an dich'), u, neu('span', 'Antworten am einfachsten im Chat.'));
}
function zeigeProtokoll(l) { $('protokoll').replaceChildren(...(l.length ? l.map(p => { const li = neu('li'); li.append(neu('time', wann(p.zeit)), neu('strong', p.titel)); if (p.text) li.append(neu('span', p.text)); return li; }) : [neu('li', 'Noch keine Einträge.', 'leer')])); }
async function datenbank() {
  const db = await window.claude?.use?.('db').catch(() => null); if (!db) { zeigeJetzt(); return; }
  const weg = () => { if (!jetzt) zeigeJetzt(); }, frist = setTimeout(weg, 10000), stand = db.collection('stand');
  stand.doc('jetzt').onSnapshot(s => { clearTimeout(frist); jetzt = s.exists ? s.data() : null; zeigeJetzt(); }, weg);
  stand.doc('schritte').onSnapshot(s => zeigeSchritte(s.exists ? s.data().liste || [] : []), () => {});
  stand.doc('gesamtbild').onSnapshot(s => zeigeGesamtbild(s.exists ? s.data() : null), () => {});
  stand.doc('fragen').onSnapshot(s => zeigeFragen(s.exists ? s.data().liste || [] : []), () => {});
  db.collection('protokoll').orderBy('zeit', 'desc').limit(60).onSnapshot(s => zeigeProtokoll(s.docs.map(d => d.data())), () => {});
}

/* ---------- Eigenes Programm auf dem Computer ---------- */
const alsDatenUrl = async pfad => { const b = await (await fetch(pfad)).blob(); return new Promise((gut, schlecht) => { const l = new FileReader(); l.onload = () => gut(l.result); l.onerror = schlecht; l.readAsDataURL(b); }); };
async function einbau() {
  const d = await window.claude?.use?.('desktop').catch(() => null), k = $('einbau');
  if (d?.app) {                                                // läuft schon als eigenes Programm
    alsDatenUrl('symbol.png').then(u => d.app.dock.setIcon(u)).catch(() => {});
    d.window.setOptions({width: 1280, height: 820, minWidth: 380, minHeight: 600, backgroundColor: '#0d2422'}).catch(() => {});
    return;
  }
  const zeige = s => {
    if (s === 'cancelled' || s === 'opened') return;           // der Knopf bleibt
    const offen = s === 'installed' && d.install.open; k.hidden = !offen && s !== 'available'; $('einbauhilfe').hidden = !k.hidden;
    k.textContent = offen ? 'Eigenes Programm öffnen' : 'Als Programm installieren';
    k.onclick = () => d.install[offen ? 'open' : 'request']().then(zeige, () => {});
  };
  zeige(await d?.install?.state().catch(() => ''));
}

/* ---------- Beginn ---------- */
async function beginn(alt) {
  zeigeProtokoll([]); zeigeSchritte([]); liste(); logsBauen(); datenbank(); einbau();
  try {
    if (!window.THREE) throw new Error('3D-Bibliothek fehlt');
    szene = Szene($('bild'));
    const [m, f] = await Promise.all([holen('daten/modell.json', 'Roboter'), holen('daten/fahrten.json').catch(() => []), einziehen('zuhause_1')]);
    szene.modell(m); eintraege = f; EBENEN.forEach(([n]) => szene.ebene(n, $('e-' + n).checked));
    const [x, y, yaw] = zuhause.start; szene.stelle({x: x - 0.0906 * Math.cos(yaw), y: y - 0.0906 * Math.sin(yaw), yaw}); blick('folgen'); $('laden').hidden = true; liste(); requestAnimationFrame(bildschleife);
    const e = eintraege.find(e => e.id === alt.id) || eintraege[0]; if (e) await ladeFahrt(e, alt.id === e.id ? alt.t : 0);
    if (alt.reiter) zeigeReiter(alt.reiter);
  } catch (f) { $('laden').hidden = false; $('laden').textContent = 'Die 3D-Ansicht startet nicht: ' + f.message; }
}
const heiss = window.claude?.hot; heiss?.snapshot?.(() => ({id: fahrt?.id, t, reiter: reiter.find(r => !$(r).hidden)}));
if (heiss?.ready) heiss.ready(d => beginn(d || {})); else beginn(heiss?.data || {});
}
