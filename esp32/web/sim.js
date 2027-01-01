// Pretend controller for the preview: a 7 hour cook, then live readings every 2 seconds.
// The firmware will replace this file with one that has the same functions and talks to the ESP32.
// Status reports have the original HeaterMeter's format. Setting names are those of its Configuration page,
// except that the alarm switches, output flags, LED inversion and lid method each have their own.
var api = (() => {
  const HOUR = 3600, now = () => Math.floor(Date.now() / 1000);
  const cfg = {
    pn0: 'Pit', pn1: 'Brisket', pn2: 'Pork Butt', pn3: 'Ribs', pt0: 3, pt1: 1, pt2: 1, pt3: 1,
    pcr0: 5, pcr1: 10000, pcr2: 10000, pcr3: 10000, po0: 0, po1: 0, po2: 0, po3: 0,
    pidp: 4, pidi: 0.02, pidd: 5, fflor: 30, fmin: 5, fmax: 100, fsmax: 100, smin: 100, smax: 200, sceil: 60,
    oflag0: 0, oflag1: 0, oflag4: 16, oflag5: 64, lb: 50, lbn: 255, le0: 2, le1: 14, le2: 12, lei0: 0, lei1: 0, lei2: 0,
    lm_lid_method: 1, ld: 240, lo: 6, sp: '225F', apikey: 'b7e1f04c92d85a3667c0d1f9e84a2b35',
    pall0: 200, palh0: 260, pall1: -40, palh1: 203, pall2: -40, palh2: 195, pall3: -40, palh3: -200,
    ramp: 0, rampwatch: [1], ramptrigger: 180, ramptarget: 205,
    etoname: '', etoaddress: '', esubject: 'HeaterMeter alarm', emsg: '{probe} is {temp}°, past its {limit}° alarm.',
    sphone: '', sprovider: 'vtext.com', sother: '', smsg: '{probe} {temp}°',
    pprovider: 'pushover', pkey: '', ptitle: 'HeaterMeter', puser: '', ptoken: '', psound: 'pushover', pmsg: '{probe} is {temp}°',
  };
  for (let i = 0; i < 4; i++) {
    const c = COEFFS[5].k; cfg['pca' + i] = c[0]; cfg['pcb' + i] = c[1]; cfg['pcc' + i] = c[2];
    for (const h of 'LH') Object.assign(cfg, { ['email' + h + i]: 0, ['sms' + h + i]: 0, ['push' + h + i]: h == 'H' && i > 0 ? 1 : 0, ['sp' + h + i]: '', ['ra' + h + i]: 0 });
  }
  let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647 - .5;
  const s = { set: 225, manual: null, pit: 68, food: [39, 41, 38], i: 0, p: 0, d: 0, dt: 0, out: 0, avg: 0, lid: 0, ring: null, hushed: {} };
  let hist = [], pid = false, on = {};
  let unit = 'F', real = 'F'; // unit can also be A (ADC) or R (ohms), real is the last of °F and °C
  const C = () => real == 'C', toU = f => f == null ? f : C() ? (f - 32) / 1.8 : f, toF = v => C() ? v * 1.8 + 32 : +v, r1 = v => v == null ? v : +v.toFixed(1); // the simulation itself runs in °F
  const emit = (k, v) => on[k] && on[k](v);
  const f2 = () => { const o = s.lid ? 0 : s.out;
    return { fan: o <= cfg.fflor ? 0 : Math.min(cfg.fmax, (o - cfg.fflor) / (100 - cfg.fflor) * 100), servo: Math.min(100, o / cfg.sceil * 100) }; };
  function step(dt) {
    const e = s.set == null ? 0 : s.set - s.pit, was = s.pit;
    s.p = cfg.pidp * e;
    const w = +cfg.ramp && s.manual == null && s.set != null ? cfg.rampwatch : [], warm = w.length ? w.reduce((a, i) => a + s.food[i - 1], 0) / w.length : 0;
    if (warm > toF(cfg.ramptrigger) && +cfg.ramptarget > +cfg.ramptrigger) { s.ramp ??= { s: s.set, ta: toF(cfg.ramptarget) }; s.set = Math.round(s.ramp.s - (s.ramp.s - s.ramp.ta) * Math.min(1, (warm - toF(cfg.ramptrigger)) / (toF(cfg.ramptarget) - toF(cfg.ramptrigger)))); } else s.ramp = null;
    if (s.set == null) s.i = s.out = 0;
    else if (s.manual != null) s.out = s.manual;
    else {
      if (!s.lid && Math.abs(s.p) < 60) s.i = Math.max(0, Math.min(100, s.i + cfg.pidi * e * dt / 4));
      s.out = Math.max(0, Math.min(100, s.p + s.i));
    }
    const heat = s.lid ? 0 : s.out / 100 * 330 / 2400, loss = (s.pit - 68) / (s.lid ? 700 : 2400);
    s.pit += (heat - loss) * dt + rnd() * .12 * Math.sqrt(dt);
    s.d = -cfg.pidd * (s.pit - was) / dt; s.dt = s.pit - was;
    [2.1e-5 * 2, 1.75e-5 * 2, 2.6e-5 * 2].forEach((k, n) => { const f = s.food[n], stall = f > 152 && f < 166 ? .3 : 1; s.food[n] += (s.pit - f) * k * stall * dt; });
    s.avg += (( s.lid ? 0 : s.out) - s.avg) * Math.min(1, dt / 240);
    if (s.lid) s.lid = Math.max(0, s.lid - dt);
  }
  // time, set, pit, food 1 to 3, output (negative while the lid is open), fan, servo
  const row = t => { const o = f2(); return [t, s.set, +s.pit.toFixed(1), ...s.food.map(x => +x.toFixed(1)), s.lid ? -s.lid : Math.round(s.out), Math.round(o.fan), Math.round(o.servo)]; };
  const T0 = now() - 7 * HOUR;
  for (let t = T0, n = 0; t < now(); t += 10, n++) {
    if (t - T0 == 3 * HOUR || t - T0 == 5.4 * HOUR) s.lid = 240;
    step(10); if (n % 3 == 0) hist.push(row(t));
  }
  const slope = n => { const a = hist[Math.max(0, hist.length - 40)], b = hist[hist.length - 1]; return (b[n] - a[n]) / (b[0] - a[0]) * HOUR; };
  function status() {
    const o = f2(), temps = [s.pit, ...s.food].map((v, i) => {
      const lo = cfg['pall' + i], hi = cfg['palh' + i], c = +cfg['pt' + i] ? +(toU(v) + +cfg['po' + i]).toFixed(1) : null;
      return { n: cfg['pn' + i], c, dph: i && c != null ? +(slope(2 + i) / (C() ? 1.8 : 1)).toFixed(1) : null, a: { l: lo, h: hi, r: s.ring && s.ring.i == i ? s.ring.t : null } };
    });
    return { time: now(), u: unit, set: s.manual != null ? -s.manual : r1(toU(s.set)), ramp: s.ramp && { s: r1(toU(s.ramp.s)), ta: r1(toU(s.ramp.ta)) }, lid: Math.round(s.lid), temps,
      fan: { c: s.lid ? 0 : Math.round(s.out), a: Math.round(s.avg), f: Math.round(o.fan), s: Math.round(o.servo) } };
  }
  function ring(i, t) {
    const o = status().temps[i]; s.ring = { i, t };
    emit('alarm', { atype: t, pn: o.n, c: o.c, t: Math.abs(t == 'H' ? o.a.h : o.a.l) }); emit('status', status());
  }
  function check() {
    if (s.ring) return;
    status().temps.forEach((o, i) => { for (const [t, past] of [['H', o.a.h > 0 && o.c >= o.a.h], ['L', o.a.l > 0 && o.c != null && o.c <= o.a.l && !(i == 0 && s.lid)]]) {
      if (!past) s.hushed[i + t] = 0; else if (!s.ring && !s.hushed[i + t]) ring(i, t); } });
  }
  const kept = {}; // so that a change there and back gives the same numbers
  function convert(was) { // keeps every stored temperature at the same heat when the units change
    if (was == C()) return; const to = v => C() ? (v - 32) / 1.8 : v * 1.8 + 32;
    for (const k in cfg) {
      const v = cfg[k], n = Number(v); let x;
      if (/^pal[lh]/.test(k)) x = n && Math.sign(n) * Math.max(1, Math.round(to(Math.abs(n)))); // the sign is its switch
      else if (/^ramp(trigger|target)/.test(k)) x = Math.round(to(n));
      else if (/^po\d/.test(k)) x = r1(C() ? n / 1.8 : n * 1.8);
      else if (/^sp[LH]/.test(k) && v !== '' && n > 0) x = Math.round(to(n));
      else continue;
      if (kept[k]?.[0] === v) x = kept[k][1]; kept[k] = [x, v]; cfg[k] = x;
    }
  }
  function setTemp(v) {
    const was = C();
    cfg.ramp = 0; s.ramp = null;
    v = String(v).trim().toUpperCase(); const n = parseFloat(v);
    if (/[AR]$/.test(v)) { unit = v.slice(-1); cfg.sp = '0' + unit; }
    else if (v[0] == 'O') { s.set = null; s.manual = null; cfg.sp = 'O'; }
    else if (v[0] == '-' || v.endsWith('%')) { s.set ??= 225; s.manual = Math.min(100, Math.abs(n)); cfg.sp = '-' + s.manual; }
    else if (n >= 0) { unit = real = /[CF]$/.test(v) ? v.slice(-1) : real; s.set = toF(n); s.manual = null; cfg.sp = n + unit; } // without a letter the units stay
    convert(was);
  }
  function peaks() { // the low after the last lid opening, and the high after that
    const z = hist.findLastIndex(r => r[6] < 0), a = hist.slice(z + 1), b = hist.slice(Math.max(0, z - 4), z + 20); if (z < 0 || a.length < 20) return {};
    const lo = b.reduce((p, r) => r[2] < p[2] ? r : p), hi = a.filter(r => r[0] > lo[0] && r[0] < lo[0] + 3600).reduce((p, r) => r[2] > p[2] ? r : p, lo), half = hi[0] - lo[0], amp = (hi[2] - lo[2]) / (C() ? 1.8 : 1);
    return { L: { time: lo[0], val: r1(toU(lo[2])), trend: -1 }, H: { time: hi[0], val: r1(toU(hi[2])), trend: 1, half, period: half * 2, amp } };
  }
  let seen = now(), noted = seen;
  const wait = (v, ms = 350) => new Promise(r => setTimeout(() => r(v), ms));
  const day = n => { const d = new Date(Date.now() - n * 864e5); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); };
  let files = [{ name: day(20), size: '412 KB', time: Date.now() - 20 * 864e5, desc: 'Pit, Brisket, Pork Butt, Ribs' }, { name: day(6) + ' ribs', size: '287 KB', time: Date.now() - 6 * 864e5, desc: 'Pit, Ribs' }];
  return {
    sample: true,
    listen(h) {
      on = h; emit('status', status()); emit('peaks', peaks());
      setInterval(() => {
        seen = Math.max(seen, now() - 24 * HOUR); // catches up after the device slept
        while (seen < now()) { const dt = Math.min(5, now() - seen); step(dt); seen += dt; if (seen - noted >= 30) { hist.push(row(seen)); noted = seen; } }
        check(); emit('peaks', peaks()); emit('status', status()); if (pid) emit('pid', { p: s.p, i: s.i, d: s.d, t: s.dt / (C() ? 1.8 : 1) }); }, 2000);
    },
    history: () => wait(hist.map(r => r.map((v, i) => i > 0 && i < 6 ? r1(toU(v)) : v)), 120),
    config: () => ({ ...cfg, u: real }),
    set(o) {
      if (o.u) { const was = C(); unit = real = o.u; convert(was); if (s.set != null && s.manual == null) cfg.sp = Math.round(toU(s.set)) + real; }
      if ('sp' in o) setTemp(o.sp); // first, because it can change the units
      for (const k in o) {
        if (k == 'sp' || k == 'u') continue;
        if (k == 'lid') s.lid = o[k] ? +cfg.ld : 0;
        else if (k == 'silence') { if (s.ring) s.hushed[s.ring.i + s.ring.t] = 1; s.ring = null; emit('alarm', {}); }
        else if (k == 'pid') { pid = !!o[k]; if (pid) emit('pid', { p: s.p, i: s.i, d: s.d, t: s.dt / (C() ? 1.8 : 1) }); }
        else if (k in cfg) cfg[k] = o[k];
        if (/^pal/.test(k)) s.hushed = {};
      }
      emit('status', status()); return wait(true);
    },
    testAlarm: (i, t) => { ring(i, t); return wait(true); },
    archives: () => files.slice().sort((a, b) => a.time - b.time),
    stash: name => { files.push({ name, size: Math.round(hist.length * .06) + ' KB', time: Date.now(), desc: status().temps.map(t => t.n).join(', ') }); return wait(true); },
    rename: (a, b) => { files.find(f => f.name == a).name = b; return wait(true); },
    remove: name => { files = files.filter(f => f.name != name); return wait(true); },
    resetHistory: () => { hist = [row(now() - 2), row(now())]; return wait(true); },
    networks: () => wait([{ ssid: 'Backyard', q: 92, db: -48, bssid: '02:00:00:00:00:01', sec: 'WPA2', ch: 6 }, { ssid: 'Kitchen', q: 61, db: -64, bssid: '02:00:00:00:00:02', sec: 'WPA2', ch: 1 }, { ssid: 'Neighbor', q: 34, db: -78, bssid: '02:00:00:00:00:03', sec: 'WPA/WPA2', ch: 11 }, { ssid: 'Guest', q: 22, db: -84, bssid: '02:00:00:00:00:04', sec: 'Open', ch: 6 }], 900),
    firmware: () => [{ name: 'heatermeter-esp32-2.bin', size: '1.4MB', date: 'Sample' }, { name: 'heatermeter-esp32-1.bin', size: '1.4MB', date: 'Sample' }],
  };
})();
