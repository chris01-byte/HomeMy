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
  }

  let grenze = [0, 1, 0, 1], wohnung = null;
  function zuhause(d) {
    if (wohnung) { welt.remove(wohnung); for (const g of [wohnung, waendeOben]) g.traverse(k => k.geometry?.dispose()); }
    wohnung = new T.Group(); welt.add(wohnung); waendeOben.clear(); fern.clear();
    const SCHNITT = 1.0, wandM = mat('#f2ece1'), kopfM = mat('#d6cbb9'), obenM = mat('#f2ece1', {transparent: true, opacity: 0.16, depthWrite: false});
    const xs = d.raeume.flatMap(r => [r.box[0], r.box[1]]), ys = d.raeume.flatMap(r => [r.box[2], r.box[3]]);
    grenze = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const legen = (b, art, z) => {
      const w = b[1] - b[0], h = b[3] - b[2], c = document.createElement('canvas'); c.width = Math.round(w * 150); c.height = Math.round(h * 150); boden[art](c.getContext('2d'), c.width, c.height);
      const t = new T.CanvasTexture(c); t.encoding = T.sRGBEncoding; t.anisotropy = 4;
      const p = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshStandardMaterial({map: t, roughness: 0.7})); p.position.set((b[0] + b[1]) / 2, (b[2] + b[3]) / 2, z); p.receiveShadow = true; wohnung.add(p);
    };
    d.raeume.forEach(r => legen(r.box, r.boden, 0)); d.tueren.forEach(t => legen(t.box, 'parkett', 0));
    for (const t of d.teile) for (const b of t.kisten) {
      if (t.art === 'wall') {
        kiste([b[0], b[1], b[2], b[3], b[4], SCHNITT], wandM, wohnung, true, false);
        const k = new T.Mesh(new T.PlaneGeometry(b[1] - b[0], b[3] - b[2]), kopfM); k.position.set((b[0] + b[1]) / 2, (b[2] + b[3]) / 2, SCHNITT + 0.002); wohnung.add(k);
        kiste([b[0], b[1], b[2], b[3], SCHNITT, b[5]], obenM, waendeOben, false, false);
      } else if (t.art === 'lintel') kiste(b, obenM, waendeOben, false, false);
      else kiste(b, mat(t.farbe), wohnung, t.art !== 'floor', t.art !== 'floor');
    }
    const mx = (grenze[0] + grenze[1]) / 2, my = (grenze[2] + grenze[3]) / 2, w = Math.max(grenze[1] - grenze[0], grenze[3] - grenze[2]) * 0.75;
    sonne.position.set(mx - 5, my - 4, 11); sonne.target.position.set(mx, my, 0);
    Object.assign(sonne.shadow.camera, {left: -w, right: w, top: w, bottom: -w, near: 1, far: 26}); sonne.shadow.camera.updateProjectionMatrix();
    r.shadowMap.needsUpdate = true;
  }

  // Gegenstände, die nur bei dieser Fahrt im Weg stehen
  const extra = new T.Group(); welt.add(extra);
  function dazu(teile) {
    extra.traverse(k => k.geometry?.dispose()); extra.clear();
    for (const t of teile) for (const b of t.kisten) kiste(b, mat(t.farbe), extra);
    r.shadowMap.needsUpdate = true;
  }

  const roboter = new T.Group(), knoten = {basis: roboter}; roboter.visible = false; welt.add(roboter); roboter.rotation.order = 'ZYX';
  function modell(d) {
    for (const t of d.teile) {
      if (!knoten[t.knoten]) { const k = new T.Group(); k.position.set(...t.drehpunkt); k.rotation.order = 'ZYX'; roboter.add(k); knoten[t.knoten] = k; }
      const q = new Uint16Array(roh(t.v)), p = new Float32Array(q.length); for (let i = 0; i < q.length; i++) p[i] = q[i] * t.schritt + t.min[i % 3];
      const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(p, 3)); const i = roh(t.i); g.setIndex(new T.BufferAttribute(t.weit ? new Uint32Array(i) : new Uint16Array(i), 1));
      const metall = /rahmen|getriebe|arm|felge|l2$/.test(t.name), m = new T.Mesh(g, new T.MeshStandardMaterial({color: t.farbe, flatShading: true, roughness: metall ? 0.45 : 0.6, metalness: metall ? 0.35 : 0, side: T.DoubleSide}));
      m.castShadow = true; m.receiveShadow = true; knoten[t.knoten].add(m);
    }
    r.shadowMap.needsUpdate = true;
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
  function malen() {
    if (art === 'robotersicht' && lage) {
      roboter.updateMatrixWorld(); auge.set(0.045, 0, 1.244).applyMatrix4(roboter.matrixWorld); kamera.position.copy(auge);
      auge.set(1.045, 0, 1.244 - Math.tan(18.94 * Math.PI / 180)).applyMatrix4(roboter.matrixWorld); kamera.lookAt(auge);
    } else griff.update();
    r.render(welt, kamera);
  }
  waendeOben.an = false; waendeOben.visible = false; karte.visible = true;
  return {zuhause, dazu, modell, stelle, blick, scan, wolke, zeigeKarte, malen, spur: xy => band(spur, xy, 0.022), plan: xy => band(plan, xy, 0.03),
    ebene(name, an) { ebenen[name].an = an; ebenen[name].visible = an; }, art: () => art, info: () => r.info.render};
}
