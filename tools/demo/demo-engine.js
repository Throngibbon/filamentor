/* Filamentor – Demo-Modus: simuliert Server, Waage und Drucker komplett im Browser.
   Fängt alle Aufrufe an /api/… ab. Nichts wird gespeichert. */
(() => {
  const now = () => Date.now();
  const H = 3600e3, DAY = 24 * H;
  const rnd = (a, b) => a + Math.random() * (b - a);
  const clone = o => JSON.parse(JSON.stringify(o));
  const hexUid = () => '04:' + Array.from({length: 6}, () => Math.floor(Math.random() * 256).toString(16).padStart(2, '0').toUpperCase()).join(':');

  const sp = (id, brand, material, colorName, hex, remaining, opts = {}) => ({
    id, brand, material, colorName, hex, diameter: '1.75', net: opts.net || 1000, tare: opts.tare ?? 245, remaining,
    location: opts.location || 'Regal A', temp: opts.temp || '', price: opts.price ?? '', bought: opts.bought || '2026-10-14',
    nfc: opts.nfc || '', notes: opts.notes || '', printerTag: '', weighPending: !!opts.weighPending,
    log: opts.log || [{t: now() - 30 * DAY, d: opts.net || 1000, k: 'neu'}, {t: now() - 3 * DAY, d: -Math.round(rnd(20, 90)), k: 'druck', j: 'Halterung_v2'}],
    updated: now() - Math.round(rnd(1, 9)) * DAY,
  });
  const D = {
    rev: 1,
    spools: [
      sp('s1', 'Bambu Lab', 'PLA', 'Jade White', '#f2f0e8', 812, {nfc: '04:A1:7C:22:91:5E:80', price: '24,99', location: 'AMS', temp: '220 °C'}),
      sp('s2', 'Bambu Lab', 'PLA', 'Black', '#1b1b1d', 455, {nfc: '04:A1:7C:22:91:5E:81', price: '24,99', location: 'AMS', temp: '220 °C'}),
      sp('s3', 'Bambu Lab', 'PETG', 'HF Orange', '#ff6a13', 128, {nfc: '04:5B:03:AF:12:66:80', price: '27,99', location: 'AMS', temp: '255 °C'}),
      sp('s4', 'Polymaker', 'ASA', 'Galaxy Grey', '#5d6168', 690, {price: '29,90', location: 'Trockenbox', tare: 200}),
      sp('s5', 'Sunlu', 'PLA+', 'Mint', '#6fd3b3', 940, {nfc: '04:22:9E:41:0B:7D:80', price: '17,99', location: 'Regal A', tare: 160}),
      sp('s6', 'eSun', 'PETG', 'Klar', '#d9e6ea', 0, {price: '19,99', location: 'Regal B', tare: 230}),
      sp('s7', 'Prusament', 'PLA', 'Galaxy Black', '#2a2a33', 1000, {price: '30,99', location: 'Regal B', tare: 201, log: [{t: now() - 5 * DAY, d: 1000, k: 'neu'}]}),
      sp('s8', 'Creality', 'Hyper PLA', 'Rot', '#d92b2b', 375, {nfc: '04:91:3D:C2:57:04:80', price: '18,99', location: 'CFS', temp: '220 °C'}),
      sp('s9', 'Creality', 'Hyper PLA', 'Blau', '#1f5fd1', 602, {nfc: '04:91:3D:C2:57:04:81', price: '', location: 'CFS'}),
      sp('s11', 'Snapmaker', 'PLA', 'Snow White', '#f4f4f2', 720, {nfc: '04:6C:88:1A:3F:52:80', price: '21,99', location: 'U1', temp: '210 °C'}),
      sp('s12', 'Snapmaker', 'PETG', 'Forest Green', '#2f7d4f', 515, {nfc: '04:6C:88:1A:3F:52:81', price: '23,99', location: 'U1', temp: '240 °C'}),
      sp('s10', 'Elegoo', 'TPU 95A', 'Schwarz', '#222', 230, {price: '22,99', location: 'Regal B', net: 500, tare: 180, weighPending: true}),
    ],
    auto: true, minDelta: 2,
    scale: {w: 0, target: 0, stable: true, stableSince: 0, cal: true, uid: '', spool: '', booked: false, pending: '', msg: '', msgAt: 0, nfc: true,
            fw: '1.2.0', ota: ''},
    printers: [
      {id: 'p1', name: 'X2D Werkstatt', type: 'bambu', host: '192.168.1.50', serial: '0948BC4A1200871', hasCode: true, enabled: true,
       status: {connected: true, state: 'IDLE', progress: null, job: '', error: '', active: [], note: '', slots: [
         {key: 'A0', label: 'AMS A1', type: 'PLA', brand: 'Bambu Lab', color: '#f2f0e8', loaded: true, tag: 'B1A7', remain: 81},
         {key: 'A1', label: 'AMS A2', type: 'PLA', brand: 'Bambu Lab', color: '#1b1b1d', loaded: true, tag: 'B1A8', remain: 45},
         {key: 'A2', label: 'AMS A3', type: 'PETG', brand: 'Bambu Lab', color: '#ff6a13', loaded: true, tag: 'B1A9', remain: 12},
         {key: 'A3', label: 'AMS A4', type: '', brand: '', color: '', loaded: false, tag: ''},
         {key: 'ext', label: 'Externe Spule', type: 'ASA', brand: '', color: '#5d6168', loaded: true, tag: ''}]},
       assign: {A0: 's1', A1: 's2', A2: 's3', ext: 's4'}},
      {id: 'p2', name: 'K2 Plus', type: 'creality', host: '192.168.1.61', serial: '', hasCode: false, enabled: true,
       status: {connected: true, state: 'IDLE', progress: null, job: '', error: '', active: [], note: '', slots: [
         {key: 'T1A', label: 'CFS 1A', type: 'Hyper PLA', brand: 'Creality', color: '#d92b2b', loaded: true, tag: '1', remain: 37},
         {key: 'T1B', label: 'CFS 1B', type: 'Hyper PLA', brand: 'Creality', color: '#1f5fd1', loaded: true, tag: '1', remain: 60},
         {key: 'T1C', label: 'CFS 1C', type: 'PLA+', brand: 'Sunlu', color: '#6fd3b3', loaded: true, tag: '', remain: null},
         {key: 'T1D', label: 'CFS 1D', type: '', brand: '', color: '', loaded: false, tag: ''},
         {key: 'ext', label: 'Spulenhalter', type: '', brand: '', color: '', loaded: false, tag: ''}]},
       assign: {T1A: 's8', T1B: 's9', T1C: 's5'}},
      {id: 'p3', name: 'Snapmaker U1', type: 'snapmaker', host: '192.168.1.72', serial: '', hasCode: false, enabled: true,
       status: {connected: true, state: 'IDLE', progress: null, job: '', error: '', active: [], note: 'Snapmaker U1', slots: [
         {key: 'e0', label: 'Kopf 1', type: 'PLA', brand: 'Snapmaker', color: '#f4f4f2', loaded: true, tag: '6C881A3F5280'},
         {key: 'e1', label: 'Kopf 2', type: 'PETG', brand: 'Snapmaker', color: '#2f7d4f', loaded: true, tag: '6C881A3F5281'},
         {key: 'e2', label: 'Kopf 3', type: 'PLA', brand: '', color: '#2a2a33', loaded: true, tag: ''},
         {key: 'e3', label: 'Kopf 4', type: '', brand: '', color: '', loaded: false, tag: ''}]},
       assign: {e0: 's11', e1: 's12', e2: 's7'}},
    ],
    jobs: [
      {printer: 'K2 Plus', name: 'Teller_PLA_4h2m57s.gcode', state: 'FINISH', start: now() - 5 * H, end: now() - 1 * H, method: 'Länge × Dichte', notes: [],
       usage: [{slot: 'CFS 1B', key: '1B', spool: '', name: '', g: 85.3, booked: false, type: 'PLA', color: '#1f5fd1'}]},
      {printer: 'X2D Werkstatt', name: 'Kabelclip_x12', state: 'FINISH', start: now() - 26 * H, end: now() - 25 * H, method: '3MF (exakt)', notes: [],
       usage: [{slot: 'AMS A2', spool: 's2', name: 'Bambu Lab Black', g: 31.6}]},
      {printer: 'K2 Plus', name: 'Vase_Spirale', state: 'FINISH', start: now() - 50 * H, end: now() - 46 * H, method: 'Länge × Dichte', notes: [],
       usage: [{slot: 'CFS 1A', spool: 's8', name: 'Creality Rot', g: 88.2}]},
      {printer: 'Snapmaker U1', name: 'Schachfiguren_2farbig', state: 'FINISH', start: now() - 60 * H, end: now() - 57 * H, method: 'G-Code (exakt)', notes: [],
       usage: [{slot: 'Kopf 1', spool: 's11', name: 'Snapmaker Snow White', g: 41.3}, {slot: 'Kopf 2', spool: 's12', name: 'Snapmaker Forest Green', g: 38.9}]},
      {printer: 'X2D Werkstatt', name: 'Dichtung_TPU', state: 'FAILED', start: now() - 72 * H, end: now() - 71.5 * H, method: 'Schätzung', notes: ['abgebrochen bei 34 %'],
       usage: [{slot: 'Externe Spule', spool: 's10', name: 'Elegoo Schwarz', weigh: true}]},
    ],
    backups: [], fw: {version: '1.3.0', size: 1186432, md5: 'demo', uploaded: '2026-12-05 09:12'},
    app: {version: '1.2.0', latest: '1.3.0'},
    dirtySince: 0,
  };
  const stamp = t => { const d = new Date(t), p = n => String(n).padStart(2, '0');
    return {name: `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}_${p(d.getHours())}-${p(d.getMinutes())}-${p(d.getSeconds())}`,
            time: `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`}; };
  function backup(kind = '', t = now()) {
    const s = stamp(t), name = `filamentor_${s.name}${kind ? '_' + kind : ''}.db`;
    D.backups.unshift({name, kind: kind || 'auto', time: s.time, spools: D.spools.length, size: 24576 + D.spools.length * 1800, data: clone(D.spools)});
    const autos = D.backups.filter(b => b.kind === 'auto');
    if (autos.length > 30) D.backups = D.backups.filter(b => b !== autos[autos.length - 1]);
    return name;
  }
  [74, 49, 26, 3].forEach(h => backup('', now() - h * H));
  D.backups.sort((a, b) => b.name.localeCompare(a.name));


  // ---------- Protokoll: jede Bestandsänderung als Ereignis ----------
  const PRN = {AMS: 'X2D Werkstatt', CFS: 'K2 Plus', U1: 'Snapmaker U1'};
  const JOBS = ['Kabelhalter_v3', 'Zahnrad_M2', 'Schubladengriff', 'Spulenhalter', 'Werkzeugwand_Haken', 'Handyhalter', 'Deckel_Box_120', 'Lüftergitter', 'Halterung_v2', 'Clip_Set_10x'];
  let evId = 0;
  const snap = s => ({spool: s.id, name: [s.brand, s.material, s.colorName].filter(Boolean).join(' '), hex: s.hex});
  D.events = [];
  const pushEv = (s, d, k, extra = {}, t = now(), after = s.remaining) =>
    D.events.push({id: ++evId, t, ...snap(s), d: Math.round(d * 10) / 10, after: Math.round(after), k, ...extra});
  D.spools.forEach((s, i) => {
    const start = s.id === 's7' ? 5 : 20 + (i * 7) % 30, net = s.net || 1000;
    let t = now() - start * DAY - rnd(1, 8) * H, rem = net;
    const seq = [{t, d: net, k: 'neu', src: 'App', note: s.price ? `Gekauft, ${s.price} €` : 'Neu angelegt'}];
    let used = net - s.remaining;
    if (s.id === 's5') { seq.push({t: now() - 2 * DAY, d: -35, k: 'korrektur', src: 'App (manuell)', note: 'Fehldruck entsorgt'}); used -= 35; }
    if (s.id === 's4') { seq.push({t: now() - 6 * DAY, d: 120, k: 'nachgefuellt', src: 'App (manuell)', note: 'Rest von alter Spule aufgewickelt'}); used += 120; }
    const steps = used > 0 ? Math.max(2, Math.round(used / 110)) : 0;
    for (let n = 0; n < steps && used > 0; n++) {
      t += (now() - t) / (steps - n + 1) * rnd(.6, 1.1);
      if (n % 4 === 2) {   // Nachwiegen: kleine Korrektur
        const c = Math.round(rnd(-14, 9)); seq.push({t, d: c, k: 'waage', src: 'Waage', note: 'Nachgewogen'}); used += c; continue;
      }
      const g = n === steps - 1 ? used : Math.min(used, Math.round(rnd(25, 190)));
      const pr = PRN[s.location] || 'X2D Werkstatt';
      seq.push({t, d: -g, k: 'druck', src: pr, j: JOBS[(i * 3 + n) % JOBS.length]}); used -= g;
    }
    while (used > 0) { const g = Math.min(used, Math.round(rnd(40, 160))); t += (now() - 6 * H - t) * rnd(.2, .5); seq.push({t, d: -g, k: 'druck', src: PRN[s.location] || 'X2D Werkstatt', j: JOBS[(i + used) % JOBS.length]}); used -= g; }
    // Bestand nachrechnen, damit „danach“ stimmt und zum aktuellen Rest passt
    const sum = seq.reduce((a, e) => a + e.d, 0), fix = s.remaining - sum;
    if (Math.abs(fix) >= 1) seq.push({t: now() - rnd(2, 20) * H, d: fix, k: 'waage', src: 'Waage', note: 'Nachgewogen'});
    seq.sort((a, b) => a.t - b.t).forEach(e => { rem += e === seq[0] ? 0 : e.d; const {t: tt, d, k, ...x} = e; pushEv(s, d, k, x, tt, e === seq[0] ? net : rem); });
  });
  D.events.sort((a, b) => a.t - b.t); D.events.forEach((e, i) => e.id = i + 1); evId = D.events.length;
  const changed = () => { D.rev++; D.dirtySince = now(); };
  const say = m => { D.scale.msg = m; D.scale.msgAt = now(); };
  const get = id => D.spools.find(s => s.id === id);
  const nameOf = s => [s.brand, s.colorName].filter(Boolean).join(' ') || 'Spule';
  const addLog = (s, d, k, j, src) => { s.log = [...(s.log || []), {t: now(), d: Math.round(d), k, ...(j ? {j} : {})}].slice(-50);
    pushEv(s, d, k, {src: src || (k === 'waage' ? 'Waage' : 'App'), ...(j ? {j} : {}), ...(k === 'waage' ? {note: 'Gewogen und gebucht'} : {})}); };

  function book(id, automatic) {
    const s = get(id), sc = D.scale;
    if (!s) return [false, 'Spule nicht gefunden'];
    if (sc.w < 30) return [false, 'Waage ist leer'];
    const rem = Math.max(0, Math.round(sc.w - (+s.tare || 0))), diff = rem - Math.round(s.remaining);
    sc.booked = true;
    if (automatic && Math.abs(diff) < D.minDelta) return [true, `${nameOf(s)}: unverändert ${rem} g`];
    s.remaining = rem; s.updated = now(); s.weighPending = false;
    if (diff) addLog(s, diff, 'waage');
    changed();
    return [true, `${nameOf(s)}: ${rem} g gebucht (${diff >= 0 ? '+' : ''}${diff} g)`];
  }

  // ---------- Waage, Drucker, Backups laufen im Hintergrund ----------
  setInterval(() => {
    const sc = D.scale, t = now();
    if (Math.abs(sc.w - sc.target) > 0.05) {
      sc.w += (sc.target - sc.w) * 0.45 + rnd(-1.5, 1.5) * (sc.target > 0 ? 1 : 0);
      if (Math.abs(sc.w - sc.target) < 0.6) sc.w = sc.target;
      sc.stable = false;
    } else if (!sc.stable) { sc.stable = true; sc.stableSince = t; }
    if (sc.w < 30) sc.booked = false;
    if (D.auto && sc.spool && !sc.booked && sc.stable && sc.cal && sc.w >= 30 && t - sc.stableSince >= 1500) say(book(sc.spool, true)[1]);
    // Backup, sobald die Daten kurz ruhig sind (echter Server: 20 s, Demo: 6 s)
    if (D.dirtySince && t - D.dirtySince > 6000) { D.dirtySince = 0; backup(); }
  }, 200);

  function startPrint(pid) {
    const p = D.printers.find(x => x.id === pid), st = p.status;
    if (['PREPARE', 'RUNNING'].includes(st.state)) return;
    const keys = Object.keys(p.assign).filter(k => get(p.assign[k]) && get(p.assign[k]).remaining > 0);
    if (!keys.length) { say('Keine Spule im Drucker zugeordnet'); return; }
    const key = keys[Math.floor(Math.random() * Math.min(2, keys.length))];
    const jobName = ['Kabelhalter_v3', 'Zahnrad_M2', 'Schubladengriff', 'Spulenhalter', 'Werkzeugwand_Haken'][Math.floor(Math.random() * 5)];
    const start = now(), dur = 28000;
    Object.assign(st, {state: 'PREPARE', progress: 0, job: jobName, active: [key]});
    const iv = setInterval(() => {
      const el = now() - start;
      if (el > 3000) { st.state = 'RUNNING'; st.progress = Math.min(100, (el - 3000) / dur * 100); }
      if (el >= dur + 3000) {
        clearInterval(iv);
        const s = get(p.assign[key]), g = Math.min(s.remaining, Math.round(rnd(12, 48) * 10) / 10);
        s.remaining = Math.max(0, Math.round(s.remaining - g)); s.updated = now(); addLog(s, -g, 'druck', jobName, p.name);
        const lab = (st.slots.find(x => x.key === key) || {}).label || key;
        D.jobs.unshift({printer: p.name, name: jobName, state: 'FINISH', start, end: now(), method: p.type === 'bambu' ? '3MF (exakt)' : p.type === 'snapmaker' ? 'G-Code (exakt)' : 'Länge × Dichte',
                        notes: [], usage: [{slot: lab, spool: s.id, name: nameOf(s), g}]});
        Object.assign(st, {state: 'FINISH', progress: null, active: []});
        changed();
        window.dispatchEvent(new CustomEvent('demo-print-done', {detail: `${p.name}: ${jobName} fertig – ${String(g).replace('.', ',')} g von ${nameOf(s)} abgezogen`}));
        setTimeout(() => { if (st.state === 'FINISH') st.state = 'IDLE'; }, 6000);
      }
    }, 500);
  }

  // ---------- Steuerung der Demo (vom Demo-Panel) ----------
  window.demo = {
    spools: () => D.spools,
    place(id) {
      const s = get(id); if (!s) return;
      if (!s.nfc) { s.nfc = hexUid(); changed(); }
      const used = s.remaining > 60 ? Math.round(rnd(6, 45)) : 0;
      Object.assign(D.scale, {target: Math.round((+s.tare || 0) + s.remaining - used) + Math.round(rnd(-4, 4)) / 10, uid: s.nfc, spool: s.id, booked: false});
      say(`${nameOf(s)} erkannt`);
    },
    unknown() { Object.assign(D.scale, {target: 1093.4, uid: hexUid(), spool: '', booked: false}); say('Unbekannter Tag'); },
    remove() { Object.assign(D.scale, {target: 0, uid: '', spool: '', booked: false}); },
    print: startPrint,
    printers: () => D.printers,
  };

  // ---------- API ----------
  const J = (o, status = 200) => new Response(JSON.stringify(o), {status, headers: {'Content-Type': 'application/json'}});
  const E = (msg, status = 400) => J({error: msg}, status);
  function sanitize(o) {
    const s = {...o};
    s.id = /^[A-Za-z0-9_\-.~:@+]{1,60}$/.test(s.id || '') ? s.id : 'd' + Math.random().toString(16).slice(2, 10);
    for (const k of ['brand', 'material', 'colorName', 'location', 'temp', 'bought', 'nfc', 'notes']) s[k] = String(s[k] ?? '');
    s.nfc = s.nfc.trim().toUpperCase(); s.material = s.material || 'PLA'; s.diameter = String(s.diameter || '1.75');
    s.hex = /^#[0-9a-fA-F]{6}$/.test(s.hex || '') ? s.hex : '#888888';
    const n = v => { const f = parseFloat(String(v ?? '').replace(',', '.')); return isFinite(f) ? f : NaN; };
    s.net = n(s.net) || 1000; s.tare = Math.max(0, n(s.tare) || 0); s.remaining = Math.max(0, Math.round(isFinite(n(s.remaining)) ? n(s.remaining) : s.net));
    s.price = s.price ?? ''; s.log = Array.isArray(s.log) ? s.log : []; s.weighPending = !!s.weighPending; s.printerTag = s.printerTag || '';
    return s;
  }
  const scaleStatus = () => {
    const sc = D.scale;
    return {rev: D.rev, auto: D.auto, devices: ['waage'], device: 'waage', online: true, w: Math.round(sc.w * 10) / 10, stable: sc.stable,
            cal: sc.cal, uid: sc.uid, spool: sc.spool, payload: '', booked: sc.booked, nfc: true, pending: sc.pending, lastSeen: now(),
            ...(now() - sc.msgAt < 8000 ? {msg: sc.msg} : {})};
  };
  const findMarker = async blob => {
    const b = new Uint8Array(await blob.arrayBuffer()), m = 'FILAMENTOR-FW:';
    outer: for (let i = 0; i < b.length - m.length; i++) { for (let k = 0; k < m.length; k++) if (b[i + k] !== m.charCodeAt(k)) continue outer;
      let j = i + m.length, t = ''; while (j < b.length && b[j] && t.length < 40) t += String.fromCharCode(b[j++]); return t; }
    return null;
  };
  async function api(method, path, q, body) {
    const b = typeof body === 'string' ? (() => { try { return JSON.parse(body || '{}'); } catch { return {}; } })() : {};
    const sc = D.scale;
    if (method === 'GET') {
      switch (path) {
        case '/api/spools': return J(D.spools);
        case '/api/events': case '/api/events.csv': {
          const days = +(q.get('days') || 0), dir = q.get('dir') || '', src = q.get('src') || '', qq = (q.get('q') || '').toLowerCase(), before = +(q.get('before') || 0);
          const SRC = {printer: ['druck'], scale: ['waage', 'wiegen'], manual: ['korrektur', 'nachgefuellt', 'verbrauch'], other: ['neu', 'import', 'filaman', 'geloescht']};
          const f = D.events.filter(e => (!days || e.t >= now() - days * DAY) && (!dir || (dir === 'minus' ? e.d < 0 : e.d > 0)) && (!SRC[src] || SRC[src].includes(e.k))
            && (!qq || [e.name, e.j, e.src, e.note].join(' ').toLowerCase().includes(qq))).slice().reverse();
          if (path.endsWith('.csv')) {
            const K = {neu: 'Angelegt', druck: 'Druck', waage: 'Gewogen', wiegen: 'Gewogen', verbrauch: 'Verbrauch', korrektur: 'Korrektur', nachgefuellt: 'Nachgefüllt', import: 'Import', geloescht: 'Gelöscht'};
            const rows = [['Zeit', 'Spule', 'Art', 'Änderung (g)', 'Bestand danach (g)', 'Quelle', 'Druckauftrag', 'Notiz'], ...f.map(e => [new Date(e.t).toLocaleString('de-DE'), e.name, K[e.k] || e.k, String(e.d).replace('.', ','), e.after, e.src || '', e.j || '', e.note || ''])];
            return new Response('\ufeff' + rows.map(r => r.map(v => `"${String(v ?? '').replace(/"/g, '""')}"`).join(';')).join('\r\n'), {status: 200, headers: {'Content-Type': 'text/csv'}});
          }
          const lim = Math.min(500, +(q.get('limit') || 200)), page = f.filter(e => !before || e.id < before).slice(0, lim);
          const sum = (fn) => f.filter(fn).reduce((a, e) => a + Math.abs(e.d), 0);
          return J({events: page, total: f.length, more: page.length === lim && f.filter(e => !before || e.id < before).length > lim,
                    sum: {out: sum(e => e.d < 0), in: sum(e => e.d > 0), printed: sum(e => e.k === 'druck')},
                    all: D.events.length, oldest: D.events.length ? D.events[0].t : null, bytes: 49152 + D.events.length * 180, maxBytes: 100 * 1024 ** 3, pruned: 0});
        }
        case '/api/labels/printer': return J({ok: true, found: true, device: '/dev/usb/lp0', msg: 'Bereit – eingelegt: 62 mm Einzeletiketten, 29 mm lang (Demo)', mediaWidth: 62, mediaLength: 29, roll: '62 mm Einzeletiketten'});
        case '/api/scale': return J(scaleStatus());
        case '/api/printers': return J(D.printers);
        case '/api/jobs': return J(D.jobs.slice(0, 50));
        case '/api/settings': return J({autoBook: D.auto, minDelta: D.minDelta, spools: D.spools.length, token: true, password: false, version: D.app.version,
                                        devices: [{name: 'waage', ip: '192.168.1.77', online: true, nfc: true, cal: true}]});
        case '/api/backups': return J({backups: D.backups.map(({data, ...x}) => x), keep: 30, error: '', pending: !!D.dirtySince});
        case '/api/firmware': return J({firmware: D.fw, devices: [{name: 'waage', ip: '192.168.1.77', online: true, nfc: true, cal: true, fw: sc.fw, ota: sc.ota}]});
        case '/api/update': return J({version: D.app.version, source: 'github.com/deinname/filamentor (main)', online: true, runningUpdate: D.app.version !== '1.2.0', failed: '', password: false});
        case '/api/update/check': return J({current: D.app.version, latest: D.app.latest, available: D.app.latest !== D.app.version});
      }
      return E('Nicht gefunden', 404);
    }
    switch (path) {
      case '/api/spools': { const s = sanitize(b); s.updated = now(); const i = D.spools.findIndex(x => x.id === s.id);
        { const o0 = i < 0 ? null : D.spools[i]; if (!('restock' in s) && o0) s.restock = o0.restock || 0; if (s.remaining > 0) s.restock = 0; else if (o0 && o0.remaining > 0 && !s.restock) s.restock = now(); if (!s.restock) delete s.restock; }
        { const o = i < 0 ? null : D.spools[i]; if (!o) pushEv(s, s.remaining, 'neu', {src: 'App', note: 'Neu angelegt'}); else if (Math.round(o.remaining) !== Math.round(s.remaining)) { const last = (s.log || []).length > (o.log || []).length ? s.log[s.log.length - 1].k : ''; const k = last === 'verbrauch' ? 'verbrauch' : last === 'wiegen' ? 'wiegen' : s.remaining > o.remaining ? 'nachgefuellt' : 'korrektur'; pushEv(s, s.remaining - o.remaining, k, {src: 'App (manuell)', note: k === 'verbrauch' ? 'Verbrauch von Hand gebucht' : k === 'wiegen' ? 'Von Hand gewogen' : `Rest von ${Math.round(o.remaining)} g auf ${Math.round(s.remaining)} g geändert`}); } } if (i < 0) D.spools.push(s); else D.spools[i] = s; changed(); return J(s); }
      case '/api/spools/reorder': { const o = D.spools.find(x => x.id === b.id); if (!o) return E('Nicht gefunden', 404);
        const n = sanitize({...o, id: undefined, log: [], nfc: '', remaining: o.net, location: 'Bestellt', ordered: now(), replaces: o.id, prevLoc: o.location || '', notes: 'Nachbestellung'});
        delete n.restock; delete n.reordered; o.reordered = n.id; D.spools.push(n); pushEv(n, n.remaining, 'neu', {src: 'App', note: 'Nachbestellt'}); changed(); return J(n); }
      case '/api/spools/arrived': { const n = D.spools.find(x => x.id === b.id); if (!n) return E('Nicht gefunden', 404); n.location = n.prevLoc || ''; delete n.prevLoc; delete n.ordered; changed(); return J(n); }
      case '/api/spools/cancelorder': { const n = D.spools.find(x => x.id === b.id); if (!n) return E('Nicht gefunden', 404); n.location = 'Storniert'; delete n.ordered; const o = D.spools.find(x => x.id === n.replaces); if (o && o.reordered === n.id) delete o.reordered; changed(); return J(n); }
      case '/api/spools/restock': { const sp = D.spools.find(x => x.id === b.id); if (!sp) return E('Nicht gefunden', 404); if (b.on) sp.restock = now(); else delete sp.restock; changed(); return J(sp); }
      case '/api/spools/delete': { const i = D.spools.findIndex(x => x.id === b.id); if (i < 0) return E('Nicht gefunden', 404); if (D.spools[i].remaining > 0) pushEv(D.spools[i], -D.spools[i].remaining, 'geloescht', {src: 'App', note: 'Spule gelöscht'}, now(), 0); D.spools.splice(i, 1); changed(); return J({}); }
      case '/api/settings': if (typeof b.autoBook === 'boolean') D.auto = b.autoBook; if (b.minDelta != null) D.minDelta = +b.minDelta; return J({});
      case '/api/book': { const [ok, m] = book(b.id || sc.spool, false); say(m); return ok ? J({msg: m}) : E(m); }
      case '/api/tare': say('Tara gesetzt'); return J({});
      case '/api/labels/print': return J({ok: true, copies: b.copies || 1});
      case '/api/mail/check': return J({ok: true, added: [], msg: 'Demo: keine echte Verbindung zum Postfach'});
      case '/api/calibrate': say('Kalibriert'); return J({});
      case '/api/nfc/assign': { if (!sc.uid) return E('Kein Tag auf dem Leser'); const s = get(b.id); if (!s) return E('Spule nicht gefunden', 404);
        D.spools.forEach(o => { if (o.nfc === sc.uid) o.nfc = ''; }); s.nfc = sc.uid; sc.spool = s.id; sc.booked = false; changed(); say('Tag zugewiesen'); return J({}); }
      case '/api/nfc/write': { const s = get(b.id); if (!s) return E('Spule nicht gefunden', 404); sc.pending = s.id; say('Tag jetzt auflegen …');
        setTimeout(() => { if (sc.pending !== s.id) return; const uid = sc.uid || hexUid(); D.spools.forEach(o => { if (o.nfc === uid) o.nfc = ''; });
          s.nfc = uid; sc.pending = ''; sc.uid = uid; sc.spool = s.id; changed(); say('Tag beschrieben'); }, 2200); return J({}); }
      case '/api/nfc/cancel': sc.pending = ''; return J({});
      case '/api/printers': { const id = b.id || 'p' + Math.random().toString(16).slice(2, 6); let p = D.printers.find(x => x.id === id);
        if (!p) { p = {id, assign: {}, status: {connected: true, state: 'IDLE', progress: null, job: '', error: '', active: [], note: '', slots: b.type === 'bambu'
          ? ['A0', 'A1', 'A2', 'A3'].map((k, i) => ({key: k, label: 'AMS A' + (i + 1), type: '', brand: '', color: '', loaded: false, tag: ''}))
          : b.type === 'snapmaker' ? ['e0', 'e1', 'e2', 'e3'].map((k, i) => ({key: k, label: 'Kopf ' + (i + 1), type: '', brand: '', color: '', loaded: false, tag: ''}))
          : [{key: 'ext', label: 'Spulenhalter', type: '', brand: '', color: '', loaded: false, tag: ''}]}}; D.printers.push(p);
          if (b.type === 'creality') p.status.note = 'K1C'; if (b.type === 'snapmaker') p.status.note = 'Snapmaker U1'; }
        Object.assign(p, {name: b.name || ({bambu: 'Bambu Lab', creality: 'Creality K1C', snapmaker: 'Snapmaker U1'})[b.type], type: b.type, host: b.host, serial: b.serial || '', hasCode: !!b.code || p.hasCode, enabled: b.enabled !== false});
        return J({id}); }
      case '/api/jobs/book': { const j = D.jobs.find(x => x.printer === b.printer && Math.abs(x.start - b.start) < 1), ln = j && j.usage[b.idx], s = get(b.spool);
        if (!ln) return E('Druck nicht gefunden', 404); if (!s) return E('Spule nicht gefunden', 404); if (ln.spool || ln.booked) return E('Dieser Verbrauch ist schon gebucht', 409);
        const g = Math.round(ln.g); s.remaining = Math.max(0, s.remaining - g); s.updated = now(); addLog(s, -g, 'druck', j.name, j.printer);
        Object.assign(ln, {spool: s.id, name: nameOf(s), booked: true}); changed(); return J({remaining: s.remaining, g}); }
      case '/api/printers/delete': D.printers = D.printers.filter(p => p.id !== b.id); return J({});
      case '/api/printers/assign': { const p = D.printers.find(x => x.id === b.printer); if (!p) return E('Drucker nicht gefunden', 404);
        if (b.spool) { D.printers.forEach(o => Object.keys(o.assign).forEach(k => { if (o.assign[k] === b.spool) delete o.assign[k]; })); p.assign[b.slot] = b.spool; } else delete p.assign[b.slot];
        return J({}); }
      case '/api/backups/now': return J({name: backup('manuell')});
      case '/api/backups/restore': { const bk = D.backups.find(x => x.name === b.name); if (!bk) return E('Backup nicht gefunden', 404);
        const safety = backup('vor-wiederherstellung'); D.spools = clone(bk.data); D.rev++; return J({restored: D.spools.length, safety}); }
      case '/api/firmware/install': { if (sc.ota) return E('Update läuft schon', 409);
        const target = D.fw.version; sc.ota = `Update auf ${target} angefordert …`; say(sc.ota);
        [[1500, 'Lade Firmware … 20 %'], [3000, 'Lade Firmware … 55 %'], [4500, 'Lade Firmware … 90 %'], [6000, `Update auf ${target} installiert - Neustart`]]
          .forEach(([t, m]) => setTimeout(() => { sc.ota = m; }, t));
        setTimeout(() => { sc.fw = target; sc.ota = ''; say(`Waage läuft mit Firmware ${target}`); }, 9000); return J({}); }
      case '/api/update/install': { if (D.app.latest === D.app.version) return E(`Version ${D.app.latest} ist nicht neuer als die laufende Version ${D.app.version}`, 409);
        backup('vor-update'); const v = D.app.latest; setTimeout(() => { D.app.version = v; }, 2500); return J({installed: v}); }
      case '/api/update/reset': setTimeout(() => { D.app.version = '1.2.0'; }, 2000); return J({});
    }
    return E('Nicht gefunden', 404);
  }
  async function rawApi(path, q, blob) {
    if (path === '/api/firmware/upload') {
      const tag = await findMarker(blob);
      if (!tag) return E('Keine Filamentor-Firmware erkannt (Update per WLAN gibt es ab Firmware 1.2.0)');
      const [variant, version] = tag.split(':');
      if (variant !== 'waage') return E('Das ist die Firmware der Komplettversion. Sie wird auf ihrer eigenen Weboberfläche unter Einstellungen → Firmware-Update eingespielt.');
      D.fw = {version, size: blob.size, md5: 'demo', uploaded: new Date().toLocaleString('sv').slice(0, 16)};
      return J(D.fw);
    }
    if (path === '/api/update/upload') return E('Updates per Datei gehen nur mit Passwortschutz: APP_PASSWORD in docker-compose.yml setzen', 403);
    if (path === '/api/import/file') {
      let items;
      try { const j = JSON.parse(await blob.text()); items = Array.isArray(j) ? j : (j.spools || j.items || []); }
      catch { return E('Die Demo liest nur JSON-Dateien (z. B. den Filamentor-Export).'); }
      const list = items.filter(o => o && typeof o === 'object').map(sanitize);
      const nw = list.filter(s => !get(s.id)).length;
      if (q.get('dry') !== '1') { list.forEach(s => { const i = D.spools.findIndex(x => x.id === s.id); if (i < 0) D.spools.push(s); else D.spools[i] = s; }); changed(); }
      return J({format: 'Filamentor-JSON', count: list.length, new: nw, updated: list.length - nw, skipped: 0,
                sample: list.slice(0, 8).map(s => `${s.brand} ${s.material} ${s.colorName} – ${s.remaining} g`.trim())});
    }
    return E('Nicht gefunden', 404);
  }
  const realFetch = window.fetch.bind(window);
  window.fetch = async (input, init = {}) => {
    const url = new URL(typeof input === 'string' ? input : input.url, location.href);
    if (!url.pathname.startsWith('/api/')) return realFetch(input, init);
    await new Promise(r => setTimeout(r, 60));
    const method = (init.method || 'GET').toUpperCase();
    try {
      if (init.body instanceof Blob || init.body instanceof ArrayBuffer) return await rawApi(url.pathname, url.searchParams, new Blob([init.body]));
      return await api(method, url.pathname, url.searchParams, init.body);
    } catch (e) { return E('Demo-Fehler: ' + e.message, 500); }
  };

  // Downloads (Export, Backups): in der Demo nur ein Hinweis
  document.addEventListener('click', e => {
    const a = e.target.closest('a[href^="/api/"]'); if (!a) return;
    e.preventDefault();
    if (typeof toast === 'function') toast('In der Demo gibt es keine Downloads – im echten Filamentor lädt dieser Knopf die Datei herunter.');
  }, true);
})();
