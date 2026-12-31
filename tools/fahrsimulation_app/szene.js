/* 3D-Szene: Wohnung, HomeMY, Laserpunkte, Karte, Weg. Koordinaten wie in der Simulation: Meter, z oben. */
const roh = s => { const b = atob(s), a = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) a[i] = b.charCodeAt(i); return a.buffer; };

function Szene(canvas) {
  THREE.ColorManagement.legacyMode = false;                 // Farben wie im Browser, nicht ausgewaschen
  const T = THREE, r = new T.WebGLRenderer({canvas, antialias: true, powerPreference: 'high-performance'});
  r.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  r.outputEncoding = T.sRGBEncoding; r.toneMapping = T.ACESFilmicToneMapping; r.toneMappingExposure = 1.05;
  r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap; r.shadowMap.autoUpdate = false;
  const welt = new T.Scene(); welt.background = new T.Color('#0d2422');
  const kamera = new T.PerspectiveCamera(46, 1, 0.05, 80); kamera.up.set(0, 0, 1); kamera.position.set(3, -7, 8);
  const griff = new T.OrbitControls(kamera, canvas);
  Object.assign(griff, {enableDamping: true, dampingFactor: 0.12, maxPolarAngle: 1.5, minDistance: 0.7, maxDistance: 60, zoomSpeed: 0.8});
  welt.add(new T.HemisphereLight('#f4fbff', '#8a7862', 1.15));
  const sonne = new T.DirectionalLight('#fff1dc', 2.1); sonne.castShadow = true; sonne.shadow.mapSize.set(2048, 2048);
  sonne.shadow.bias = -0.0006; sonne.shadow.normalBias = 0.02; welt.add(sonne, sonne.target);

  const ebenen = {}, neu = name => { const g = new T.Group(); ebenen[name] = g; welt.add(g); return g; };
  const waendeOben = neu('waende'), karte = neu('karte'), fern = neu('decke');
  const punkte = (farbe, groesse) => {
    const g = new T.BufferGeometry(), m = new T.PointsMaterial({color: farbe, size: groesse, sizeAttenuation: true, toneMapped: false});
    g.setAttribute('position', new T.BufferAttribute(new Float32Array(3), 3)); const p = new T.Points(g, m); p.frustumCulled = false; return p;
  };
  const setzen = (p, werte) => { const g = p.geometry; g.setAttribute('position', new T.BufferAttribute(werte, 3)); g.setDrawRange(0, werte.length / 3); };
  const stl = punkte('#ff4b55', 0.045), l2 = punkte('#35bdf2', 0.032);
  const faecher = new T.Mesh(new T.BufferGeometry(), new T.MeshBasicMaterial({color: '#ff4b55', transparent: true, opacity: 0.13, side: T.DoubleSide, depthWrite: false, toneMapped: false}));
  faecher.frustumCulled = false; neu('stl').add(stl, faecher); neu('l2').add(l2);
  const linie = (farbe, breite) => { const m = new T.Mesh(new T.BufferGeometry(), new T.MeshBasicMaterial({color: farbe, side: T.DoubleSide, toneMapped: false})); m.frustumCulled = false; m.breite = breite; return m; };
  const spur = linie('#ff6a2b', 0.035), plan = linie('#ffe08a', 0.022); neu('spur').add(spur); neu('plan').add(plan);

  /* Band auf dem Boden statt einer 1 Pixel breiten Linie */
  function band(m, xy, z) {
    const n = xy.length / 2, p = [], f = [];
    for (let i = 0; i < n; i++) {
      const a = Math.max(0, i - 1), b = Math.min(n - 1, i + 1);
      let dx = xy[2 * b] - xy[2 * a], dy = xy[2 * b + 1] - xy[2 * a + 1]; const l = Math.hypot(dx, dy) || 1; dx *= m.breite / 2 / l; dy *= m.breite / 2 / l;
      p.push(xy[2 * i] - dy, xy[2 * i + 1] + dx, z, xy[2 * i] + dy, xy[2 * i + 1] - dx, z);
      if (i) { const k = 2 * i; f.push(k - 2, k - 1, k, k, k - 1, k + 1); }
    }
    m.geometry.dispose(); m.geometry = new T.BufferGeometry(); m.geometry.setAttribute('position', new T.Float32BufferAttribute(p, 3)); m.geometry.setIndex(f);
  }

  const boden = {
    parkett(c, w, h) {
      c.fillStyle = '#c79a69'; c.fillRect(0, 0, w, h);
      for (let y = 0, k = 0; y < h; y += 14, k++) for (let x = -((k * 53) % 120); x < w; x += 120) {
        c.fillStyle = `hsl(${29 + (k * 7 + x) % 5} ${40 + (x * 3 + k) % 9}% ${56 + ((x / 120 | 0) * 5 + k * 3) % 9}%)`; c.fillRect(x + .6, y + .6, 118.8, 12.8);
      }
    },
    fliesen(c, w, h) { c.fillStyle = '#b9c2c0'; c.fillRect(0, 0, w, h); for (let y = 0; y < h; y += 60) for (let x = 0; x < w; x += 60) { c.fillStyle = `hsl(165 8% ${84 + ((x + y * 3) / 60) % 4}%)`; c.fillRect(x + 1.2, y + 1.2, 57.6, 57.6); } }
  };
  const mat = (farbe, o) => new T.MeshStandardMaterial(Object.assign({color: farbe, roughness: 0.85, metalness: 0}, o));
  const kante = new T.LineBasicMaterial({color: '#3b2f25', transparent: true, opacity: 0.35});

  function kiste(b, m, gruppe, schatten = true, kanten = true) {
    const g = new T.BoxGeometry(b[1] - b[0], b[3] - b[2], b[5] - b[4]), k = new T.Mesh(g, m);
    k.position.set((b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2); k.castShadow = schatten; k.receiveShadow = true; gruppe.add(k);
    if (kanten) { const e = new T.LineSegments(new T.EdgesGeometry(g), kante); e.position.copy(k.position); gruppe.add(e); }
    return k;
  }

  /* Viele Quader aus einem Stoff in einem Netz: Eine Wohnung aus einer Laserkarte hat über tausend, einzeln ruckelt das Handy. */
  function bund(kisten, m, gruppe, schatten = true) {
    if (!kisten.length) return;
    const muster = new T.BoxGeometry(1, 1, 1), ort = muster.attributes.position.array, blick = muster.attributes.normal.array, ecken = muster.index.array;
    const p = new Float32Array(kisten.length * ort.length), q = new Float32Array(p.length), z = new Uint32Array(kisten.length * ecken.length);
    kisten.forEach((b, i) => {
      for (let k = 0; k < ort.length; k++) { const a = 2 * (k % 3); p[i * ort.length + k] = (b[a] + b[a + 1]) / 2 + ort[k] * (b[a + 1] - b[a]); }
      q.set(blick, i * ort.length); for (let k = 0; k < ecken.length; k++) z[i * ecken.length + k] = ecken[k] + i * ort.length / 3;
    });
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(p, 3)); g.setAttribute('normal', new T.BufferAttribute(q, 3)); g.setIndex(new T.BufferAttribute(z, 1));
    const k = new T.Mesh(g, m); k.castShadow = schatten; k.receiveShadow = true; gruppe.add(k); muster.dispose();
  }

  let grenze = [0, 1, 0, 1], wohnung = null; const hohe = [];              // Türblätter und Schränke, die den Blick auf den Roboter verdecken können
  function zuhause(d) {
    if (wohnung) { welt.remove(wohnung); for (const g of [wohnung, waendeOben]) g.traverse(k => k.geometry?.dispose()); }
    wohnung = new T.Group(); welt.add(wohnung); waendeOben.clear(); fern.clear(); hohe.length = 0;
    const SCHNITT = 1.0, wandM = mat('#f2ece1'), kopfM = mat('#d6cbb9'), obenM = mat('#f2ece1', {transparent: true, opacity: 0.16, depthWrite: false});
    const xs = d.raeume.flatMap(r => [r.box[0], r.box[1]]), ys = d.raeume.flatMap(r => [r.box[2], r.box[3]]);
    grenze = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const legen = (b, art, z) => {
      const w = b[1] - b[0], h = b[3] - b[2], c = document.createElement('canvas'); c.width = Math.round(w * 150); c.height = Math.round(h * 150); boden[art](c.getContext('2d'), c.width, c.height);
      const t = new T.CanvasTexture(c); t.encoding = T.sRGBEncoding; t.anisotropy = 4;
      const p = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshStandardMaterial({map: t, roughness: 0.7})); p.position.set((b[0] + b[1]) / 2, (b[2] + b[3]) / 2, z); p.receiveShadow = true; wohnung.add(p);
    };
    d.raeume.forEach(r => legen(r.box, r.boden, 0)); d.tueren.forEach(t => legen(t.box, 'parkett', 0));
    const waende = d.teile.filter(t => t.art === 'wall').flatMap(t => t.kisten);         // bei SCHNITT gekappt, darüber nur angedeutet
    bund(waende.filter(b => b[4] < SCHNITT).map(b => [...b.slice(0, 5), Math.min(b[5], SCHNITT)]), wandM, wohnung);
    bund(waende.filter(b => b[4] < SCHNITT).map(b => [...b.slice(0, 4), Math.min(b[5], SCHNITT), Math.min(b[5], SCHNITT) + 0.002]), kopfM, wohnung, false);
    bund([...waende.filter(b => b[5] > SCHNITT).map(b => [...b.slice(0, 4), Math.max(b[4], SCHNITT), b[5]]), ...d.teile.filter(t => t.art === 'lintel').flatMap(t => t.kisten)], obenM, waendeOben, false);
    for (const t of d.teile) if (t.art !== 'wall' && t.art !== 'lintel') {
      const davor = wohnung.children.length;
      for (const b of t.kisten) { const k = kiste(b, mat(t.farbe), wohnung, t.art !== 'floor', t.art !== 'floor'); if (b[5] > 0.9 && t.art !== 'floor') hohe.push([b, k.material]); }
      for (const k of wohnung.children.slice(davor)) k.userData.name = t.name;
    }
    const mx = (grenze[0] + grenze[1]) / 2, my = (grenze[2] + grenze[3]) / 2, w = Math.max(grenze[1] - grenze[0], grenze[3] - grenze[2]) * 0.75;
    sonne.position.set(mx - 5, my - 4, 11); sonne.target.position.set(mx, my, 0);
    Object.assign(sonne.shadow.camera, {left: -w, right: w, top: w, bottom: -w, near: 1, far: 26}); sonne.shadow.camera.updateProjectionMatrix();
    r.shadowMap.needsUpdate = true;
  }

  // Gegenstände, die nur bei dieser Fahrt da stehen; einer mit dem Namen eines Möbels steht an dessen Stelle, wie der offene Kleiderschrank.
  // nurKarte: Der steht nur noch auf der Karte des Roboters und ist durchsichtig.
  const extra = new T.Group(); welt.add(extra);
  function dazu(teile) {
    extra.traverse(k => k.geometry?.dispose()); extra.clear();
    for (const t of teile) for (const b of t.kisten) kiste(b, mat(t.farbe, t.nurKarte ? {transparent: true, opacity: 0.45, depthWrite: false} : {}), extra, !t.nurKarte);
    for (const k of wohnung ? wohnung.children : []) if (k.userData.name) k.visible = !teile.some(t => t.name === k.userData.name);
    r.shadowMap.needsUpdate = true;
  }

  /* Menschen, die dem Roboter begegnen: so groß wie in der Simulation (people.py), Hüfte auf 0,84 m */
  const leute = new T.Group(), HUEFTE = 0.84, SCHRITT = 0.55; welt.add(leute);
  function mensch() {
    const m = new T.Group(), hose = mat('#2c3a52'), hemd = mat('#8a6fc4'), haut = mat('#dcae8c'), schuh = mat('#23201f'), haar = mat('#4b372b');
    const teil = (g, farbe, x, y, z, wohin = m) => { const k = new T.Mesh(g, farbe); k.position.set(x, y, z); k.castShadow = k.receiveShadow = true; wohin.add(k); return k; };
    const rolle = (r, l) => new T.CapsuleGeometry(r, l, 6, 14).rotateX(Math.PI / 2);             // steht aufrecht
    const glied = (y, z, bauen) => { const g = new T.Group(); g.position.set(0, y, z); bauen(g); m.add(g); return g; };
    const bein = y => glied(y, HUEFTE, g => { teil(rolle(0.062, 0.66), hose, 0, 0, -0.41, g); teil(new T.SphereGeometry(0.075, 14, 10).scale(1.75, 0.7, 0.62), schuh, 0.05, 0, -HUEFTE + 0.046, g); });
    const arm = y => glied(y, 1.36, g => { teil(rolle(0.042, 0.46), hemd, 0, 0, -0.26, g); teil(new T.SphereGeometry(0.045, 12, 10), haut, 0, 0, -0.56, g); });
    m.beine = [bein(0.1), bein(-0.1)]; m.arme = [arm(0.225), arm(-0.225)];
    teil(rolle(0.13, 0.34).scale(0.88, 1.4, 1), hemd, 0, 0, 1.14); teil(rolle(0.12, 0.08).scale(0.9, 1.32, 1), hose, 0, 0, 0.9);
    teil(rolle(0.045, 0.08), haut, 0, 0, 1.47); teil(new T.SphereGeometry(0.108, 20, 16).scale(1, 0.86, 1.12), haut, 0, 0, 1.61);
    teil(new T.SphereGeometry(0.116, 20, 12, 0, 2 * Math.PI, 0, 1.75).rotateX(Math.PI / 2).rotateY(-0.35).scale(1, 0.88, 1.1), haar, -0.01, 0, 1.625);
    leute.add(m); return m;
  }
  /* wer: je Mensch x, y, yaw, weg (gelaufen, m) und ob er gerade geht */
  function menschen(wer) {
    while (leute.children.length < wer.length) mensch();
    leute.children.forEach((m, i) => {
      const w = wer[i]; m.visible = !!w; if (!w) return;
      const s = w.geht ? Math.atan2(SCHRITT / Math.PI * Math.asin(Math.sin(Math.PI * w.weg / SCHRITT)), HUEFTE) : 0;
      m.position.set(w.x, w.y, 0); m.rotation.z = w.yaw; m.beine[0].rotation.y = -s; m.beine[1].rotation.y = s; m.arme[0].rotation.y = 0.8 * s; m.arme[1].rotation.y = -0.8 * s;
    });
  }

  const roboter = new T.Group(), knoten = {basis: roboter}; roboter.visible = false; welt.add(roboter); roboter.rotation.order = 'ZYX';
  /* Runde Flächen glatt, Kanten über 40 Grad scharf. Stoff bekommt dazu ein Gewebe, das auf jeder Seite gerade sitzt. */
  function netz(p, ix, stoff) {
    const N = ix.length / 3, ab = new Uint32Array(p.length / 3 + 1), P = new Float32Array(9 * N), Q = new Float32Array(9 * N), F = new Float32Array(3 * N), L = new Float32Array(N);
    for (let i = 0; i < N; i++) {
      const o = 9 * i; for (let k = 0; k < 3; k++) { const e = ix[3 * i + k]; ab[e + 1]++; for (let d = 0; d < 3; d++) P[o + 3 * k + d] = p[3 * e + d]; }
      const ax = P[o + 3] - P[o], ay = P[o + 4] - P[o + 1], az = P[o + 5] - P[o + 2], bx = P[o + 6] - P[o], by = P[o + 7] - P[o + 1], bz = P[o + 8] - P[o + 2];
      const x = ay * bz - az * by, y = az * bx - ax * bz, z = ax * by - ay * bx; F[3 * i] = x; F[3 * i + 1] = y; F[3 * i + 2] = z; L[i] = Math.hypot(x, y, z) || 1e-12;
    }
    for (let i = 1; i < ab.length; i++) ab[i] += ab[i - 1];
    const voll = ab.slice(), bei = new Uint32Array(3 * N); for (let i = 0; i < 3 * N; i++) bei[voll[ix[i]]++] = Math.floor(i / 3);      // die Flächen an jedem Punkt
    for (let i = 0; i < 3 * N; i++) {
      const f = Math.floor(i / 3), e = ix[i]; let x = 0, y = 0, z = 0;
      for (let j = ab[e]; j < ab[e + 1]; j++) { const q = bei[j], a = F[3 * q], b = F[3 * q + 1], c = F[3 * q + 2]; if (a * F[3 * f] + b * F[3 * f + 1] + c * F[3 * f + 2] > 0.76 * L[q] * L[f]) { x += a; y += b; z += c; } }
      const l = Math.hypot(x, y, z) || 1; Q[3 * i] = x / l; Q[3 * i + 1] = y / l; Q[3 * i + 2] = z / l;
    }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(P, 3)); g.setAttribute('normal', new T.BufferAttribute(Q, 3)); if (!stoff) return g;
    const uv = new Float32Array(6 * N);
    for (let i = 0; i < 3 * N; i++) { const f = 3 * Math.floor(i / 3), [x, y, z] = [Math.abs(F[f]), Math.abs(F[f + 1]), Math.abs(F[f + 2])], [u, v] = z > Math.max(x, y) ? [0, 1] : x > y ? [1, 2] : [0, 2]; uv[2 * i] = P[3 * i + u] / 0.024; uv[2 * i + 1] = P[3 * i + v] / 0.024; }
    g.setAttribute('uv', new T.BufferAttribute(uv, 2)); return g;
  }
  const gewebe = (() => {                                      // vier mal vier Fäden, abwechselnd oben und unten
    const c = document.createElement('canvas'), x = c.getContext('2d'), s = 16; c.width = c.height = 4 * s;
    for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) {
      const quer = (i + j) % 2, v = quer ? x.createLinearGradient(0, j * s, 0, j * s + s) : x.createLinearGradient(i * s, 0, i * s + s, 0);
      v.addColorStop(0, '#dadada'); v.addColorStop(0.5, quer ? '#ffffff' : '#f1f1f1'); v.addColorStop(1, '#dadada'); x.fillStyle = v; x.fillRect(i * s, j * s, s, s);
    }
    const t = new T.CanvasTexture(c); t.wrapS = t.wrapT = T.RepeatWrapping; t.anisotropy = 8; t.encoding = T.sRGBEncoding; return t;
  })();
  const stoff = farbe => new T.MeshStandardMaterial({color: farbe, roughness: 1, metalness: 0, map: gewebe, bumpMap: gewebe, bumpScale: 0.0008, side: T.DoubleSide});

  function modell(d) {
    for (const t of d.teile) {
      if (!knoten[t.knoten]) { const k = new T.Group(); k.position.set(...t.drehpunkt); k.rotation.order = 'ZYX'; roboter.add(k); knoten[t.knoten] = k; }
      const g = form(t);
      const metall = /rahmen|getriebe|felge|l2$/.test(t.name), m = new T.Mesh(g, t.stoff ? stoff(t.farbe)
        : new T.MeshStandardMaterial({color: t.farbe, roughness: metall ? 0.45 : 0.6, metalness: metall ? 0.35 : 0, side: T.DoubleSide}));
      m.castShadow = true; m.receiveShadow = true; knoten[t.knoten].add(m);
    }
    if (d.arm) armeBauen(d.arm);
    r.shadowMap.needsUpdate = true;
  }
  function form(t) {
    const q = new Uint16Array(roh(t.v)), p = new Float32Array(q.length); for (let i = 0; i < q.length; i++) p[i] = q[i] * t.schritt + t.min[i % 3];
    const i = roh(t.i); return netz(p, t.weit ? new Uint32Array(i) : new Uint16Array(i), t.stoff);
  }

  /* Beide Arme mit ihren sechs Gelenken; der linke ist das Spiegelbild. Winkel in Grad. */
  const arme = {}, HAENGT = [0, 0, 0, 0, 0, 0], TRAEGT = [0, 0, 5, 25, 90, 65];
  function armeBauen(a) {
    const formen = a.glieder.map(form), farbe = new T.MeshStandardMaterial({color: a.glieder[0].farbe, roughness: 0.6, metalness: 0, side: T.DoubleSide});
    for (const seite of ['right', 'left']) {
      const fuss = new T.Group(), gelenke = []; fuss.position.set(...a.fuss[seite]); if (seite === 'left') fuss.scale.y = -1; roboter.add(fuss);
      let an = fuss;
      a.glieder.forEach((g, i) => {
        const k = new T.Group(); k.position.set(...g.ort); an.add(k); an = k; if (g.achse) gelenke.push([k, new T.Vector3(...g.achse)]);
        const m = new T.Mesh(formen[i], farbe); m.castShadow = m.receiveShadow = true; k.add(m);
      });
      const hand = new T.Group(); hand.position.set(...a.griff); an.add(hand);           // dort steht der Gegenstand, seine Achse ist y
      arme[seite] = {gelenke, hand};
    }
  }
  const armStellen = (seite, winkel) => arme[seite] && arme[seite].gelenke.forEach(([k, achse], i) => k.quaternion.setFromAxisAngle(achse, winkel[i] * Math.PI / 180));
  const DINGE = {                                              // Radius, Höhe, Farbe: homemy_simulation/carried.py
    mug: [0.042, 0.095, '#e8823a'], can: [0.033, 0.115, '#c8323c'], bottle: [0.04, 0.3, '#2f8fd6'], box: [0.0325, 0.1, '#b98a55']};
  function ding(name) {
    const [radius, hoch, farbe] = DINGE[name], g = new T.Group(), stoffe = new T.MeshStandardMaterial({color: farbe, roughness: 0.4, side: T.DoubleSide});
    const teil = (f, y) => { const m = new T.Mesh(f, stoffe); m.position.y = y - Math.max(0.03, Math.min(0.06, hoch - 0.025)); m.castShadow = true; g.add(m); return m; };
    if (name === 'box') teil(new T.BoxGeometry(0.065, hoch, 0.065), hoch / 2);
    else if (name === 'bottle') { teil(new T.CylinderGeometry(radius, radius, 0.2, 28), 0.1); teil(new T.CylinderGeometry(0.015, radius, 0.05, 28), 0.225); teil(new T.CylinderGeometry(0.015, 0.015, 0.05, 20), 0.275); }
    else { teil(new T.CylinderGeometry(radius, radius, hoch, 28, 1, name === 'mug'), hoch / 2); if (name === 'mug') { teil(new T.CylinderGeometry(radius, radius, 0.004, 28), 0.004); teil(new T.TorusGeometry(0.024, 0.005, 10, 20, Math.PI), hoch / 2).position.x = radius; } }
    return g;
  }
  /* was: {right: 'mug'} oder leer; so fährt er die ganze Aufnahme lang */
  function traegt(was) {
    for (const seite in arme) {
      const name = was && was[seite], {hand} = arme[seite]; while (hand.children.length) hand.remove(hand.children[0]);
      armStellen(seite, name ? TRAEGT : HAENGT); if (name && DINGE[name]) hand.add(ding(name));
    }
    r.shadowMap.needsUpdate = true;
  }

  /* Arme, die ein Programm bewegt: {left: {t: [s], grad: je Zeile 6 Winkel in 0,1 Grad, was: 'mug', haelt: [[von, bis oder null], ...]}}.
     Bevor er es greift und nachdem er es abstellt, steht der Gegenstand dort, wo die Hand in diesem Augenblick ist. */
  const abgestellt = new T.Group(); welt.add(abgestellt); let bewegt = {};
  function winkelBei(b, z) {
    let i = 0, j = b.t.length - 1; if (j < 0) return HAENGT; while (i < j) { const m = (i + j + 1) >> 1; if (b.t[m] <= z) i = m; else j = m - 1; }
    const n = Math.min(b.t.length - 1, i + 1), r = n > i ? Math.min(1, Math.max(0, (z - b.t[i]) / (b.t[n] - b.t[i]))) : 0;
    return HAENGT.map((_, k) => ((1 - r) * b.grad[6 * i + k] + r * b.grad[6 * n + k]) / 10);
  }
  function bewegteArme(d, lageBei) {
    bewegt = d || {}; abgestellt.clear();
    for (const seite in bewegt) {
      const b = bewegt[seite], {hand} = arme[seite], orte = b.haelt.flat().map(z => {
        if (z === null) return null;
        stelle(lageBei(z)); armStellen(seite, winkelBei(b, z)); roboter.updateMatrixWorld(true); return hand.getWorldPosition(new T.Vector3());
      });
      b.inDerHand = ding(b.was); hand.add(b.inDerHand); b.aufDemTisch = ding(b.was); b.aufDemTisch.rotation.x = Math.PI / 2; abgestellt.add(b.aufDemTisch);
      b.orte = orte;
    }
    lage = null;
  }
  function armeJetzt(z) {
    for (const seite in bewegt) {
      const b = bewegt[seite], i = b.haelt.findIndex(([von, bis]) => bis === null || z < bis), haelt = i >= 0 && z >= b.haelt[i][0];
      armStellen(seite, winkelBei(b, z)); b.inDerHand.visible = haelt;
      const ort = haelt || !b.haelt.length ? null : b.orte[i >= 0 ? 2 * i : 2 * b.haelt.length - 1]; b.aufDemTisch.visible = !!ort; if (ort) b.aufDemTisch.position.copy(ort);
    }
  }

  let art = 'folgen', lage = null, schattenZeit = 0;
  /* z: x, y, yaw, nick, roll, hoehe, radL, radR (rad); Roboterursprung = Boden unter der Mitte */
  function stelle(z) {
    const vorher = lage; lage = z; roboter.visible = true;
    roboter.position.set(z.x, z.y, z.hoehe || 0); roboter.rotation.set(z.roll || 0, z.nick || 0, z.yaw);
    if (knoten.rad_links) knoten.rad_links.rotation.y = z.radL || 0; if (knoten.rad_rechts) knoten.rad_rechts.rotation.y = z.radR || 0;
    if (art === 'folgen' && vorher) { const dx = z.x - vorher.x, dy = z.y - vorher.y; kamera.position.x += dx; kamera.position.y += dy; griff.target.x += dx; griff.target.y += dy; }
    const j = performance.now(); if (j - schattenZeit > 90) { r.shadowMap.needsUpdate = true; schattenZeit = j; }
  }
  const mitte = () => [(grenze[0] + grenze[1]) / 2, (grenze[2] + grenze[3]) / 2];
  function blick(neuArt) {
    art = neuArt; griff.enabled = art !== 'robotersicht'; griff.enableRotate = art !== 'oben'; kamera.fov = {robotersicht: 69, oben: 16}[art] || 46; kamera.updateProjectionMatrix();
    const p = lage || {x: mitte()[0], y: mitte()[1], yaw: 0};
    if (art === 'oben') {                                      // unten und oben liegen Bedienung und Titel auf dem Bild
      const [mx, my] = mitte(), H = canvas.clientHeight || 600, tan = Math.tan(kamera.fov * Math.PI / 360), h = Math.max((grenze[3] - grenze[2]) / 2 / Math.max(0.5, 1 - 200 / H), (grenze[1] - grenze[0]) / 2 / kamera.aspect) / tan * 1.05, y = my - 70 / H * h * tan;
      griff.target.set(mx, y, 0); kamera.position.set(mx, y - 0.02, h);
    }
    else if (art !== 'robotersicht') { const [mx, my] = mitte(), w = p.yaw + Math.PI - 0.5; if (art === 'frei') { const weit = 0.86 * Math.hypot(grenze[1] - grenze[0], grenze[3] - grenze[2]) / 2 / Math.sin(kamera.fov * Math.PI / 360) / Math.min(1, kamera.aspect * 0.92); griff.target.set(mx, my - 0.2, 0); kamera.position.set(mx - 0.36 * weit, my - 0.2 - 0.62 * weit, 0.7 * weit); } else { griff.target.set(p.x, p.y, 0.45); kamera.position.set(p.x + Math.cos(w) * 2.6, p.y + Math.sin(w) * 2.6, 3.9); } }
    waendeOben.visible = waendeOben.an !== false && art === 'robotersicht' ? true : !!waendeOben.an;
  }

  function scan(xyz, ursprung, winkelreihe) {
    setzen(stl, xyz || new Float32Array(0));
    if (!winkelreihe) { faecher.visible = false; return; }
    faecher.visible = true; const n = winkelreihe.length / 2, p = new Float32Array((n + 1) * 3), f = [];
    p.set(ursprung, 0); for (let i = 0; i < n; i++) p.set([winkelreihe[2 * i], winkelreihe[2 * i + 1], ursprung[2]], 3 * (i + 1));
    for (let i = 0; i < n; i++) if (!isNaN(winkelreihe[2 * i]) && !isNaN(winkelreihe[2 * ((i + 1) % n)])) f.push(0, i + 1, (i + 1) % n + 1);
    for (let i = 3; i < p.length; i++) if (isNaN(p[i])) p[i] = 0;
    faecher.geometry.dispose(); faecher.geometry = new T.BufferGeometry(); faecher.geometry.setAttribute('position', new T.BufferAttribute(p, 3)); faecher.geometry.setIndex(f);
  }
  const wolke = xyz => setzen(l2, xyz || new Float32Array(0));

  let kartenbild = null;
  /* zellen: Uint8Array zeilenweise ab unten links; 0 unbekannt, 1 frei, 2 belegt */
  function zeigeKarte(k) {
    karte.clear(); if (!k) return;
    const c = document.createElement('canvas'); c.width = k.b; c.height = k.h; const x = c.getContext('2d'), d = x.createImageData(k.b, k.h);
    for (let y = 0; y < k.h; y++) for (let i = 0; i < k.b; i++) { const w = k.zellen[y * k.b + i], o = ((k.h - 1 - y) * k.b + i) * 4; if (w === 1) d.data.set([92, 230, 205, 92], o); else if (w === 2) d.data.set([255, 209, 60, 255], o); }
    x.putImageData(d, 0, 0); kartenbild = new T.CanvasTexture(c); kartenbild.magFilter = T.NearestFilter;
    const w = k.b * k.zelle, h = k.h * k.zelle, p = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({map: kartenbild, transparent: true, depthWrite: false, toneMapped: false}));
    const halt = new T.Group(); p.position.set(k.x + w / 2, k.y + h / 2, 0); halt.add(p); halt.position.set(k.lage[0], k.lage[1], 0.018); halt.rotation.z = k.lage[2]; karte.add(halt);
  }

  function groesse() { const w = canvas.clientWidth, h = canvas.clientHeight; if (w && h) { r.setSize(w, h, false); kamera.aspect = w / h; kamera.updateProjectionMatrix(); } }
  new ResizeObserver(groesse).observe(canvas); groesse();
  const auge = new T.Vector3();
  /* Geht der Blick von der Kamera zur Mitte des Roboters durch diesen Quader? */
  function verdeckt(b, von, nach) {
    let a = 0, e = 1;
    for (let i = 0; i < 3; i++) {
      const d = nach[i] - von[i], u = b[2 * i], o = b[2 * i + 1];
      if (Math.abs(d) < 1e-9) { if (von[i] < u || von[i] > o) return false; continue; }
      const s = (u - von[i]) / d, t = (o - von[i]) / d; a = Math.max(a, Math.min(s, t)); e = Math.min(e, Math.max(s, t));
    }
    return a < e;
  }
  function durchsichtig() {
    const von = kamera.position.toArray(), z = lage && art !== 'robotersicht' ? [[lage.x, lage.y, 0.35], [lage.x, lage.y, 1.0]] : [];
    for (const [b, m] of hohe) {
      const soll = z.some(p => verdeckt(b, von, p)) ? 0.22 : 1; if (Math.abs(m.opacity - soll) < 0.01) continue;
      m.opacity += 0.25 * (soll - m.opacity); if (Math.abs(m.opacity - soll) < 0.02) m.opacity = soll;
      if (m.transparent !== (m.opacity < 1)) { m.transparent = m.opacity < 1; m.needsUpdate = true; } m.depthWrite = !m.transparent;
    }
  }
  function malen() {
    if (art === 'robotersicht' && lage) {
      roboter.updateMatrixWorld(); auge.set(0.045, 0, 1.244).applyMatrix4(roboter.matrixWorld); kamera.position.copy(auge);
      auge.set(1.045, 0, 1.244 - Math.tan(18.94 * Math.PI / 180)).applyMatrix4(roboter.matrixWorld); kamera.lookAt(auge);
    } else griff.update();
    durchsichtig(); r.render(welt, kamera);
  }
  waendeOben.an = false; waendeOben.visible = false; karte.visible = true;
  return {zuhause, dazu, menschen, modell, traegt, bewegteArme, armeJetzt, stelle, blick, scan, wolke, zeigeKarte, malen, spur: xy => band(spur, xy, 0.022), plan: xy => band(plan, xy, 0.03),
    ebene(name, an) { ebenen[name].an = an; ebenen[name].visible = an; }, art: () => art, info: () => r.info.render};
}
