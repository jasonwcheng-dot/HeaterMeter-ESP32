// Talks to the real controller. Has the same functions as sim.js, which the preview uses.
// The controller counts seconds since power-up, so the times here come from this device's clock.
var api = (() => {
  let on = {}, pid = false, rows = [], offset = null, up = 0, ringing = '', timer, last = null, updated = false;
  // Shown but not available yet
  const later = { etoname: '', etoaddress: '', esubject: '', emsg: '', sphone: '', sprovider: 'vtext.com', sother: '', smsg: '', pprovider: 'pushover', pkey: '', ptitle: '', puser: '', ptoken: '', psound: 'pushover', pmsg: '' };
  const emit = (k, v) => on[k] && on[k](v), epoch = t => t + offset, query = o => Object.entries(o).map(([k, v]) => k + '=' + encodeURIComponent(v)).join('&');
  async function call(path, body, ms = 10000) {
    const r = await fetch(path, { signal: ms ? AbortSignal.timeout(ms) : undefined, ...(body !== undefined && { method: 'POST', body, headers: { 'X-HeaterMeter': '1', 'Content-Type': 'application/x-www-form-urlencoded' } }) });
    if (!r.ok) throw Object.assign(Error(await r.text()), { status: r.status });
    return r;
  }
  function clock(t) { // an answer that took longer arrives later, so the smallest difference is the best
    const d = Date.now() / 1000 - t;
    if (t < up) { rows = []; offset = null; if (updated) location.reload(); } // it has restarted
    up = t; offset = offset == null || d < offset || d > offset + 5 ? d : offset;
  }
  async function poll() {
    clearTimeout(timer);
    try {
      const o = await (await call('/status' + (pid ? '?pid=1' : ''), undefined, 5000)).json();
      clock(o.up); o.time = epoch(o.up); last = o;
      const i = o.temps.findIndex(t => t.a.r), t = o.temps[i], now = t ? i + t.a.r : '';
      emit('status', o); emit('peaks', findPeaks(rows)); if (pid && o.pid) emit('pid', o.pid);
      if (now != ringing) { ringing = now; emit('alarm', t ? { atype: t.a.r, pn: t.n, c: t.c, t: Math.abs(t.a.r == 'H' ? t.a.h : t.a.l) } : {}); }
    } finally { clearTimeout(timer); timer = setTimeout(() => poll().catch(() => {}), 2000); }
  }
  const act = (o, ms) => call('/archive', query({ now: Math.floor(Date.now() / 1000), ...o }), ms);
  const first = () => poll().catch(() => new Promise(r => setTimeout(r, 2000)).then(first));
  let begin; const ready = new Promise(r => begin = r);
  addEventListener('visibilitychange', () => { if (!document.hidden) poll().catch(() => {}); });
  return {
    sample: false, ready,
    listen(h) { on = h; first().then(begin); },
    async history() {
      const o = await (await call('/history', undefined, 30000)).json(); clock(o.up);
      rows = o.rows; for (const r of rows) r[0] = epoch(r[0]); emit('peaks', findPeaks(rows)); return rows;
    },
    config: async () => ({ ...later, ...await (await call('/config')).json() }),
    async set(o) {
      if ('pid' in o) { pid = !!o.pid; const { pid: _, ...rest } = o; o = rest; }
      if (Object.keys(o).length) await call('/set', query(o));
      await poll(); return true;
    },
    archives: async () => (await call('/archives')).json(),
    async archive(f) { const o = await (await call('/archive?id=' + f.id, undefined, 30000)).json(); for (const r of o.rows) r[0] += o.saved - o.up; return o; },
    stash: name => act({ do: 'stash', name }, 60000), rename: (f, name) => act({ do: 'rename', id: f.id, name }), remove: f => act({ do: 'remove', id: f.id }), activate: f => act({ do: 'activate', id: f.id }, 30000),
    resetHistory: () => call('/history/reset', ''),
    async networks() { for (let i = 0; i < 20; i++) { const r = await call('/scan'); if (r.status == 200) return r.json(); await new Promise(r => setTimeout(r, 1000)); } throw Error(); },
    join: o => call('/wifi', query(o)),
    login: password => call('/login', query({ password })), logout: () => call('/logout', ''), password: password => call('/password', query({ password })), reboot: () => call('/reboot', ''),
    async update(file) { await call('/update', file, 0); updated = true; },
  };
})();
