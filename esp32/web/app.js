// HeaterMeter web page. The layout, tabs and settings follow Bryan Mayland's LinkMeter pages (MIT License).
{
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const pref = (k, v) => { try { return v === undefined ? localStorage['hm.' + k] : localStorage['hm.' + k] = v; } catch { return undefined; } };
const page = $('#page');
let st = null, hist = [], admin = !!api.sample, showing = 0, files = [], view = null, pidOn = false, lastSeen = 0, range = null, dirty = {}, peaks = null;

// ---------- small helpers
const time = (d, sec) => new Date(d).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit', ...(sec && { second: '2-digit' }) });
function timer(s, sec) { s = Math.round(s); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return [h && h + 'h', m && m + 'm', sec && s % 60 && s % 60 + 's'].filter(Boolean).join(' ') || (sec ? '0s' : '0m'); }
const SP = /^(o(ff)?|-?\d+(\.\d+)?\s*[%fc]?)$/i, SPMSG = 'Enter a temperature, a percentage such as 40%, or Off';
const spBad = v => !SP.test(v.trim()) ? SPMSG : st.max && !/^[-o]|%$/i.test(v.trim()) && parseFloat(v) > st.max && !/[cf]$/i.test(v.trim()) ? `The highest temperature allowed is ${st.max}${deg()}` : '';
const oops = e => { toast(e?.status ? e.message : 'The HeaterMeter did not answer. Nothing was changed'); if (e?.status == 401) { admin = false; paint(); } };
const send = o => api.set(o).catch(oops);
let toastT; function toast(t) { const e = $('#toast'); e.textContent = t; e.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => e.hidden = true, 3200); }
function ask(title, text, acts, body = '', d = $('#dlg')) { // the first action is Cancel, also for Escape. Enter runs the last
  const n = acts.length - 1, first = body.includes('<input') ? -1 : acts[n][2] ? 0 : n;
  d.innerHTML = `<form method="dialog"><h2>${esc(title)}</h2><p>${esc(text)}</p>${body}<div class="acts">${acts.map((a, i) => `<button${i < n ? ' type="button"' : ''} value="${i}"${a[2] ? ' class="bad"' : ''}${i == first ? ' autofocus' : ''}>${esc(a[0])}</button>`).join('')}</div></form>`;
  d.querySelectorAll('[type=button]').forEach(b => b.onclick = () => d.close(b.value));
  d.onclose = () => acts[d.returnValue || 0]?.[1]?.(d);
  d.returnValue = ''; if (!d.open) d.showModal();
}
const opts = (list, v) => list.map(([k, n, off]) => `<option value="${esc(k)}"${String(k) == String(v) ? ' selected' : ''}${off ? ' disabled' : ''}>${esc(n)}</option>`).join('');

const deg = () => '°' + (/[CF]/.test(st?.u) ? st.u : ''); // the unit chosen on the Configuration page
const big = (e, t, v) => { e.innerHTML = v == null ? esc(t) : `${esc(v)}<small>${deg()}</small>`; e.classList.toggle('long', v >= 1000); }; // number with a smaller unit

// ---------- graph
const S = [ // key, column in a history row, color, line width
  { k: 'out', col: 6, c: '--out', name: () => 'Output' }, { k: 'fan', col: 7, c: '--out', name: () => 'Fan' }, { k: 'servo', col: 8, c: '--srv', name: () => 'Servo' },
  { k: 'set', col: 1, c: '--red', w: 1.5, name: () => 'Set' }, ...[3, 2, 1, 0].map(i => ({ k: 'p' + i, col: 2 + i, c: '--p' + i, w: i ? 2 : 3, name: () => st?.temps[i].n || '' })),
];
const shown = new Set((pref('lines') || 'p0,p1,p2,p3').split(','));
const color = v => { const e = $('#graphs'); e.style.color = `var(${v})`; const c = getComputedStyle(e).color; e.style.color = ''; return c; };
const outMode = () => +(pref('out') ?? 1);
const visible = s => s.col < 6 ? s.k == 'set' || shown.has(s.k) : ({ out: [1], fan: [2, 4], servo: [3, 4] })[s.k].includes(outMode());
const val = (r, s) => s.k == 'set' ? (r[1] > 0 ? r[1] : null) : s.col >= 6 ? Math.max(0, r[s.col]) : r[s.col];
let geo = null, overGeo = null;
function full() { const h = +(pref('range') || 0), b = hist.length ? hist[hist.length - 1][0] : Date.now() / 1000, a = hist.length ? hist[0][0] : b - 60; return h ? [b - h * 3600, b] : [a, Math.max(b, a + 60)]; }
function plot(cv, a, b, big, data = hist) {
  const w = cv.clientWidth, h = cv.clientHeight, dpr = devicePixelRatio || 1, g = cv.getContext('2d');
  if (!w) return null;
  cv.width = w * dpr; cv.height = h * dpr; g.scale(dpr, dpr); g.font = '12px -apple-system,system-ui,sans-serif';
  const L = big ? 40 : 4, r0 = w - (big ? 44 : 4), T = 8, B = h - (big ? 26 : 20), rows = data.filter(r => r[0] >= a - 60 && r[0] <= b), temps = S.filter(s => s.col < 6 && visible(s));
  let lo = Infinity, hi = -Infinity; for (const r of rows) for (const s of temps) { const v = val(r, s); if (v != null) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }
  if (lo == Infinity) { lo = 0; hi = 100; }
  const step = [1, 2, 5, 10, 25, 50, 100, 200, 500].find(x => (hi - lo) / x <= 6) || 1000; lo = Math.floor((lo - .5) / step) * step; hi = Math.ceil((hi + .5) / step) * step;
  const R = r0 - (big && hi >= 1000 ? 12 : 0);
  const X = t => L + (t - a) / (b - a) * (R - L), Y = v => B - (v - lo) / (hi - lo) * (B - T), P = v => B - v / 100 * (B - T), dim = color('--dim'), line = color('--line');
  g.lineWidth = 1; g.strokeStyle = line; g.fillStyle = dim;
  if (big) { g.textBaseline = 'middle';
    for (let v = lo; v <= hi; v += step) { g.beginPath(); g.moveTo(L, Y(v)); g.lineTo(R, Y(v)); g.stroke(); g.textAlign = 'left'; g.fillText(v + deg(), R + 7, Y(v)); }
    if (outMode()) { g.textAlign = 'right'; for (const v of [0, 50, 100]) g.fillText(v + '%', L - 6, P(v)); } }
  const span = b - a, ts = [60, 300, 600, 900, 1800, 3600, 7200, 10800, 21600].find(x => span / x <= (R - L) / 74) || 43200, off = new Date(b * 1000).getTimezoneOffset() * 60;
  g.textAlign = 'center'; g.textBaseline = 'alphabetic';
  for (let t = Math.ceil((a - off) / ts) * ts + off; t <= b; t += ts) { const x = X(t); if (x < L + 24 || x > R - 24) continue; const d = new Date(t * 1000); g.fillText(ts >= 3600 ? d.toLocaleTimeString([], { hour: 'numeric' }) : time(d), x, h - 5); }
  g.save(); g.beginPath(); g.rect(L, T - 3, R - L, B - T + 4); g.clip();
  if (outMode()) { g.fillStyle = color('--yellow'); g.globalAlpha = .4; let s0 = null; for (const r of [...rows, [b, 0, 0, 0, 0, 0, 0]]) { const o = r[6] < 0; if (o && s0 == null) s0 = r[0]; if (!o && s0 != null) { g.fillRect(X(s0), T, Math.max(1, X(r[0]) - X(s0)), B - T); s0 = null; } } g.globalAlpha = 1; }
  const fill = (x2, x1) => { g.lineTo(x2, B); g.lineTo(x1, B); g.globalAlpha = .28; g.fill(); g.globalAlpha = 1; };
  for (const s of S) {
    if (!visible(s)) continue;
    const pct = s.col >= 6, F = pct ? P : Y; g.strokeStyle = g.fillStyle = color(s.c); g.lineWidth = big ? s.w || 1 : 1; g.lineJoin = 'round'; g.beginPath(); let last = null, first = null, was = 0;
    for (const r of rows) { const v = val(r, s); if (v == null) { last = null; continue; } if (r[0] - was > 300) { if (pct && last != null) { g.stroke(); fill(last, first); g.beginPath(); } last = null; first = null; } was = r[0]; last == null ? g.moveTo(X(r[0]), F(v)) : g.lineTo(X(r[0]), F(v)); first ??= X(r[0]); last = X(r[0]); }
    g.stroke(); if (pct && last != null) fill(last, first);
  }
  g.restore();
  return { a, b, L, R, T, B, X, Y, t: x => a + (x - L) / (R - L) * (b - a) };
}
function draw() {
  if (view != 'home' || !$('#graph')) return;
  const [a, b] = full(); if (range?.live) range = { a: Math.max(a, b - (range.b - range.a)), b, live: true };
  geo = plot($('#graph'), range?.a ?? a, range?.b ?? b, true); overGeo = plot($('#over'), a, b, false);
  if (range && overGeo) { const g = $('#over').getContext('2d'), x = overGeo.X(range.a), x2 = overGeo.X(range.b); g.fillStyle = color('--blue'); g.globalAlpha = .22; g.fillRect(x, 0, x2 - x, overGeo.B + 2); g.globalAlpha = 1; g.fillRect(x - 2, 0, 3, overGeo.B + 2); g.fillRect(x2 - 1, 0, 3, overGeo.B + 2); }
}
function tip(e) {
  const box = $('#tip'), r = $('#graph').getBoundingClientRect(), x = e.clientX - r.left; if (!geo || x < geo.L || x > geo.R || !hist.length) return box.hidden = true;
  const t = geo.t(x), n = hist.reduce((p, q) => Math.abs(q[0] - t) < Math.abs(p[0] - t) ? q : p); if (Math.abs(n[0] - t) > 300) return box.hidden = true;
  const it = [...S.slice(4).reverse(), S[3], ...S.slice(0, 3)].map(s => [s, val(n, s)]).filter(p => p[1] != null);
  box.innerHTML = `<b>${esc(time(n[0] * 1000))}${n[6] < 0 ? ' · Lid open' : ''}</b>` + it.map(([s, v]) => `<span style="--c:var(${s.c})"><i></i>${esc(s.name())}<em>${s.col < 6 ? v.toFixed(1) + deg() : v + '%'}</em></span>`).join('') + peakText(n[0]);
  box.hidden = false; const p = $('#graphs').getBoundingClientRect(), X = geo.X(n[0]) + r.left - p.left, w = box.offsetWidth; box.style.left = Math.max(6, X + 14 + w < p.width - 6 ? X + 14 : X - w - 14) + 'px'; box.style.top = '26px';
}
function peakText(t) { // the last high or low pit peak, when the pointer is within 5 minutes of it
  const [p] = peaks ? [peaks.H, peaks.L].filter(p => p?.time && Math.abs(p.time - t) < 300).sort((a, b) => Math.abs(a.time - t) - Math.abs(b.time - t)) : []; if (!p) return '';
  return `<small>${p.trend > 0 ? 'High' : 'Low'} Peak ${p.val}${deg()}${p.period ? `<br>Period: ${p.period}s` : ''}${p.half ? `<br>Half: ${p.half}s ${p.amp.toFixed(2)}${deg()}` : ''}</small>`;
}
function overDrag(cv) {
  let from = null;
  const at = e => { const r = cv.getBoundingClientRect(); return Math.min(overGeo.b, Math.max(overGeo.a, overGeo.t(e.clientX - r.left))); };
  cv.onpointerdown = e => { if (!overGeo) return; from = at(e); cv.setPointerCapture(e.pointerId); };
  cv.onpointermove = e => { if (from == null) return; const t = at(e), a = Math.min(from, t), b = Math.max(from, t); if (b - a > (overGeo.b - overGeo.a) / 60) { range = { a, b, live: b >= overGeo.b }; draw(); } };
  cv.onpointerup = e => { if (from != null && Math.abs(at(e) - from) <= (overGeo.b - overGeo.a) / 60) { range = null; draw(); } from = null; };
}

// ---------- home
const FLAME = '<svg id="fire" viewBox="0 0 800 235" preserveAspectRatio="xMidYMax slice" aria-hidden="true"><defs>' +
  [['r', '#ff453a', '#d70015'], ['o', '#ff9f0a', '#ff6a00'], ['y', '#ffd60a', '#ffb000']].map(([i, a, b]) => `<linearGradient id="g${i}" x1="0" y1="0" x2="0" y2="1"><stop stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient>`).join('') +
  '<path id="f" d="M0 235V120C16 104 22 78 14 44C50 70 62 104 54 138C72 122 78 92 66 60C108 86 120 128 108 162C124 150 132 126 126 100C150 122 160 146 160 170V235Z"/></defs>' +
  [['r', 1.18, 0], ['o', .9, 58], ['y', .62, 24]].map(([c, s, x]) => `<g fill="url(#g${c})">` + [-1, 0, 1, 2, 3, 4, 5].map(i => `<use href="#f" transform="translate(${i * 158 + x} ${235 - 235 * s}) scale(1 ${s})"/>`).join('') + '</g>').join('') + '</svg>';
const BELL = '<svg viewBox="0 0 24 24"><path d="M12 2.5a6.2 6.2 0 0 0-6.2 6.2c0 5.2-2 6.6-2 8h16.4c0-1.4-2-2.8-2-8A6.2 6.2 0 0 0 12 2.5zM9.6 18.4a2.5 2.5 0 0 0 4.8 0z"/></svg>';
const ICON = { home: 'M4 11l8-7 8 7v9h-5v-6H9v6H4z', alarms: 'M6 17c1-1.500 1-3 1-7a5 5 0 0 1 10 0c0 4 0 5.500 1 7zM10 20h4', archive: 'M4 5h16v4H4zM5.500 9v10h13V9M10 13h4', config: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 4.800v4.400M9 14.800v4.400' };
const navLink = (id, name) => `<a href="#${id}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ICON[id] || ICON.config}"/></svg>${name}</a>`;
const RANGES = [['', 'Auto scale'], ['1', '1 hour'], ['6', '6 hours'], ['12', '12 hours'], ['24', '24 hours']], OUTS = [[0, 'Hide output'], [1, 'Show output'], [2, 'Show fan'], [3, 'Show servo'], [4, 'Show fan/servo']];
const V = {};
V.home = () => {
  page.innerHTML = `<div id="warn" role="alert" hidden></div><section id="top" aria-label="Temperatures">${FLAME}
    <div class="bar"><button id="lid" title="Tap to toggle lid mode"></button><span id="clock"></span></div>
    <div id="pit"><button class="edit" id="pn0"></button><div id="temp0">---</div><div id="ramp" hidden></div><div class="glass" id="pidbox" hidden></div>
      <div class="low"><div><button class="bell" id="bell0" hidden>${BELL}</button></div><div class="glass" id="setbox">Set <button class="edit" id="set">---</button></div></div></div>
    <button id="fan" class="glass" title="Show PID detail"><span id="fanc"></span><span id="fanf"></span><span id="fana"></span><span id="fanl"></span></button>
    <div id="probes">${[1, 2, 3].map(i => `<div class="probe glass" style="--c:var(--p${i})"><div class="who"><button class="sw" data-line="p${i}" aria-pressed="${shown.has('p' + i)}" aria-label="Show probe ${i} on the graph"></button><button class="edit" id="pn${i}"></button></div><div class="pt" id="temp${i}">-</div><div class="foot"><button class="bell" id="bell${i}" hidden>${BELL}</button><span id="dph${i}"></span></div></div>`).join('')}</div></section>
    <section id="graphs" class="card" aria-label="Temperature graph"><canvas id="graph" role="img" aria-label="Temperatures over time"></canvas><canvas id="over" role="img" aria-label="Whole cook. Drag across it to zoom, tap to reset"></canvas><div id="tip" hidden></div><div id="busy">Loading…</div></section>
    <nav id="nav" aria-label="Pages">${navLink('login', 'Login')}${navLink('alarms', 'Alarms')}${navLink('archive', 'Archive')}${navLink('config', 'Configuration')}</nav>
    <div id="opts"><select id="outsel" aria-label="Output on the graph">${opts(OUTS, outMode())}</select><select id="ranger" aria-label="Time range">${opts(RANGES, pref('range') || '')}</select></div>
    <div id="end"><span>Download <button id="png">Graph image</button><button id="csv">CSV data</button></span><a href="#lofi">Lo-fi Home</a></div>
    ${api.sample ? '<p class="sample">Preview with a simulated cook. No controller is connected.</p>' : ''}`;
  $('#lid').onclick = () => guard(() => { $('#lid').textContent = 'Toggling...'; send({ lid: st.lid ? 0 : 1 }).then(paint); });
  $('#fan').onclick = () => guard(() => { pidOn = !pidOn; $('#pidbox').hidden = true; send({ pid: pidOn }); paint(); });
  $$('.bell').forEach((b, i) => b.onclick = () => st.temps[+b.id.slice(4)].a.r ? guard(() => send({ silence: 1 })) : location.hash = 'alarms');
  for (let i = 0; i < 4; i++) $('#pn' + i).onclick = e => guard(() => edit(e.currentTarget ?? $('#pn' + i), st.temps[i].n, 13, v => v.trim() && send({ ['pn' + i]: v.trim() })));
  $('#setbox').onclick = e => { if (!$('#setbox input') && !$('#set').contains(e.target)) $('#set').click(); }; // the whole box is the button
  $('#setbox').onpointerdown = $('#setbox').onmousedown = e => { if ($('#setbox input') && e.target.tagName != 'INPUT') e.preventDefault(); }; // keeps the field open
 
  $('#set').onclick = () => guard(() => edit($('#set'), st.set == null ? 'Off' : st.set <= 0 ? -st.set + '%' : st.set, 5, v => send({ sp: v.trim() }), spBad));
  $$('[data-line]').forEach(b => b.onclick = () => { const k = b.dataset.line; shown.has(k) ? shown.delete(k) : shown.add(k); pref('lines', [...shown].join()); b.setAttribute('aria-pressed', shown.has(k)); draw(); });
  $('#outsel').onchange = e => { pref('out', e.target.value); draw(); };
  $('#ranger').onchange = e => { pref('range', e.target.value); range = null; draw(); };
  const g = $('#graph'); g.onpointermove = g.onpointerdown = tip; g.onpointerleave = () => $('#tip').hidden = true; overDrag($('#over'));
  $('#csv').onclick = () => save('heatermeter.csv', csv(hist));
  $('#png').onclick = () => { const c = $('#graph'), o = document.createElement('canvas'), x = o.getContext('2d'); o.width = c.width; o.height = c.height; x.fillStyle = color('--card'); x.fillRect(0, 0, o.width, o.height); x.drawImage(c, 0, 0); save('heatermeter.png', o.toDataURL('image/png')); };
  new ResizeObserver(draw).observe(g); paint();
  load();
};
const load = () => api.history().then(h => { hist = h; if ($('#busy')) $('#busy').hidden = true; draw(); }).catch(() => { if ($('#busy')) $('#busy').textContent = 'The graph could not be loaded'; });
const csv = (h, names = st.temps.map(t => t.n)) => ['Time,Set,' + names.map(n => '"' + n.replace(/"/g, '""') + '"').join() + ',Output,Fan,Servo', ...h.map(r => [new Date(r[0] * 1000).toISOString(), ...r.slice(1)].join())].join('\n');
function save(name, what) { // text, a Blob or an address
  if (api.sample) return toast('Downloads work on the real controller, not in this preview'); const url = what instanceof Blob || !/^data:/.test(what) ? URL.createObjectURL(what instanceof Blob ? what : new Blob([what], { type: 'text/csv' })) : what;
  const a = document.createElement('a'); a.href = url; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(url), 60000); }
function guard(f) { admin ? f() : V.login(f); }
function edit(btn, v, max, ok, no) { // no(value) says what is wrong with it
  const i = document.createElement('input'); i.value = v; i.maxLength = max; i.setAttribute('aria-label', 'New value'); btn.hidden = true; btn.after(i); i.focus(); i.select();
  const go = btn.id == 'set' && document.createElement('button'); if (go) { go.className = 'ok'; go.textContent = '✓'; go.setAttribute('aria-label', 'Set this temperature'); i.after(go); const since = Date.now(); go.onclick = e => { e.stopPropagation(); if (Date.now() - since > 400) end(true, 1); }; go.onkeydown = e => { if (e.key == 'Escape') end(false, 1); }; go.onblur = e => e.relatedTarget == i || i.onblur(e); } // the wait ignores a double tap
  let done = false; const end = (save, back) => { if (done) return; const why = save && i.value != v && no?.(i.value); if (why) { toast(why); if (back) return i.focus(); save = false; } done = true; const x = i.value; i.remove(); if (go) go.remove(); btn.hidden = false; if (back) btn.focus(); if (save && x != v) ok(x); };
  i.onkeydown = e => { if (e.key == 'Enter') { e.preventDefault(); end(true, 1); } if (e.key == 'Escape') end(false, 1); }; const touch = matchMedia('(pointer:coarse)').matches; i.onblur = e => $('dialog[open]') || (go && e.relatedTarget == go) || end(touch); // an alarm may interrupt typing
}
function paint() {
  if (!st) return;
  $$('a[href="#login"]').forEach(a => a.hidden = admin);
  const w = $('#warn'); if (w) { w.hidden = !st.warn; if (st.warn) { const t = `<b>${esc(st.warn[0])}</b>${esc(st.warn[1])}${st.warn[2] ? '. Press a button on the HeaterMeter to restart' : ''}`; if (w.dataset.t != t) { w.dataset.t = t; w.innerHTML = t; } } }
  document.title = (st.temps[0].c != null && st.set != null ? `(${st.temps[0].c.toFixed(1)}${deg()} ${st.temps[0].n}) ` : '') + 'HeaterMeter';
  if (view == 'lofi') return lofi();
  if (view == 'config' || view == 'alarms') { st.temps.forEach((t, i) => { const e = $('#cur' + i); if (e) e.textContent = t.c == null ? 'Off' : t.c.toFixed(1) + deg(); }); return; }
  if (view != 'home') return;
  big($('#set'), st.set == null ? 'Off' : -st.set + '%', st.set > 0 ? st.set : null);
  $('#lid').textContent = st.lid ? 'Lid Open ' + timer(st.lid, true) : 'Lid Closed'; $('#lid').className = st.lid ? 'open' : '';
  $('#clock').textContent = time(st.time * 1000, true); $('#clock').className = '';
  st.temps.forEach((t, i) => {
    $('#pn' + i).textContent = t.n; const e = $('#temp' + i); big(e, 'off', t.c?.toFixed(1)); e.classList.toggle('H', t.a.r == 'H'); e.classList.toggle('L', t.a.r == 'L');
    const b = $('#bell' + i), lo = t.a.l > 0, hi = t.a.h > 0; b.hidden = !lo && !hi && !t.a.r; b.classList.toggle('ring', !!t.a.r); b.dataset.m = lo && hi ? '↕' : lo ? '↓' : '↑';
    b.title = 'Alarm: ' + [lo && t.a.l + deg() + ' low', hi && t.a.h + deg() + ' high'].filter(Boolean).join(' and '); b.setAttribute('aria-label', b.title);
    if (i) { const left = (t.a.h - t.c) / t.dph; $('#dph' + i).innerHTML = t.c != null && t.dph >= 1 ? `${t.dph.toFixed(1)}${deg()}/hr${hi && left > 0 ? `<br><nobr>${timer(left * 3600)}</nobr> <nobr>to ${t.a.h}${deg()}</nobr>` : ''}` : ''; }
  });
  $('#ramp').hidden = !st.ramp; if (st.ramp) $('#ramp').textContent = `Ramping ${st.ramp.s}${deg()} to ${st.ramp.ta}${deg()}`;
  const f = st.fan; $('#fanc').style.width = f.c + '%'; $('#fanf').style.width = (f.f ?? 0) + '%'; $('#fana').style.left = `min(${f.a}%, calc(100% - 3px))`;
  $('#fanl').textContent = `Output ${f.c}%` + (f.c != f.f || f.c != f.s ? (f.f == null ? '' : ` / Fan ${f.f}%`) + (f.s == null ? '' : ` / Servo ${f.s}%`) : '');
}
function pidPaint(o) {
  const e = $('#pidbox'); if (!e || !pidOn) return; e.hidden = false; const bar = v => { v = Math.max(-100, Math.min(100, v)); return `<i style="--l:${50 + Math.min(0, v / 2)}%;--w:${Math.abs(v / 2)}%;--c:${v > 0 ? '#30d158' : '#ff453a'}"></i>`; };
  e.innerHTML = [['P', o.p], ['I', o.i], ['D', o.d]].map(([n, v]) => `<div><b>${n}</b><span>${v.toFixed(1)}%</span>${bar(v)}</div>`).join('') + `<div><b>dT</b><span>${o.t.toFixed(2)}${deg()}</span></div>`;
}

// ---------- settings pages
const TABS = [['home', 'Home'], ['alarms', 'Alarms'], ['archive', 'Archive'], ['firmware', 'Firmware'], ['config', 'Configuration'], ['wifi', 'Wi-Fi'], ['credits', 'Credits']];
let cfg = {};
const inp = (k, o = {}) => `<input data-k="${k}" id="k-${k}" value="${esc(cfg[k])}" class="${o.n ? 'n' : ''}" ${o.n ? 'inputmode="decimal" autocomplete="off"' : ''} ${o.max ? `maxlength="${o.max}"` : ''} ${o.type ? `type="${o.type}" autocomplete="off"` : ''} aria-label="${esc(o.l || k)}">${o.u ? `<span class="u">${o.u}</span>` : ''}`;
const sel = (k, list, l, off) => `<select data-k="${k}" id="k-${k}" aria-label="${esc(l)}"${off ? ' disabled' : ''}>${opts(list, cfg[k])}</select>`;
const chk = (k, l, off) => `<input type="checkbox" role="switch" data-k="${k}" id="k-${k}" aria-label="${esc(l)}"${+cfg[k] ? ' checked' : ''}${off ? ' disabled' : ''}>`;
const row = (l, c, sub = '', id = '') => `<div class="row"${id ? ` id="${id}"` : ''}><div class="lab">${l}${sub ? `<small>${sub}</small>` : ''}</div><div class="vals">${c}</div></div>`;
const sec = (t, body, note = '') => `<h2>${t}</h2>${note ? `<p class="note">${note}</p>` : ''}<div class="list">${body}</div>`;
function bind(done) { // collects changed fields, so that only those are sent
  dirty = {};
  page.oninput = page.onchange = e => { const k = e.target.dataset.k; if (!k) return; let v = e.target.type == 'checkbox' ? +e.target.checked : e.target.value; if (String(v) === String(cfg[k])) delete dirty[k]; else dirty[k] = v; done?.(k, v, e); };
}
const NUM = { pcr: [0, 1e6], po: [-99, 99], pid: [0, 1000], fflor: [0, 100], fmin: [0, 100], fmax: [0, 100], fsmax: [0, 100], smin: [40, 260], smax: [40, 260], sceil: [1, 100], lb: [0, 100], ld: [0, 3600], lo: [0, 100], pal: [-600, 600], otl: [90, 900], otm: [5, 120], ramptr: [0, 500], rampta: [0, 500], mport: [1, 65535] };
const X10 = /^sm(in|ax)$/; // servo pulses are stored in tens of microseconds
function bad(o) { // returns the first problem in a set of changes, as [setting, message]
  for (const k in o) {
    const v = String(o[k]).trim(), n = Number(v);
    if (k == 'sp' && !/^(O|0[AR]|-\d+(\.\d+)?|\d+(\.\d+)?[CF]?)$/i.test(v)) return ['sp', 'Enter a setpoint'];
    if (/^sp[LH]\d/.test(k)) { if (v && !SP.test(v)) return [k, SPMSG]; continue; }
    const e = $('#k-' + k); if (/^(e(to|msg|sub)|s(phone|msg|other)|p(key|title|user|token|msg)|m(host|from|user|pass))/.test(k) && e && new TextEncoder().encode(o[k]).length > e.maxLength) return [k, 'This text is too long. Letters with accents and curly quotes take more space'];
    if (k == 'u' && !/^[CF]$/.test(v)) return [k, 'Units are F or C'];
    if (/^pn/.test(k) && !v) return [k, 'Enter a name'];
    if (/^pt\d/.test(k) && ![0, 1, 3].includes(n)) return [k, 'Probe types are 0, 1 and 3'];
    if (/^pc[abc]/.test(k) && (v === '' || isNaN(n))) return [k, 'Enter a number, such as 2.4723e-04'];
    const lim = !/^(pidk|lbn)/.test(k) && Object.entries(NUM).find(([p]) => k.startsWith(p))?.[1], x = X10.test(k) ? 10 : 1; if (!lim) continue;
    if (v === '' || !(n >= lim[0] && n <= lim[1])) return [k, `Enter a number from ${lim[0] * x} to ${lim[1] * x}`];
  }
  return +(o.ramp ?? cfg.ramp) && !(o.rampwatch ?? cfg.rampwatch).length ? ['ramp', 'At least one watch probe must be enabled'] : null;
}
function apply(o = dirty) {
  const no = bad(o); if (no) { $('#k-' + no[0])?.focus(); return toast(no[1]); }
  const from = view, out = {}; for (const k in o) out[k] = Object.keys(NUM).some(p => k.startsWith(p)) && !/^(pidk|sp)/.test(k) ? Number(o[k]) : o[k];
  page.inert = true; // no edits while saving, because the page is filled in again afterwards
  api.set(out).then(() => { toast('Saved'); if (view != from) return; const y = scrollY; return show().then(() => { $('#apply')?.focus({ preventScroll: true }); scrollTo(0, y); }); }).catch(oops).finally(() => page.inert = false);
}
// The original /set address: fn=min,max,... and so on. A blank item is left unchanged.
const GROUPS = { lb: ['lb', 'lbn', 'le0', 'le1', 'le2'], ld: ['lo', 'ld'], po: ['po0', 'po1', 'po2', 'po3'], al: [0, 1, 2, 3].flatMap(i => ['pall' + i, 'palh' + i]), fn: ['fmin', 'fmax', 'smin', 'smax', 'oflag', 'fsmax', 'fflor', 'sceil'] };
for (let i = 0; i < 4; i++) GROUPS['pc' + i] = ['pca', 'pcb', 'pcc', 'pcr', 'pt'].map(k => k + i);
function toUrl(d) {
  const all = { ...cfg, ...d }, o = { ...d }, has = r => Object.keys(d).some(k => r.test(k)), m = +all.lm_lid_method;
  if (has(/^oflag/)) o.oflag = +all.oflag0 | all.oflag1 << 1 | +all.oflag4 | +all.oflag5;
  for (let i = 0; i < 3; i++) if (has(RegExp(`^lei?${i}$`))) o['le' + i] = +all['le' + i] | all['lei' + i] << 7;
  if (has(/^(lo|lm_lid_method)$/)) o.lo = m == 1 ? all.lo : 0;
  if ('lm_lid_method' in d) o.lm_lidtrack_enabled = m == 2 ? 1 : 0;
  if (o.sp && !/[CF]$/.test(o.sp)) o.u = cfg.u; // Off, %, ADC and Ohm don't show °F or °C, so the link names it
  const q = ['u', 'pn0', 'pn1', 'pn2', 'pn3', 'sp', 'pidp', 'pidi', 'pidd', 'lm_lidtrack_enabled'].filter(k => k in o).map(k => k + '=' + encodeURIComponent(o[k]));
  for (const g in GROUPS) { const v = GROUPS[g].map(k => k in o ? encodeURIComponent(o[k]) : ''); if (v.some(x => x !== '')) q.push(g + '=' + v.join().replace(/,+$/, '')); }
  return q.length ? '#set?' + q.sort().join('&') : '';
}
function fromUrl(text) { // null when a setting is not known
  const o = {}, track = +cfg.lm_lid_method == 2 && !/lm_lidtrack_enabled=/.test(text); // only lm_lidtrack_enabled turns LidTrack off
  for (const part of text.trim().replace(/^.*set\?/, '').split('&')) {
    const m = part.match(/^(\w+)=(.*)$/); if (!m) return null; const k = m[1]; let v; try { v = decodeURIComponent(m[2]); } catch { v = m[2]; } // sp=40% is typed as it is
    if (k == 'lm_lidtrack_enabled') { if (+v) o.lm_lid_method = 2; else o.lm_lid_method ??= +cfg.lm_lid_method == 2 ? 0 : cfg.lm_lid_method; continue; }
    if (!GROUPS[k]) { if (!/^(u|pn[0-3]|sp|pid[pid])$/.test(k)) return null; o[k] = k != 'sp' ? v : /^o/i.test(v) ? 'O' : v.endsWith('%') ? '-' + v.replace(/[-%]/g, '') : v; continue; }
    const vals = v.split(','); if (vals.length > GROUPS[k].length) return null;
    vals.forEach((x, i) => { const n = GROUPS[k][i]; if (x === '') return;
      if (n == 'oflag') { o.oflag0 = x & 1; o.oflag1 = x >> 1 & 1; o.oflag4 = x & 16; o.oflag5 = x & 96; }
      else if (/^le\d/.test(n)) { o[n] = x & 127; o['lei' + n[2]] = x >> 7 & 1; }
      else if (n == 'lo' && track) return;
      else if (n == 'lo' && !+x) { if (o.lm_lid_method != 2) o.lm_lid_method = 0; }
      else if (n == 'lo') { o.lo = x; o.lm_lid_method = 1; }
      else o[n] = x; });
  }
  return o;
}
const saveBar = (more = '') => `<div id="save">${more}<button class="btn" id="undo">Reset to current</button><button class="btn go" id="apply">Save &amp; Apply</button></div>`;
const saveBind = () => { $('#undo').onclick = async () => { const y = scrollY; await show(); scrollTo(0, y); toast('Back to the saved settings'); }; $('#apply').onclick = () => apply(); };

const NAMES = 'These are filled in: $pn probe name, $pcurr its temperature, $al_thresh threshold, $al_prep above or below, $al_type H or L, $sp setpoint, $ip address of this page. $pn0 to $pn3 and $pcurr0 to $pcurr3 are for one probe.';
const KINDS = [['email', 'Email'], ['sms', 'SMS'], ['push', 'Push']], last = k => `<div class="row" id="r-${k}" hidden><div class="lab off">Last message</div><div class="vals off"></div></div>`;
function alerts(o) { // what happened to the last messages
  for (const [k] of KINDS) { const r = o[k], e = $('#r-' + k); if (!r?.state || !e) continue; e.hidden = false; e.lastChild.textContent = (r.state == 'retrying' ? r.text + '. Trying again' : r.text) + ', ' + new Date((st.time - o.up + r.at) * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }); }
}
async function testAlarm(i, t) {
  const on = KINDS.filter(([k]) => +cfg[k + t + i]);
  if (!on.length && !api.sample) return toast('Switch on Email, SMS or Push for this alarm first');
  await api.testAlarm(i, t); if (api.sample) return; toast('Sending');
  for (let n = 0; n < 45 && view == 'alarms'; n++) {
    await new Promise(r => setTimeout(r, 1000)); const o = await api.alerts(); alerts(o);
    if (on.every(([k]) => o[k].state != 'sending')) return toast(on.map(([k, name]) => name + ': ' + o[k].text).join('. '));
  }
}

V.alarms = () => {
  const ACT = [[0, 'Ring'], [1, 'Silence'], [2, 'Disable']];
  const line = (i, h, key) => { const t = h == 'H' ? 'High' : 'Low', k = key + i, on = cfg[k] > 0; return `<div class="al"><b>${t}</b><div class="thr"><input type="checkbox" role="switch" data-en="${k}" aria-label="${t} alarm on"${on ? ' checked' : ''}><input class="n" inputmode="decimal" data-th="${k}" id="k-${k}" value="${Math.abs(cfg[k])}" aria-label="${t} threshold"><span class="u">${deg()}</span></div>
    ${[['email', 'Email'], ['sms', 'SMS'], ['push', 'Push']].map(([p, n]) => `<label><span class="t">${n}</span>${chk(p + h + i, n)}</label>`).join('')}
    <label><span class="t">Setpoint ${deg()}</span>${inp('sp' + h + i, { n: 1, max: 4, l: 'Setpoint' })}</label><label><span class="t">Action</span>${sel('ra' + h + i, ACT, 'Action')}</label><button class="btn" data-test="${i}${h}">Test</button></div>`; };
  page.innerHTML = `<h1>Alarms</h1><p class="note">Switch an alarm on beside its threshold. It sounds on the HeaterMeter and shows on this page. It can also change the setpoint and send messages. Test sends the messages that are switched on, with the temperature now.</p>
    <div style="display:grid;gap:14px">${[0, 1, 2, 3].map(i => `<div class="card" style="overflow:hidden"><div class="head" style="--c:var(--p${i})">${esc(cfg['pn' + i])}<span id="cur${i}"></span></div>
      <div class="al cols"><span></span><span>Threshold</span><span>Email</span><span>SMS</span><span>Push</span><span title="Change Pit setpoint on alarm">Set ${deg()}</span><span>Action</span><span></span></div>${line(i, 'L', 'pall')}${line(i, 'H', 'palh')}</div>`).join('')}</div>
    ${sec('Ramp Mode', row('Ramp mode enabled', chk('ramp', 'Ramp mode enabled')) + row('Watch probes', [1, 2, 3].map(i => `<label style="display:flex;align-items:center;gap:8px">${esc(cfg['pn' + i])}<input type="checkbox" role="switch" data-watch="${i}"${cfg.rampwatch.includes(i) ? ' checked' : ''}></label>`).join(''), '', 'watch') + row('Trigger temperature', inp('ramptrigger', { n: 1, u: deg(), l: 'Trigger temperature' })) + row('Target temperature', inp('ramptarget', { n: 1, u: deg(), l: 'Target temperature' })), 'Lowers the setpoint between a food probe’s trigger and target temperatures until both the watched probe and the setpoint meet at the target temperature. If several probes are watched, their values are averaged. Manually changing the setpoint turns ramp mode off.')}
    ${sec('Email Notifications', row('Recipient name', inp('etoname', { max: 40, l: 'Recipient name' }), 'Optional') + row('To email address', inp('etoaddress', { max: 64, type: 'email', l: 'To email address' })) + row('Subject', inp('esubject', { max: 80, l: 'Subject' })) + `<div class="row"><div class="lab" style="flex-basis:100%">Message</div><textarea data-k="emsg" id="k-emsg" maxlength="512" aria-label="Message">${esc(cfg.emsg)}</textarea></div>` + last('email'), 'Needs the mail server below. ' + NAMES)}
    ${sec('SMS Notifications', row('Phone number', inp('sphone', { max: 20, type: 'tel', l: 'Phone number' })) + row('Provider', sel('sprovider', SMS, 'Provider')) + row('Other provider', inp('sother', { max: 48, l: 'Other provider' }), 'The part after the @ of the phone company’s email address', 'other') + row('Message', inp('smsg', { max: 160, l: 'Message' })) + last('sms'), 'Goes out as an email that the phone company turns into a text message, so it needs the mail server below. Phone companies are ending this. AT&amp;T has stopped, and Verizon stops by March 31, 2027. Push is the better choice.')}
    ${sec('Mail Server', row('Server', inp('mhost', { max: 64, l: 'Mail server' }), 'For example smtp.gmail.com') + row('Encryption', sel('mtls', [[1, 'STARTTLS (port 587)'], [2, 'TLS (port 465)'], [0, 'None']], 'Encryption')) + row('Port', inp('mport', { n: 1, max: 5, l: 'Port' })) + row('Username', `<input data-k="muser" id="k-muser" maxlength="64" value="${esc(cfg.muser)}" autocapitalize="off" autocorrect="off" autocomplete="off" aria-label="Username">`, cfg.mpassset ? 'Emptying this also forgets the password' : '') + row('Password', `<input type="password" data-k="mpass" id="k-mpass" maxlength="128" autocomplete="new-password" aria-label="Mail password" placeholder="${cfg.mpassset ? 'Saved' : ''}">`, 'Gmail, Yahoo and iCloud need an app password from your account’s security page') + row('From address', inp('mfrom', { max: 64, type: 'email', l: 'From address' }), 'Empty uses the username'), 'Sends the email and SMS messages. Use your own mail account.')}
    ${sec('Push Notifications', row('Push provider', sel('pprovider', [['pushbullet', 'Pushbullet'], ['pushover', 'Pushover']], 'Push provider')) + `<div data-p="pushbullet">${row('Access token', inp('pkey', { max: 64, type: 'password', l: 'Access token' }))}${row('Message title', inp('ptitle', { max: 80, l: 'Message title' }))}</div><div data-p="pushover">${row('User key', inp('puser', { max: 40, l: 'User key' }))}${row('Application API token/key', inp('ptoken', { max: 40, type: 'password', l: 'Application token' }))}${row('Alert sound', sel('psound', SOUNDS, 'Alert sound'))}</div>` + row('Message body', inp('pmsg', { max: 200, l: 'Message body' })) + last('push'), 'Needs an account and the app on your phone. Pushbullet is free. Pushover is a one-time purchase after a trial.')}${saveBar()}`;
  const sync = () => { const v = k => dirty[k] ?? cfg[k]; $('#other').hidden = v('sprovider') != 'other'; $$('[data-p]').forEach(e => e.hidden = e.dataset.p != v('pprovider')); $('#watch').hidden = !+v('ramp'); };
  bind((k, v) => { if (k == 'mtls') { const p = $('#k-mport'); if (['587', '465', '25'].includes(p.value)) { p.value = [25, 587, 465][v]; if (+p.value == cfg.mport) delete dirty.mport; else dirty.mport = +p.value; } } if (k == 'muser' && !$('#k-mpass').value) { if (v || !cfg.mpassset) delete dirty.mpass; else dirty.mpass = ''; } sync(); });
  const th = k => { const v = $(`[data-th=${k}]`).value.trim(), n = v === '' || isNaN(v) ? v : ($(`[data-en=${k}]`).checked ? 1 : -1) * Math.abs(v); if (n === cfg[k]) delete dirty[k]; else dirty[k] = n; };
  $$('[data-en]').forEach(e => e.addEventListener('change', () => { const n = $(`[data-th=${e.dataset.en}]`); if (e.checked && !(Math.abs(n.value) > 0)) { e.checked = false; n.focus(); toast('Enter a threshold above 0 first'); } th(e.dataset.en); })); $$('[data-th]').forEach(e => e.addEventListener('input', () => { $(`[data-en=${e.dataset.th}]`).checked = e.value > 0; th(e.dataset.th); })); // as on the original page, typing a threshold turns its alarm on
  $$('[data-watch]').forEach(e => e.addEventListener('change', () => dirty.rampwatch = $$('[data-watch]').filter(x => x.checked).map(x => +x.dataset.watch)));
  $$('[data-test]').forEach(b => b.onclick = () => Object.keys(dirty).length ? toast('Save & Apply before testing') : testAlarm(+b.dataset.test[0], b.dataset.test[1]).catch(oops));
  sync(); saveBind(); api.alerts().then(alerts).catch(() => {});
};

V.config = () => {
  const o = cfg.sp, u = o == 'O' ? 'O' : o[0] == '-' ? '%' : o.slice(-1), num = o == 'O' ? '' : o.replace(/[^\d.]/g, '');
  const pre = i => { const x = COEFFS.findIndex(c => c.k.every((v, n) => Math.abs(v - cfg['pc' + 'abc'[n] + i]) / v < 1e-6)); return x < 0 ? 'x' : x; };
  const probe = i => `<div class="card" style="overflow:hidden"><div class="head" style="--c:var(--p${i})">Probe ${i}<span id="cur${i}"></span></div><div class="list" style="border-radius:0">
    ${row('Name', inp('pn' + i, { max: 12, l: 'Name' }))}${row('Type', sel('pt' + i, [[0, 'Disabled'], [1, 'Thermistor'], [2, 'RF12 Wireless', 1], [3, 'Thermocouple', i > 0]], 'Type'))}
    <div data-show="${i}:1">${row('Preset', `<select id="pre${i}" data-pre="${i}" aria-label="Preset">${opts([...COEFFS.map((c, n) => [n, c.n]), ['x', 'Custom']], pre(i))}</select>`, `<span id="pred${i}"></span> <a href="https://github.com/CapnBry/HeaterMeter/wiki/HeaterMeter-Probes">More presets</a>`)}</div>
    <div data-show="${i}:c">${['a', 'b', 'c'].map(c => row(c.toUpperCase(), inp('pc' + c + i, { l: 'Coefficient ' + c.toUpperCase() }))).join('')}</div>
    <div data-show="${i}:1">${row('Resist', inp('pcr' + i, { n: 1, max: 6, l: 'Resistor' }))}</div><div data-show="${i}:13">${row('Offset', inp('po' + i, { n: 1, max: 4, l: 'Offset', u: deg() }))}</div></div></div>`;
  page.innerHTML = `<h1>Configuration</h1><p class="note">Adjust the settings of the HeaterMeter. You can store a configuration by bookmarking the full configuration link at the end. The link leaves out the API key. <a href="https://github.com/CapnBry/HeaterMeter/wiki/Configuration-WebUI-Documentation">Help</a></p>
    <h2>Probe Setup</h2><div class="quad">${[0, 1, 2, 3].map(probe).join('')}</div>
    ${sec('PID Output Parameters', row('Proportional', inp('pidp', { n: 1, l: 'Proportional' })) + row('Integral', inp('pidi', { n: 1, l: 'Integral' })) + row('Derivative', inp('pidd', { n: 1, l: 'Derivative' })))}<div style="height:12px"></div>
    <div class="list">${row('Fan output', sel('oflag4', [[0, 'Pulse'], [16, 'Voltage']], 'Fan output')) + row('Fan on above', inp('fflor', { n: 1, u: '%', l: 'Fan on above' })) + row('Fan min', inp('fmin', { n: 1, u: '%', l: 'Fan min' })) + row('Fan max', inp('fmax', { n: 1, u: '%', l: 'Fan max' })) + row('Fan startup max', inp('fsmax', { n: 1, u: '%', l: 'Fan startup max' })) + row('Invert fan output', chk('oflag0', 'Invert fan output'), 'Decrease fan as output increases')}</div><div style="height:12px"></div>
    <div class="list">${row('Servo closed', `<input class="n" inputmode="numeric" data-x10="smin" id="k-smin" value="${cfg.smin * 10}" aria-label="Servo closed"><span class="u">µs</span>`, 'Pulse duration') + row('Servo open', `<input class="n" inputmode="numeric" data-x10="smax" id="k-smax" value="${cfg.smax * 10}" aria-label="Servo open"><span class="u">µs</span>`, 'Pulse duration') + row('Servo fully open at', inp('sceil', { n: 1, u: '%', l: 'Servo fully open at' })) + row('Invert servo output', chk('oflag1', 'Invert servo output'), 'Close servo as output increases') + row('A/C input line noise filter', sel('oflag5', [[0, 'Off'], [32, '50Hz'], [64, '60Hz']], 'Line noise filter'))}</div>
    ${sec('LCD / LED Display', row('Backlight', inp('lb', { n: 1, u: '%', l: 'Backlight' })) + row('Home screen', sel('lbn', [[255, '2-line Home'], [254, '4-line Home'], ...[0, 1, 2, 3].map(i => [i, 'Large Home: Probe ' + i])], 'Home screen')) + [0, 1, 2].map(i => row(`<span class="off">LED ${i + 1}</span>`, `<label class="off" style="display:flex;align-items:center;gap:8px">Invert ${chk('lei' + i, 'Invert LED ' + (i + 1), 1)}</label>` + sel('le' + i, LED_USES, 'LED ' + (i + 1), 1), 'Not fitted on the ESP32 board')).join(''))}
    ${sec('Lid Open Detection', row('Method', sel('lm_lid_method', [[0, 'None'], [1, 'Threshold'], [2, 'LidTrack']], 'Method')) + row('Maximum', inp('ld', { n: 1, max: 4, u: 'sec', l: 'Maximum seconds' }), 'Or until the temperature returns to normal<span id="lt"> LidTrack works best with a longer time, such as 600 seconds.</span>') + row('Activate at', inp('lo', { n: 1, max: 3, u: '% below setpoint', l: 'Percent below setpoint' }), '', 'lorow'))}
    ${sec('Pit Target Temperature', row('Setpoint', `<input class="n" inputmode="decimal" maxlength="4" id="spv" value="${num}" aria-label="Setpoint"><select id="spu" aria-label="Units">${opts([['A', 'ADC'], ['C', 'C'], ['F', 'F'], ['O', 'Off'], ['R', 'Ohm'], ['%', '%']], u)}</select>`, 'Changing between °F and °C converts this, the alarms, offsets and ramp temperatures. It does not scale the PID parameters, which should be adjusted manually.'))}
    ${sec('Safety', row('Highest pit temperature', inp('otl', { n: 1, max: 3, u: deg(), l: 'Highest pit temperature' }), 'The blower stops above this. Each probe type keeps its own') + row('Stop if the pit isn’t heating', inp('otm', { n: 1, max: 3, u: 'min', l: 'Minutes at full output' }), 'After this long at full output') + row('Thermocouple zero', '<button class="btn" id="tz">Set zero</button>', 'Once per board. First push a short bare copper wire into both holes of the thermocouple socket and wait 5 seconds'))}
    ${sec('HeaterMeter Information', row('API key', `<input type="password" autocomplete="off" data-k="apikey" maxlength="32" id="k-apikey" value="${esc(cfg.apikey)}" aria-label="API key"><button class="btn" id="eye">Show</button><button class="btn" id="newkey">New</button><button class="btn" id="qrb">View as QR Code</button>`) + row('Password', '<input type="password" autocomplete="new-password" maxlength="64" id="newpw" aria-label="New password" placeholder="New password"><button class="btn" id="pwb">' + (st?.pw ? 'Change</button><button class="btn" id="pwx">Remove</button>' : 'Set</button>'), st?.pw ? 'At least 8 characters. Everyone has to log in again' : 'None yet, so anyone on your network can change the settings. At least 8 characters') + row('Version', `<span class="off">${esc(st?.ver || 'Preview')}</span>`))}
    <h2>Update URL</h2><div class="card url" id="upd"></div><h2>Full configuration URL</h2><div class="card url" id="fullurl"></div>
    ${sec('Raw set command', row('<input id="raw" placeholder="lb=50" aria-label="Raw set command" style="width:100%" autocapitalize="off" autocorrect="off">', '<button class="btn" id="rawb">Set</button>'), 'Send a setting directly to the HeaterMeter. For example, enter lb=50 to set the screen backlight to 50%.')}
    ${saveBar('<button class="btn bad" id="reboot">Reboot</button>')}`;
  const v = k => dirty[k] ?? cfg[k];
  const sync = () => {
    for (let i = 0; i < 4; i++) { const t = +v('pt' + i), x = $('#pre' + i).value; $$(`[data-show^="${i}:"]`).forEach(e => { const w = e.dataset.show.slice(2); e.hidden = w == 'c' ? t != 1 || x != 'x' : !w.includes(t); }); $('#pred' + i).textContent = x == 'x' ? '' : COEFFS[x].d; }
    const m = +v('lm_lid_method'); $('#lorow').hidden = m != 1; $('#lt').hidden = m != 2; const U = $('#spu').value; $('#spv').hidden = 'OAR'.includes(U);
    const u = toUrl(dirty); if ($('#upd').textContent != (u || 'none')) $('#upd').innerHTML = u ? `<a href="${esc(u)}">${esc(u)}</a>` : 'none';
  };
  bind(sync);
  $$('[data-pre]').forEach(e => e.onchange = () => { const i = e.dataset.pre; if (e.value != 'x') COEFFS[e.value].k.forEach((c, n) => { const k = 'pc' + 'abc'[n] + i; $('#k-' + k).value = c; if (cfg[k] == c) delete dirty[k]; else dirty[k] = c; }); sync(); });
  $$('[data-x10]').forEach(e => e.oninput = () => { const k = e.dataset.x10, v = e.value.trim(), n = v === '' || isNaN(v) ? v : Math.round(v / 10); if (n === cfg[k]) delete dirty[k]; else dirty[k] = n; sync(); });
  let typed = false; const sp = () => { const U = $('#spu').value, n = $('#spv').value.trim(), x = U == 'O' ? 'O' : 'AR'.includes(U) ? '0' + U : U == '%' ? '-' + (n || 0) : n + U; delete dirty.u; delete dirty.sp;
    if (!typed && /[CF]/.test(U) && /[CF]$/.test(cfg.sp)) { if (U != cfg.u) dirty.u = U; } else if (x != cfg.sp) dirty.sp = x; sync(); }; // for new units alone, the controller converts
  let was = cfg.u, heat = /[CF]/.test(u); // the last of °F and °C chosen, and whether the number is a temperature
  $('#spv').oninput = () => { typed = true; heat = /[CF]/.test($('#spu').value); sp(); };
  $('#spu').onchange = () => { const U = $('#spu').value, to = U == 'C' ? (n, z) => (n - z) / 1.8 : (n, z) => n * 1.8 + z;
    if (/[CF]/.test(U) && U != was) {
      const n = $('#spv'); if (heat && n.value.trim() !== '' && !isNaN(n.value)) n.value = Math.round(to(+n.value, 32));
      for (const k of ['po0', 'po1', 'po2', 'po3']) if (k in dirty && !isNaN(dirty[k])) dirty[k] = $('#k-' + k).value = +to(+dirty[k], 0).toFixed(1); // the controller converts the saved ones
      was = U;
    } sp(); };
  $('#eye').onclick = e => { const k = $('#k-apikey'), h = k.type == 'password'; k.type = h ? 'text' : 'password'; e.target.textContent = h ? 'Hide' : 'Show'; };
  $('#newkey').onclick = () => { const k = $('#k-apikey'); k.value = [...crypto.getRandomValues(new Uint8Array(16))].map(b => b.toString(16).padStart(2, '0')).join(''); dirty.apikey = k.value; toast('New key. Save & Apply to use it'); };
  $('#qrb').onclick = () => { ask('HeaterMeter API key', 'Scan this with an app that asks for the key.', [['Done']], `<div id="qr"></div><p style="overflow-wrap:anywhere">${esc($('#k-apikey').value)}</p>`); new QRCode($('#qr'), { text: $('#k-apikey').value, width: 180, height: 180 }); };
  $('#rawb').onclick = () => { const o = fromUrl($('#raw').value); if (!o || !Object.keys(o).length) return toast('Enter a setting such as lb=50'); if (Object.keys(dirty).length) return toast('Save or reset your other changes first'); apply(o); };
  $('#reboot').onclick = () => ask('Reboot HeaterMeter?', 'The blower stops until it has started again.', [['Cancel'], ['Reboot', () => api.sample ? toast('Preview only: nothing to reboot') : api.reboot().then(() => toast('Restarting. This takes about 15 seconds')).catch(oops), 1]]);
  $('#pwb').onclick = () => { const p = $('#newpw').value; if (p.length < 8) return toast('The password needs 8 to 64 characters'); if (api.sample) return toast('Preview only: there is no password'); api.password(p).then(() => { toast('Password set'); show(); }).catch(oops); };
  if ($('#pwx')) $('#pwx').onclick = () => ask('Remove the password?', 'Anyone on your network can then change the settings and the firmware.', [['Cancel'], ['Remove', () => api.password('').then(() => { toast('Password removed'); show(); }).catch(oops), 1]]);
  $('#tz').onclick = () => api.sample ? toast('Preview only: no thermocouple is connected') : api.set({ tz: 1 }).then(() => toast(st.tzf ? 'That didn’t work. Is the wire in both holes of the socket?' : 'Zero stored. Take the wire out')).catch(oops);
  const f = toUrl(cfg); $('#fullurl').innerHTML = `<a href="${esc(f)}">${esc(f)}</a>`;
  $('#upd').onclick = e => { e.preventDefault(); if (e.target.href) apply(); }; $('#fullurl').onclick = e => { e.preventDefault(); if (e.target.href) toast(api.sample ? 'On the real controller, this link restores these settings' : 'Bookmark or copy this link. Opening it later restores these settings'); };
  sync(); saveBind();
};

V.archive = () => {
  const d = new Date(), today = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`, list = files;
  page.innerHTML = `<h1>Archive</h1>${sec('Stash (archive) database', row('Filename', `<input id="stash" value="${today}" aria-label="Filename"><button class="btn go" id="stashb">Stash</button>`), 'The temperature log stores at most 24 hours of data. To keep a log for later review, "stash" it to storage. This copies the current log at that point.')}
    <h2>Stored on the controller</h2><div class="list">${list.map((f, i) => `<div class="row"><div class="lab"><small>${esc(new Date(f.time).toLocaleString([], { dateStyle: 'long', timeStyle: 'short' }))}</small>${esc(f.name)}<small>${esc(f.desc)} · ${esc(f.size)}</small></div><div class="btns"><button class="btn" data-a="view" data-i="${i}">View</button><button class="btn" data-a="csv" data-i="${i}">CSV</button><button class="btn" data-a="ren" data-i="${i}">Rename</button>${f.time > Date.now() - 864e5 ? `<button class="btn" data-a="act" data-i="${i}">Activate as current</button>` : ''}<button class="btn bad" data-a="del" data-i="${i}">Delete</button></div></div>`).join('') || '<div class="row off">Nothing stashed yet</div>'}</div>
    ${list.length ? '<p class="note"><button class="btn" id="all">Download all</button></p>' : ''}
    ${sec('Reset current database', row('Clear all data in the current log and start a new one', '<button class="btn bad" id="wipe">Reset Database</button>'))}`;
  const again = t => () => { toast(t); if (view == 'archive') return show(); };
  const get = (f, then) => api.archive(f).then(then).catch(oops), tidy = s => s.replace(/[\\/:*?"<>|]/g, '-');
  $('#stashb').onclick = () => { const n = $('#stash').value.trim(); if (!n) return toast('Enter a filename'); if (list.some(f => f.name == n)) return toast('That name is already used'); api.stash(n).then(again('Stashed ' + n)).catch(oops); };
  $$('[data-a]').forEach(b => b.onclick = () => { const f = list[b.dataset.i], a = b.dataset.a;
    if (a == 'csv') api.sample ? save() : get(f, o => save(tidy(f.name) + '.csv', csv(o.rows, o.names)));
    if (a == 'view') api.sample ? toast('Archived graphs open on the real controller, not in this preview') : get(f, o => { if (view == 'archive') viewLog(f, o); });
    if (a == 'act') ask('Activate as current?', `The current log is replaced with ${f.name}.`, [['Cancel'], ['Activate', () => api.sample ? toast('Preview only: the current log was kept') : api.activate(f).then(() => toast('Activated')).catch(oops)]]);
    if (a == 'del') ask('Delete ' + f.name + '?', 'This can’t be undone.', [['Cancel'], ['Delete', () => api.remove(f).then(again('Deleted')).catch(oops), 1]]);
    if (a == 'ren') ask('Rename', '', [['Cancel'], ['Rename', d => { const n = d.querySelector('input').value.trim(); if (!n || n == f.name) return; list.some(x => x.name == n) ? toast('That name is already used') : api.rename(f, n).then(again('Renamed')).catch(oops); }]], `<div class="body"><input aria-label="New name" value="${esc(f.name)}" required autofocus></div>`); });
  if ($('#all')) $('#all').onclick = async () => { if (api.sample) return save(); try { const out = []; for (const f of list) { const o = await api.archive(f); out.push([tidy(f.name) + '.csv', csv(o.rows, o.names), f.time]); } save('archives.tar', tar(out)); } catch (e) { oops(e); } };
  $('#wipe').onclick = () => ask('Reset database?', 'All data in the current log is cleared.', [['Cancel'], ['Reset', () => api.resetHistory().then(() => { range = null; toast('Started a new log'); }).catch(oops), 1]]);
};

function viewLog(f, o) {
  page.innerHTML = `<h1>${esc(f.name)}</h1><p class="note">${esc(f.desc)}</p><section id="graphs" class="card" aria-label="Temperature graph"><canvas id="graph" role="img" aria-label="Temperatures over time"></canvas></section><p class="note"><button class="btn" id="back">Back</button></p>`;
  const r = o.rows, go = () => $('#back') && r.length && plot($('#graph'), r[0][0], Math.max(r[0][0] + 60, r[r.length - 1][0]), true, r);
  $('#back').onclick = show; new ResizeObserver(go).observe($('#graph')); go();
}
function tar(files) { // an uncompressed archive: a 512 byte header, then the file, for each
  const parts = [], enc = new TextEncoder();
  for (const [name, text, time] of files) {
    const h = new Uint8Array(512), data = enc.encode(text), put = (at, s) => h.set(enc.encode(s), at), oct = (n, w) => Math.floor(n).toString(8).padStart(w, '0');
    let short = name; while (enc.encode(short).length > 99) short = short.slice(1);
    put(0, short); put(100, '0000644'); put(108, '0000000'); put(116, '0000000'); put(124, oct(data.length, 11)); put(136, oct(time / 1000, 11)); put(148, '        '); put(156, '0'); put(257, 'ustar'); put(263, '00');
    put(148, oct(h.reduce((a, b) => a + b, 0), 6) + '\0 '); parts.push(h, data, new Uint8Array((512 - data.length % 512) % 512));
  }
  return new Blob([...parts, new Uint8Array(1024)]);
}

V.firmware = () => {
  page.innerHTML = `<h1>Firmware</h1><p class="note">Upgrade the HeaterMeter firmware. Updates are refused while a cook is running.</p>
    <div class="list">${row('Source of the firmware file', `<select id="src" aria-label="Source">${opts([[0, 'Local machine'], [1, 'Online repository (not available yet)', !api.sample], [2, 'Bundled firmware (not available yet)', !api.sample]], 0)}</select>`)}</div><div id="srcbox"></div>`;
  const go = () => { if (st.set != null) return toast('A cook is running. Turn the setpoint Off first'); if (api.sample) return toast('Preview only: nothing to update');
    const f = $('#srcbox input').files[0]; if (!f) return toast('Choose a file first'); page.inert = true; updating = true; toast('Uploading. Keep this page open');
    api.update(f).then(() => toast('Updated. The HeaterMeter is restarting')).catch(oops).finally(() => { page.inert = false; updating = false; }); };
  const fill = () => { const v = +$('#src').value; $('#srcbox').innerHTML = v == 0 ? sec('Upload Firmware', row('<input type="file" accept=".bin" aria-label="Firmware file" style="max-width:100%">', '<button class="btn go" data-go>Upload and flash</button>', 'BIN file from your local machine')) : sec(v == 1 ? 'Remote Firmwares' : 'Bundled Firmwares', api.firmware().map(f => row(esc(f.name), '<button class="btn go" data-go>Flash</button>', `${esc(f.size)} · ${esc(f.date)}`)).join('')); $$('[data-go]').forEach(b => b.onclick = go); };
  $('#src').onchange = fill; fill();
};

V.wifi = () => {
  page.innerHTML = `<h1>Wi-Fi</h1><p class="note">Click the name of your network and enter its password if required. If it isn’t found by the scan, type its name.</p>
    ${st?.wifi ? `<div class="list">${row(st.wifi.ip ? 'Connected' : 'Not connected', `<b>${esc(st.wifi.ssid || 'No network')}</b>`, st.wifi.ip ? `Address: ${esc(st.wifi.ip)} or heatermeter.local` : '')}</div>` : ''}
    <h2>Networks</h2><div class="list" id="nets"><div class="row off">Scanning…</div></div><p class="note"><button class="btn" id="scan">Repeat scan</button></p>
    <h2 id="mt">Join Network</h2><div class="list">${row('Wireless mode', `<select id="mode" aria-label="Wireless mode">${opts([['sta', 'Client (join a network)'], ['ap', 'Access Point (create one)']], 'sta')}</select>`)}${row('Network name (SSID)', '<input id="ssid" maxlength="32" autocapitalize="off" autocorrect="off" aria-label="Network name">')}${row('Band', `<select id="band" aria-label="Band">${opts([[2, '2.4 GHz'], [5, '5 GHz', 1]], 2)}</select>`, 'The ESP32 has no 5 GHz')}${row('Channel', '<input class="n" id="chan" inputmode="numeric" value="6" aria-label="Channel">', '', 'chanrow')}${row('Security', `<select id="secu" aria-label="Security">${opts([['psk2', 'WPA2'], ['psk', 'WPA'], ['wep', 'WEP'], ['none', 'Open']], 'psk2')}</select>`)}${row('Passphrase', '<input type="password" id="pass" autocomplete="off" aria-label="Passphrase"><button class="btn" id="peek">Show</button>', '', 'passrow')}</div>
    <div id="save" class="still"><button class="btn go" id="join">Join Network</button></div>`;
  const mode = () => { const ap = $('#mode').value == 'ap'; $('#mt').textContent = $('#join').textContent = ap ? 'Create Network' : 'Join Network'; $('#chanrow').hidden = !ap; $('#passrow').hidden = $('#secu').value == 'none'; };
  const scan = () => { $('#nets').innerHTML = '<div class="row off">Scanning…</div>'; api.networks().then(l => { if (view != 'wifi') return; $('#nets').innerHTML = l.sort((a, b) => b.q - a.q).map((n, i) => `<button class="row net" data-n="${i}"><span class="lab"><span class="sig" title="${n.q}%">${[0, 1, 2, 3].map(x => `<i style="height:${6 + x * 4}px"${n.q > x * 25 + 5 ? ' class="y"' : ''}></i>`).join('')}</span>${esc(n.ssid)}<small>${esc(n.sec)} · Channel ${n.ch} · ${n.q}% (${n.db} dB)<br>${esc(n.bssid)}</small></span></button>`).join(''); $$('[data-n]').forEach(b => b.onclick = () => { const n = l[b.dataset.n]; $('#mode').value = 'sta'; $('#ssid').value = n.ssid; $('#secu').value = ({ Open: 'none', WEP: 'wep', WPA: 'psk' })[n.sec] || 'psk2'; mode(); $(n.sec == 'Open' ? '#join' : '#pass').focus(); }); }).catch(() => { if (view == 'wifi') $('#nets').innerHTML = '<div class="row off">The scan failed. Try again</div>'; }); };
  $('#mode').onchange = $('#secu').onchange = mode; $('#scan').onclick = scan; $('#peek').onclick = e => { const p = $('#pass'), h = p.type == 'password'; p.type = h ? 'text' : 'password'; e.target.textContent = h ? 'Hide' : 'Show'; };
  $('#join').onclick = () => { const s = $('#secu').value, n = $('#pass').value.length; if (!$('#ssid').value.trim()) return toast('Enter a network name'); if (s == 'wep' && ![5, 10, 13, 26].includes(n)) return toast('A WEP key has 5, 10, 13 or 26 characters'); if (/psk/.test(s) && (n < 8 || n > 63)) return toast('The passphrase needs 8 to 63 characters'); if (api.sample) return toast('Preview only: no network was changed'); const ap = $('#mode').value == 'ap', name = $('#ssid').value.trim(); if (ap && s == 'wep') return toast('Choose WPA2 to create a network');
    ask(ap ? 'Create this network?' : 'Join this network?', `This page stops working until your device is on ${name} too. Then open http://heatermeter.local. If the HeaterMeter can’t join, it goes back to its old network.`, [['Cancel'], [ap ? 'Create' : 'Join', () => api.join({ mode: ap ? 2 : 1, ssid: name, pass: $('#pass').value, sec: { none: 0, wep: 1, psk: 2, psk2: 3 }[s], ch: $('#chan').value }).then(() => toast('Switching networks')).catch(oops)]]); };
  mode(); scan();
};

V.credits = () => { const li = (t, s) => row(t, '', s);
  page.innerHTML = `<h1>Credits</h1>${sec('Original HeaterMeter', li('Bryan Mayland', 'HeaterMeter and LinkMeter, whose layout and settings this page follows. MIT License. <a href="https://github.com/CapnBry/HeaterMeter">github.com/CapnBry/HeaterMeter</a>'))}${sec('Hardware', li('Kevin Akers', 'HeaterMeter v4.3 Base Board layout and routing') + li('Jason Cheng', 'ESP32 version'))}${sec('Software', li('Sangmin, Shim (davidshimjs)', '<a href="https://davidshimjs.github.io/qrcodejs/">qrcode.js</a> QR code generator. MIT License') + li('Original LinkMeter', 'It also used AVRDUDE, JeeLabs RFM12, ShiftRegLCD, LuCI, OpenWrt, lmfit, lualmfit, lssdp and the Silk icons. None of them are used in this page.'))}`; };

V.lofi = () => {
  page.innerHTML = `<div id="lofi"><div class="row" style="padding:0 4px"><b>HeaterMeter</b><span class="off" id="lt0"></span></div><div class="list">${[0, 1, 2, 3].map(i => row(`<span id="ln${i}"></span>`, `<b id="lv${i}"></b>`)).join('')}${row('Output', '<b id="lout"></b>')}<form id="lf">${row('Setpoint', `<input class="n" id="lset" autocomplete="off" aria-label="Setpoint"><span class="u" id="lu"></span><button class="btn">Set</button>`)}</form><div class="row"><div class="lab">Lid</div><span id="llid"></span></div></div><p class="note"><a href="#home">Full Home</a></p></div>`;
  $('#lf').onsubmit = e => { e.preventDefault(); const v = $('#lset').value.trim(); const no = spBad(v); if (no) return toast(no); guard(() => api.set({ sp: v }).then(() => { typed = false; lofi(); toast('Setpoint changed'); }).catch(oops)); };
  let typed = false; $('#lset').oninput = () => typed = true; lofi = () => { if (!st) return; const w = (id, x) => $(id).textContent = x;
    w('#lu', deg()); w('#lt0', time(st.time * 1000, true)); st.temps.forEach((t, i) => { w('#ln' + i, t.n); w('#lv' + i, t.c == null ? 'Off' : t.c.toFixed(1) + deg()); }); w('#lout', st.fan.c + '%'); w('#llid', st.lid ? 'open' : 'closed'); if (!typed) $('#lset').value = st.set == null ? 'Off' : st.set <= 0 ? -st.set + '%' : st.set; };
};
let lofi = () => {};

V.login = then => st?.pw === false ? ask('Open the HeaterMeter’s own address', 'It has no password, so it only takes changes at http://heatermeter.local or the address on its screen.', [['Close', () => view != 'home' && (location.hash = 'home')]]) : ask('Log in', 'Changing settings needs the controller’s password.' + (api.sample ? ' In this preview any password works.' : ''), [['Cancel', () => view != 'home' && (location.hash = 'home')], ['Log in', d => api.login(d.querySelector('input').value).then(() => { admin = true; typeof then == 'function' ? then() : show(); paint(); }).catch(e => { toast(e.status ? e.message : 'The HeaterMeter did not answer'); V.login(then); })]], '<div class="body"><input type="password" autocomplete="off" autocapitalize="off" aria-label="Password" placeholder="Password" required autofocus></div>');

// ---------- pages
let restore = ''; // a full configuration link that was opened
async function show() {
  const n = ++showing;
  let h = location.hash.slice(1); if (h.startsWith('set?')) { restore = h; h = 'config'; history.replaceState(null, '', '#config'); }
  if (h == 'login') { history.replaceState(null, '', '#home'); view = 'home'; V.home(); return V.login(); }
  if (!V[h]) h = 'home'; if (view != h) scrollTo(0, 0); view = h; page.oninput = page.onchange = null; dirty = {};
  const settings = TABS.some(t => t[0] == h) && h != 'home'; $('#tabs').hidden = !settings;
  if (settings) { $('#tabs div').innerHTML = TABS.map(([k, n]) => `<a href="#${k}"${k == h ? ' aria-current="page"' : ''}>${n}</a>`).join('') + (st?.pw === false ? '' : '<a href="#home" id="logout">Logout</a>'); if ($('#logout')) $('#logout').onclick = () => { admin = false; api.logout().catch(oops); }; const c = $('#tabs [aria-current]'); c.parentNode.scrollLeft = c.offsetLeft - 60;
    if (!admin) { page.innerHTML = ''; return V.login(); }
    try { const c = await Promise.all([api.config(), h == 'archive' ? api.archives() : []]); if (n != showing) return; [cfg, files] = c; } catch (e) { if (n == showing) { page.innerHTML = '<p class="note">The settings could not be loaded. <a href="">Try again</a></p>'; oops(e); } return; } }
  V[h](); paint();
  if (restore && h == 'config') { const o = fromUrl(restore); restore = ''; if (!o || !Object.keys(o).length) return toast('That link isn’t understood'); ask('Restore settings?', 'The link’s settings replace the current ones.', [['Cancel'], ['Restore', () => apply(o)]]); }
}
addEventListener('hashchange', show);
addEventListener('keydown', e => { if (e.key.toLowerCase() == 'p' && view == 'home' && !e.metaKey && !e.ctrlKey && !/INPUT|SELECT|TEXTAREA/.test(e.target.tagName) && !$('dialog[open]')) $('#fan').click(); });
matchMedia('(prefers-color-scheme:dark)').addEventListener('change', draw); const themed = new MutationObserver(draw); themed.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
api.listen({
  status(o) { if ('admin' in o) admin = o.admin; if (st && (st.u != o.u || st.log != o.log) && view == 'home') setTimeout(load); // log: the graph from before a restart is back
    st = o; if (lastSeen && Date.now() - lastSeen > 15000) { load(); $('#toast').hidden = true; } lastSeen = Date.now(); if (view == 'home' && hist.length && o.time - hist[hist.length - 1][0] >= 10) { const f = o.fan; hist.push([o.time, o.set, ...o.temps.map(t => t.c), o.lid ? -o.lid : f.c, f.f, f.s]); while (hist.length && hist[0][0] < o.time - 86400) hist.shift(); draw(); } paint(); },
  pid: pidPaint,
  alarm(o) { const d = $('#alarm'); if (!o.atype) { if (d.open) d.close('x'); return; } ask(o.pn, `Alarm (${o.atype == 'H' ? 'high' : 'low'}) triggered at ${o.c}${deg()}. The threshold is ${o.t}${deg()}.`, [['Close'], ['Silence', () => send({ silence: 1 })]], '', d); },
  peaks(o) { peaks = o; },
});
let lost = false, updating = false; setInterval(() => { if (updating) return lastSeen = Date.now(); const was = lost; lost = Date.now() - lastSeen > 15000; if (!lost) return; if (view == 'home') $('#clock').className = 'lost'; if (!was) toast('No connection to the HeaterMeter. Trying again'); }, 3000);
api.ready.then(show);
}
