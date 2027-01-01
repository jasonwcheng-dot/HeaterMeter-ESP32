#!/usr/bin/env python3
"""Uses the web server of the simulated board the way browsers and phones do.

Usage: web.py <websim program> [name of one test]
"""
import http.client, json, os, re, socket, subprocess, sys, tempfile, threading, time, urllib.parse

WEBSIM = os.path.abspath(sys.argv[1])
JSON_HEADERS = {'X-HeaterMeter': '1', 'Content-Type': 'application/x-www-form-urlencoded'}
checks = failures = 0


def check(ok, what, got=''):
    global checks, failures
    checks += 1
    if not ok:
        failures += 1
        print(f'FAILED line {sys._getframe(1).f_lineno}: {what} {got!r}')


class Board:
    def __init__(self, folder, speed=20):
        self.p = subprocess.Popen([WEBSIM, 'flash', '0', str(speed)], cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding='latin-1')
        self.port = int(self.wait('PORT').split()[1])
        self.cookie = None

    def wait(self, word):
        for line in self.p.stdout:
            if line.startswith(word):
                return line.strip()
            print('   ', line.rstrip())
        raise SystemExit('the simulated board stopped')

    def do(self, text, word='DONE'):
        self.p.stdin.write(text + '\n')
        self.p.stdin.flush()
        return self.wait(word)

    def state(self):
        s = self.do('state', 'STATE')
        self.wait('DONE')
        return s

    def stop(self):
        self.p.stdin.close()
        self.p.wait(5)

    def ask(self, method, path, body=None, headers=None, phone=False, login=True):
        """phone: from the setup network"""
        c = http.client.HTTPConnection('127.0.9.1' if phone else '127.0.0.1', self.port, timeout=20, source_address=('127.0.9.2', 0) if phone else None)
        h = dict(JSON_HEADERS if method == 'POST' else {})
        if login and self.cookie:
            h['Cookie'] = 'other=1; hm=' + self.cookie
        h.update(headers or {})
        c.request(method, path, body, {k: v for k, v in h.items() if v is not None})
        r = c.getresponse()
        data = r.read()
        found = re.match(r'hm=([0-9a-f]{32});', r.getheader('Set-Cookie') or '')
        if found:
            self.cookie = found[1]
        c.close()
        return r, data

    def post(self, path, o='', **more):
        r, data = self.ask('POST', path, urllib.parse.urlencode(o) if isinstance(o, dict) else o, **more)
        return r.status, data.decode(errors='replace')

    def set(self, **o):
        return self.post('/set', o)[0]

    def get(self, path, **more):
        r, data = self.ask('GET', path, **more)
        return json.loads(data) if r.status == 200 else r.status

    def status(self):
        return self.get('/status')

    def config(self):
        return self.get('/config')

    def until(self, f, secs=10):
        end = time.time() + secs
        while time.time() < end:
            if f():
                return True
            time.sleep(.05)
        return False

    def set_up(self):
        """As a phone does, from the setup network"""
        check(self.until(lambda: 'ap HeaterMeter ' in self.state()), 'setup network')
        check(self.post('/password', {'password': 'brisket4me'}, phone=True)[0] == 200, 'choose a password')
        check(self.post('/wifi', {'mode': 1, 'ssid': 'Backyard', 'pass': 'charcoal1', 'sec': 3}, phone=True)[0] == 200, 'join')
        check(self.until(lambda: self.status()['wifi']['join'] == 'ok'), 'joined')


def setup(folder):
    """A new board, set up from a phone"""
    b = Board(folder)
    check(b.until(lambda: 'ap HeaterMeter ' in b.state()), 'the setup network appears')
    password = re.search(r'ap HeaterMeter (\w+)', b.state())[1]
    check(re.fullmatch('[2-9a-hjkmnp-z]{8}', password), 'its password', password)
    check(b.until(lambda: 'Join HeaterMeter|Pass: ' + password in b.state(), 15), 'the screen shows the password', b.state())
    for path in ('/', '/generate_204', '/hotspot-detect.html', '/any/thing'):
        r, _ = b.ask('GET', path, phone=True)
        check(r.status == 302 and r.getheader('Location') == 'http://127.0.9.1/setup', 'phones are sent to the setup page', (path, r.status))
    r, page = b.ask('GET', '/setup', phone=True)
    check(r.status == 200 and r.getheader('Content-Encoding') == 'gzip' and page[:2] == b'\x1f\x8b', 'setup page')
    check(b.ask('GET', '/generate_204')[0].status == 404, 'others get no redirect')

    # Someone else on the house's network can't do any of this
    check(b.get('/scan') == 401, 'scan needs a login')
    check(b.post('/password', {'password': 'stolen-it'})[0] == 401, 'password from elsewhere')
    check(b.post('/wifi', {'mode': 1, 'ssid': 'Evil', 'pass': '', 'sec': 0})[0] == 401, 'wifi from elsewhere')
    check(b.post('/login', {'password': ''})[0] == 403, 'no login before there is a password')
    # The phone can only set up, not run the grill
    check(b.post('/set', {'sp': '300F'}, phone=True)[0] == 401, 'settings from the setup network')
    check(b.post('/password', {'password': 'stolen-one'}, phone=True, headers={'Host': 'evil.example.com'})[0] == 401, "another site's name")
    check(b.post('/wifi', {'mode': 1, 'ssid': 'Backyard', 'pass': 'charcoal1', 'sec': 3}, phone=True)[0] == 400, 'a password comes first')
    check(b.post('/password', {'password': 'short'}, phone=True)[0] == 400, 'short password')

    check(b.until(lambda: isinstance(b.get('/scan', phone=True), list)), 'scan')
    nets = None
    def scanned():
        nonlocal nets
        nets = b.get('/scan', phone=True)
        return isinstance(nets, list)
    check(b.until(scanned), 'scan again')
    check([n['ssid'] for n in nets] == ['Backyard', 'Backyard', 'Joe\'s "BBQ", <b>', 'Guest'] and nets[3]['sec'] == 'Open', 'networks', nets)

    check(b.post('/password', {'password': 'brisket4me'}, phone=True)[0] == 200, 'password')
    check(b.post('/wifi', {'mode': 1, 'ssid': 'Backyard', 'pass': 'wrong-one', 'sec': 3}, phone=True)[0] == 200, 'wrong Wi-Fi password')
    check(b.until(lambda: b.status()['wifi']['join'] == 'failed'), 'it says so', b.status()['wifi'])
    for name in ("Bob & Jane's Home Network 2.4GHz", '\u0441\u043e\u0441\u0435\u0434\u0438 \u0441\u0432\u0435\u0440\u0445'):
        check(b.post('/wifi', {'mode': 1, 'ssid': name, 'pass': '&%' * 31, 'sec': 3}, phone=True)[0] == 200, 'odd network name', name)
    b.post('/wifi', {'mode': 1, 'ssid': 'Nowhere', 'pass': 'charcoal1', 'sec': 3}, phone=True)
    check(b.until(lambda: b.status()['wifi']['join'] == 'notfound'), 'not found', b.status()['wifi'])
    check('ap HeaterMeter ' in b.state(), 'the setup network stays')
    b.post('/wifi', {'mode': 1, 'ssid': 'Backyard', 'pass': 'charcoal1', 'sec': 3}, phone=True)
    check(b.until(lambda: b.status()['wifi']['join'] == 'ok'), 'joined')
    check(b.status()['wifi']['ip'] == '192.168.1.23' and b.status()['pw'], 'address', b.status()['wifi'])
    b.do('skip 65')
    check('ap HeaterMeter' not in b.state(), 'the setup network closes', b.state())
    check(b.post('/password', {'password': 'later-on'}, phone=True, login=False)[0] == 401, 'and gives no more rights')
    b.stop()

    b = Board(folder)  # power cut
    check(b.until(lambda: b.status()['wifi']['ip']), 'joins again by itself')
    check('ap HeaterMeter' not in b.state(), 'no setup network', b.state())
    check(b.get('/config') == 401, 'log in again after a power cut')
    check(b.post('/login', {'password': 'brisket4me'})[0] == 200 and isinstance(b.config(), dict), 'the password was kept')
    b.do('network 0')
    b.do('skip 200')
    check(b.status()['wifi']['ip'] == '', 'router off')
    b.do('network 1')
    b.do('skip 40')
    check(b.status()['wifi']['ip'] != '', 'comes back with the router')
    # A wrong network from the normal page goes back to the old one
    b.post('/wifi', {'mode': 1, 'ssid': 'Nowhere', 'pass': 'charcoal1', 'sec': 3})
    b.until(lambda: b.status()['wifi']['join'] == 'trying')
    b.do('skip 40')
    check(b.status()['wifi']['ssid'] == 'Backyard' and b.status()['wifi']['ip'], 'back to the old network', b.status()['wifi'])

    # A search for networks that ends meanwhile doesn't make a wrong password look right
    b.get('/scan')
    b.post('/wifi', {'mode': 1, 'ssid': 'Backyard', 'pass': 'wrong-one', 'sec': 3})
    check(b.until(lambda: b.status()['wifi']['join'] == 'failed', 15), 'wrong password during a search', b.status()['wifi'])
    check(b.until(lambda: b.status()['wifi']['ip'], 15), 'and back again', b.status()['wifi'])

    # The menu: Right to manual mode, Right to network, Up, Up
    for key in ('right', 'right', 'right'):
        b.do('press ' + key)
    check('Backyard' in b.state() and '192.168.1.23' in b.state(), 'network screen', b.state())
    b.do('press up')
    check('Set up Wi-Fi?' in b.state(), 'asks first', b.state())
    b.do('press up')
    b.do('skip 2')
    check('ap HeaterMeter ' in b.state(), 'setup from the menu', b.state())
    check(b.post('/password', {'password': 'forgot-the-old'}, phone=True, login=False)[0] == 200, 'a forgotten password is replaced')
    b.do('skip 950')
    check('ap HeaterMeter ' not in b.state(), 'closes after 15 minutes', b.state())
    # Its own network
    check(b.post('/wifi', {'mode': 2, 'ssid': 'Smoker', 'pass': 'hickory22', 'sec': 3, 'ch': 6})[0] == 200, 'create a network')
    check(b.until(lambda: 'ap Smoker hickory22' in b.state()), 'created', b.state())
    check(b.post('/wifi', {'mode': 1, 'ssid': 'Backyard', 'pass': 'charcoal1', 'sec': 3}, phone=True, login=False)[0] == 401, 'its users still need a login')
    b.stop()


def logins(folder):
    b = Board(folder)
    b.set_up()
    good, b.cookie = b.cookie, None
    for path in ('/set', '/history/reset', '/archive', '/wifi', '/update', '/reboot', '/password'):
        try:
            check(b.post(path, {'sp': '300F'})[0] == 401, 'needs a login', path)
        except ConnectionError:
            check(path == '/update', 'closed', path)
    check(b.config() == 401, 'settings need a login')
    check(isinstance(b.status(), dict) and not b.status()['admin'] and b.get('/history')['rows'] is not None and b.get('/archives') == [], 'looking does not')
    b.cookie = 'f' * 32
    check(b.config() == 401, 'made-up session')
    b.cookie = good
    check(b.post('/set', {'lb': '40'}, headers={'X-HeaterMeter': None})[0] == 403, 'a form on another web site')
    check(b.status()['admin'] and b.set(lb=40) == 200 and b.config()['lb'] == 40, 'the same from the page')
    # A link with the original format
    key = b.config()['apikey']
    check(re.fullmatch('[0-9a-f]{32}', key), 'API key', key)
    check(b.ask('GET', '/set?lb=50', login=False)[0].status == 401, 'link without key')
    check(b.ask('GET', '/set?apikey=&lb=50', login=False)[0].status == 401, 'link with an empty key')
    check(b.ask('GET', '/set?apikey=' + key[:31] + 'x&lb=50', login=False)[0].status == 401, 'link with a wrong key')
    check(b.ask('GET', f'/set?apikey={key}&lb=50', login=False)[0].status == 200 and b.config()['lb'] == 50, 'link with the key')
    b.post('/logout')
    check(b.config() == 401, 'logged out')
    for i in range(5):
        check(b.post('/login', {'password': 'guess%d' % i})[0] == 401, 'wrong password')
    check(b.post('/login', {'password': 'brisket4me'})[0] == 429, 'a pause after 5 wrong ones')
    other = http.client.HTTPConnection('127.0.0.1', b.port, timeout=20, source_address=('127.0.5.5', 0))
    other.request('POST', '/login', 'password=brisket4me', JSON_HEADERS)
    check(other.getresponse().status == 200, 'but not for other devices')
    b.do('skip 31')
    check(b.post('/login', {'password': 'brisket4me'})[0] == 200, 'then it works')
    # Passwords are counted in characters as typed, not as they're sent
    for odd in ('&%+ =;"\'' * 7, '\u0440\u0435\u0431\u0440\u044b\u0448\u043a\u0438' * 4):
        check(b.post('/password', {'password': odd})[0] == 200 and b.post('/login', {'password': odd})[0] == 200, 'odd password', odd)
        check(b.post('/login', {'password': odd[:-1]})[0] == 401, 'nearly the odd password')
    check(b.post('/password', {'password': 'x' * 65})[0] == 400 and b.post('/password', {'password': 'brisket4me'})[0] == 200, 'too long a password')
    # A request that trickles in doesn't hold up the others for long
    def trickle(slow):
        try:
            while time.time() < asked + 15:
                slow.sendall(b'x')
                time.sleep(.3)
        except OSError:
            pass
    for path, size in (('login', 2000), ('set', 2000), ('set', 90000), ('logout', 2000)):
        asked = time.time()
        slow = socket.create_connection(('127.0.0.1', b.port))
        slow.sendall(b'POST /%s HTTP/1.1\r\nX-HeaterMeter: 1\r\nContent-Length: %d\r\n\r\n' % (path.encode(), size))
        threading.Thread(target=trickle, args=(slow,), daemon=True).start()
        time.sleep(.3)
        check(isinstance(b.status(), dict) and time.time() - asked < 9, 'a slow request', (path, size, time.time() - asked))
    for i in range(8):
        b.post('/login', {'password': 'brisket4me'})
    check(b.status()['admin'], 'the newest login works')
    # Broken requests
    for junk in (b'\0\0\0', b'x' * 2047, b'x' * 5000, b'%', b'%4', b'a=%zz', b'=', b'&&&', b'sp'):
        check(b.post('/set', junk)[0] == 400, 'junk', junk[:10])
    check(b.ask('GET', '/' + 'a' * 5000)[0].status == 414 and isinstance(b.status(), dict), 'long address')
    check(b.post('/set', 'lb=50&lb=60')[0] == 400, 'the same setting twice')
    r, page = b.ask('GET', '/')
    tag = r.getheader('ETag')
    check(r.status == 200 and b.ask('GET', '/', headers={'If-None-Match': tag})[0].status == 304, 'the page is only sent once')
    b.stop()


def settings(folder):
    b = Board(folder)
    b.set_up()
    want = dict(pn1='Brisket & "co"', pidp=5.5, pidi=.03, pidd=6, fflor=25, fmin=10, fmax=90, fsmax=80, smin=110, smax=190, sceil=70, oflag1=1, oflag5=64, lb=60, lbn=254, lo=8, ld=300,
                po2=-3, pall0=200, palh0=260, palh1=203, spH1='150', raH1=1, ramptrigger=170, ramptarget=200, otl=500, otm=30, le1=5, lei1=1, pcr3=22000, pca3='5.2668241e-04', pt3=0)
    check(b.set(**want) == 200, 'all at once')
    c = b.config()
    for k, v in want.items():
        check(abs(float(c[k]) - float(v)) < 1e-9 if k not in ('pn1', 'spH1') else c[k] == v.__str__()[:12], k, (c[k], v))
    check(b.set(rampwatch='1,3', oflag5=0, oflag4=0) == 200 and b.config()['rampwatch'] == [1, 3] and b.config()['oflag1'] == 1 and b.config()['oflag4'] == 0, 'flags keep each other', b.config()['oflag1'])
    b.set(lm_lid_method=0)
    check(b.config()['lm_lid_method'] == 0, 'lid detection off')
    b.set(lm_lid_method=1)
    check(b.config()['lm_lid_method'] == 1 and b.config()['lo'] == 6, 'and on')
    b.set(pn2='Café, <b>')
    check(b.config()['pn2'] == 'Caf    <b>', 'only what the screen can show', b.config()['pn2'])
    check(b.set(lb=70, nonsense=1) == 400 and b.config()['lb'] == 60, 'one unknown setting changes nothing')
    for bad in (dict(lb='x'), dict(pidp='nan'), dict(pidp='1e999'), dict(sp='hot'), dict(sp=''), dict(u='K'), dict(pn0=''), dict(palh4=3), dict(raL0=7), dict(apikey='short'), dict(pt='1'), dict(pca='1')):
        check(b.set(**bad) == 400, 'bad value', bad)

    # Setpoints, as people type them
    for typed, sp, real in (('230', '230F', 230), ('240f', '240F', 240), ('40%', '-40', -40), ('-30', '-30', -30), ('off', 'O', None), ('Off', 'O', None), ('250.4', '250F', 250), ('0%', '-0', 0), ('900', '473F', 473)):
        b.set(sp=typed)
        check(b.config()['sp'] == sp and b.status()['set'] == real, 'setpoint ' + typed, (b.config()['sp'], b.status()['set']))

    # Units: every stored temperature moves, and comes back the same
    b.set(sp='225F', po1=3)
    before = b.config()
    b.set(u='C')
    c = b.config()
    check((c['sp'], c['palh1'], c['pall0'], c['po1'], c['ramptarget'], c['spH1'], c['otl'], c['pall1']) == ('107C', 95, 93, 2, 93, '66', 260, -4), 'in Celsius', c)
    check(b.status()['u'] == 'C', 'units')
    b.set(u='F')
    after = b.config()
    check({k: (before[k], after[k]) for k in before if before[k] != after[k]} == {}, 'back in Fahrenheit', {k: (before[k], after[k]) for k in before if before[k] != after[k]})
    b.set(sp='110C', palh1=90)
    check(b.config()['sp'] == '110C' and b.config()['palh1'] == 90 and b.config()['pall0'] == 93, 'units with a setpoint', b.config())
    b.set(u='F')

    # An alarm's new setpoint is kept in the current units, whichever it was typed in
    b.set(spH1='82C')
    check(b.config()['spH1'] == '180', 'alarm setpoint in the other units', b.config()['spH1'])
    b.set(u='C')
    check(b.config()['spH1'] == '82', 'and converted once', b.config()['spH1'])
    b.set(u='F', spH1='180F')
    check(b.config()['spH1'] == '180', 'alarm setpoint with its unit', b.config()['spH1'])

    # The full configuration as a link, in the original format
    link = ('/set?al=-40,-200,-40,203&fn=5,100,100,200,16,100,30,60&lb=50,255,2,14,12&ld=6,240&pc1=7.3431401e-4,2.1574370e-4,9.5156860e-8,10000,1'
            '&pidd=5&pidi=0.02&pidp=4&pn1=Pork%20Butt&po=0,0,0,1&sp=225F&lm_lidtrack_enabled=0')
    check(b.ask('GET', link)[0].status == 200, 'link')
    c = b.config()
    check((c['palh1'], c['fmin'], c['sceil'], c['le1'], c['lo'], c['ld'], c['pn1'], c['po3'], c['sp'], c['pcr1']) == (203, 5, 60, 14, 6, 240, 'Pork Butt', 1, '225F', 10000), 'link applied', c)
    check(b.ask('GET', '/set?fn=,80')[0].status == 200 and b.config()['fmax'] == 80 and b.config()['fmin'] == 5, 'a blank item stays')
    check(b.ask('GET', '/set?reboot=1')[0].status == 400, 'unknown in a link')
    b.do('serial /set?sp=C')
    b.do('skip 2')
    check(b.config()['ramptarget'] == 93, 'units changed somewhere else', b.config()['ramptarget'])
    b.set(u='F', sp='240')
    b.do('skip 3')
    saved = b.config()
    b.stop()
    b = Board(folder)
    b.post('/login', {'password': 'brisket4me'})
    again = b.config()
    check({k for k in saved if saved[k] != again[k]} == set(), 'kept through a power cut', {k: (saved[k], again[k]) for k in saved if saved[k] != again[k]})
    b.stop()


def cook(folder):
    b = Board(folder)
    b.set_up()
    b.set(sp='225F', pn1='Brisket')
    b.do('skip 3600')
    s = b.status()
    check(215 < s['temps'][0]['c'] < 235 and s['temps'][2]['c'] is None and s['temps'][1]['dph'] > 5, 'an hour later', s)
    h = b.get('/history')
    gaps = [q[0] - p[0] for p, q in zip(h['rows'], h['rows'][1:])]
    check(set(gaps) == {30} and len(h['rows']) >= 120 and h['rows'][-1][1] == 225 and h['rows'][-1][4] is None and h['up'] - h['rows'][-1][0] <= 31, 'log', (set(gaps), h['rows'][-1]))
    check('pid' not in s and abs(b.get('/status?pid=1')['pid']['p']) < 60, 'PID detail')
    b.set(lid=1)
    check(b.status()['lid'] > 200 and b.status()['fan']['f'] == 0, 'lid open')
    b.do('skip 30')
    check(b.get('/history')['rows'][-1][6] == -1, 'lid in the log')
    b.set(lid=0)
    check(b.status()['lid'] == 0, 'lid closed')

    # Alarms
    b.set(palh1=140)
    b.do('temp 1 150')
    b.do('skip 15')
    check(b.status()['temps'][1]['a']['r'] == 'H' and 'ALARM' in b.state(), 'alarm', b.status()['temps'][1])
    b.set(silence=1)
    check(b.status()['temps'][1]['a']['r'] is None, 'silenced')
    check(b.config()['palh1'] == 140, 'and still set', b.config()['palh1'])
    b.do('temp 1 100')
    b.do('skip 15')
    check(b.set(palh1=140, spH1='180', raH1=2) == 200, 'alarm actions')
    b.do('skip 5')  # an alarm only sounds after a reading below its limit
    b.do('temp 1 150')
    b.do('skip 20')
    check(b.status()['set'] == 180 and b.config()['palh1'] == -140, 'an alarm changes the setpoint and turns itself off', (b.status()['set'], b.config()['palh1']))

    # Ramp mode: 225 down to 200 while the food goes from 170 to 200
    b.set(sp='250F', spH1='', raH1=0, ramptrigger=170, ramptarget=200, rampwatch='1', ramp=1)
    b.do('temp 1 160')
    b.do('skip 90')
    check(b.status()['set'] == 250 and 'ramp' not in b.status(), 'before the ramp')
    for food, low, high in ((180, 232, 234), (190, 216, 218)):
        b.do('temp 1 %d' % food)
        b.do('skip 90')
        check(low <= b.status()['set'] <= high and b.status()['ramp'] == {'s': 250, 'ta': 200}, 'ramping', (food, b.status()['set'], b.status().get('ramp')))
    b.do('skip 5')
    b.stop()
    b = Board(folder)
    b.post('/login', {'password': 'brisket4me'})
    b.do('temp 0 215')
    b.do('temp 1 195')
    b.do('skip 120')
    check(207 <= b.status()['set'] <= 210 and b.status()['ramp']['s'] == 250, 'goes on after a power cut', (b.status()['set'], b.status().get('ramp')))
    b.do('temp 1 200')
    b.do('skip 90')
    check(b.status()['set'] == 200 and 'ramp' not in b.status() and b.config()['ramp'] == 0, 'done', b.status()['set'])
    b.set(sp='250F', ramp=1)
    b.do('temp 1 180')
    b.do('skip 90')
    b.set(sp='240F')
    b.do('skip 90')
    check(b.status()['set'] == 240 and b.config()['ramp'] == 0, 'a new setpoint ends it', b.status()['set'])

    # A safety stop shows, and the page can't undo it
    b.do('temp 0 600')
    b.do('skip 10')
    check(b.status()['warn'] == ['PIT IS TOO HOT', 'Blower stopped', 1] and 'blocked 1' in b.state(), 'too hot', b.status().get('warn'))
    b.do('temp 0 200')
    b.do('skip 30')
    b.set(sp='230F', silence=1)
    check('blocked 1' in b.state(), 'only a button on the board restarts it')
    b.do('press up')
    b.do('skip 15')
    check('blocked 0' in b.state() and 'warn' not in b.status(), 'the button', b.status().get('warn'))
    b.stop()


def logs(folder):
    b = Board(folder)
    b.set_up()
    now = 1800000000
    def act(**o):
        return b.post('/archive', {'now': now, **o})
    check(act(do='stash', name='empty')[1] == 'The log is empty', 'nothing to save')
    b.set(sp='225F', pn1='Ribs')
    b.do('skip 40')
    b.do('rows 2999')  # 25 hours
    h = b.get('/history')['rows']
    check(len(h) == 2880 and h[-1][0] - h[0][0] == 2879 * 30, '24 hours', len(h))
    check(act(do='stash', name='New Year\'s "ribs"') == (200, 'OK'), 'save')
    a = b.get('/archives')
    check(len(a) == 1 and a[0]['name'] == 'New Year\'s "ribs"' and a[0]['desc'].split(', ')[1] == 'Ribs' and a[0]['time'] == now * 1000 and a[0]['size'] == '48 KB', 'list', a)
    o = b.get('/archive?id=%d' % a[0]['id'])
    check(len(o['rows']) == 2880 and o['rows'] == h and o['names'][1] == 'Ribs', 'the same rows', len(o['rows']))
    check(act(do='rename', id=a[0]['id'], name='x' * 41)[0] == 400 and act(do='rename', id=a[0]['id'], name='')[0] == 400, 'names')
    check(act(do='rename', id=a[0]['id'], name='Ribs')[0] == 200 and b.get('/archives')[0]['name'] == 'Ribs', 'rename')
    check(len(b.get('/archive?id=1')['rows']) == 2880, 'renaming keeps the rows')
    for bad in ('/archive', '/archive?id=0', '/archive?id=9', '/archive?id=../flash', '/archive?id=-1'):
        check(b.get(bad) == 404, 'no such log', bad)
    act(do='stash', name='second')
    check(act(do='remove', id=1)[0] == 200 and act(do='remove', id=1)[0] == 400 and act(do='remove', id='../flash')[0] == 400, 'delete')
    act(do='stash', name='third')
    check(sorted(x['id'] for x in b.get('/archives')) == [2, 3], 'numbers')
    b.stop()
    b = Board(folder)
    b.post('/login', {'password': 'brisket4me'})
    b.do('skip 60')
    check(len(b.get('/history')['rows']) <= 4, 'a new log after a power cut')
    now += 3600
    check(act(do='activate', id=2)[0] == 200, 'use the saved one')
    h2 = b.get('/history')
    check(2755 <= len(h2['rows']) <= 2762 and 3595 <= h2['up'] - h2['rows'][-1][0] <= 3640, 'an hour later', (len(h2['rows']), h2['up'] - h2['rows'][-1][0]))
    b.do('skip 31')
    check(b.get('/history')['rows'][-1][0] > h2['rows'][-1][0], 'and goes on')
    check(b.post('/history/reset')[0] == 200 and b.get('/history')['rows'] == [], 'reset')
    b.stop()


def update(folder):
    b = Board(folder)
    b.set_up()
    mark = b'HeaterMeter-ESP32-S3-image'
    good = b'\xe9' + os.urandom(150000) + mark + os.urandom(50000)
    def send(data):
        try:
            return b.post('/update', data)
        except ConnectionError:
            return 0, ''
    b.set(sp='225F')
    check(send(good)[0] in (409, 0) and 'blocked' in b.state(), 'not during a cook')
    b.set(sp='off')
    for bad in (b'\xe9' + os.urandom(200000), b'\x00' + good[1:], good[:5000], b'\xe9' + b'x' * 150000 + b'DAMAGED' + mark):
        status = send(bad)[0]
        check(status in (400, 0) and b.until(lambda: 'blocked 0' in b.state() or 'PIT PROBE' in b.state(), 2), 'wrong file', (status, b.state()))
    # With the mark split between two pieces
    good = b'\xe9' + b'y' * (2048 * 60 - 1 - 7) + mark + b'z' * 2000
    check(send(good) == (200, 'OK'), 'update')
    lines = b.p.stdout.read()
    check('UPDATED %d bytes' % len(good) in lines and b.p.wait(5) == 0, 'restarts', lines)
    b = Board(folder)
    b.do('skip 20')
    b.p.stdin.write('skip 20\n')
    b.p.stdin.flush()
    b.wait('UPDATE KEPT')
    b.wait('DONE')
    check(True, 'kept after 30 seconds')
    b.stop()


TESTS = {f.__name__: f for f in (setup, logins, settings, cook, logs, update)}
if sys.argv[2:] == ['list']:
    print('\n'.join(TESTS))
    sys.exit()
for name in sys.argv[2:] or TESTS:
    with tempfile.TemporaryDirectory() as folder:
        start = checks, failures
        TESTS[name](folder)
        print(f'{name}: {checks - start[0]} checked, {failures - start[1]} failed')
sys.exit(failures != 0)
