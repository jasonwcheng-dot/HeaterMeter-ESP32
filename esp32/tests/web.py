#!/usr/bin/env python3
"""Uses the web server of the simulated board the way browsers and phones do.

Usage: web.py <websim program> [name of one test]
"""
import base64, http.client, json, os, re, socket, subprocess, sys, tempfile, threading, time, urllib.parse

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
    def __init__(self, folder, speed=20, **env):
        self.p = subprocess.Popen([WEBSIM, 'flash', '0', str(speed)], cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding='latin-1', env={**os.environ, **env})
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

    def set_up(self, password='brisket4me'):
        """As a phone does, from the setup network"""
        check(self.until(lambda: 'ap heatermeter ' in self.state()), 'setup network')
        check(self.post('/wifi', {'mode': 1, 'ssid': 'Backyard', 'pass': 'charcoal1', 'sec': 3}, phone=True)[0] == 200, 'join')
        check(self.until(lambda: self.status()['wifi']['join'] == 'ok'), 'joined')
        if password:
            check(self.post('/password', {'password': password})[0] == 200, 'choose a password')


def setup(folder):
    """A new board, set up from a phone"""
    b = Board(folder)
    check(b.until(lambda: 'ap heatermeter ' in b.state()), 'the setup network appears')
    check('|ap heatermeter  6|' in b.state(), 'open, on channel 6', b.state())
    b.do('skip 2000')
    check('ap heatermeter ' in b.state(), 'it stays until there is another way in', b.state())
    # A lost password on a board that never joins another network: Right three times, Up, Up
    check(b.post('/password', {'password': 'brisket4me'}, phone=True)[0] == 200 and b.post('/password', {'password': ''}, phone=True, login=False)[0] == 401, 'password without Wi-Fi')
    for key in ('right', 'right', 'right', 'up', 'up'):
        b.do('press ' + key)
    b.do('skip 2')
    check(b.post('/password', {'password': ''}, phone=True, login=False)[0] == 200, 'removed after asking on the screen', b.state())
    check(b.post('/password', {'password': 'brisket4me'}, phone=True)[0] == 200, 'again')
    b.do('skip 950')
    check(b.post('/password', {'password': ''}, phone=True, login=False)[0] == 401 and 'ap heatermeter ' in b.state(), 'only for 15 minutes')
    check(b.post('/password', {'password': ''})[0] == 200, 'by its owner')
    b.cookie = None
    r, page = b.ask('GET', '/', phone=True)
    check(r.status == 200 and page[:2] == b'\x1f\x8b', 'works without Wi-Fi')
    r, _ = b.ask('GET', '/', phone=True, headers={'Host': 'captive.apple.com'})
    check(r.status == 302 and r.getheader('Location') == 'http://127.0.9.1/setup', 'another name opens the setup page')
    for path in ('/generate_204', '/hotspot-detect.html', '/any/thing'):
        r, _ = b.ask('GET', path, phone=True)
        check(r.status == 302 and r.getheader('Location') == 'http://127.0.9.1/setup', 'phones are sent to the setup page', (path, r.status))
    r, page = b.ask('GET', '/setup', phone=True)
    check(r.status == 200 and r.getheader('Content-Encoding') == 'gzip' and page[:2] == b'\x1f\x8b', 'setup page')
    check(b.ask('GET', '/generate_204')[0].status == 404, 'others get no redirect')

    # Without a password everything works, from the setup network too
    check(b.status()['admin'] and not b.status()['pw'] and b.set(lb=40) == 200 and b.config()['lb'] == 40, 'no password needed')
    check(b.post('/set', {'lb': 45}, phone=True)[0] == 200 and b.config()['lb'] == 45, 'settings from the setup network')
    for host in ('heatermeter', 'HeaterMeter.local', 'heatermeter.local:80', 'heatermeter.lan', '192.168.1.23', '192.168.1.23:80'):
        check(b.post('/set', {'lb': 50}, headers={'Host': host})[0] == 200, 'the name of the board', host)
    # but not for pages of other web sites
    check(b.post('/set', {'lb': 60}, headers={'X-HeaterMeter': None})[0] == 403, 'a form on another web site')
    for host in ('evil.example.com', 'heatermeter.example.com', 'heatermeter.local.example.com', 'heatermeterx', '1.evil.com', '', 'x' * 60):
        h = {'Host': host}
        check([b.post(p, {'lb': 60, 'password': 'stolen-one', 'id': 1}, headers=h)[0] for p in ('/set', '/password', '/wifi', '/reboot', '/archive', '/history/reset', '/alarm/test')] == [403] * 7, "another site's name", host)
        check(b.get('/config', headers=h) == 403 and b.get('/scan', headers=h) == 403 and b.get('/alerts', headers=h) == 403 and not b.get('/status', headers=h)['admin'] and b.get('/status', headers=h)['wifi'] is None, 'nor to read', host)
    check(b.ask('GET', '/set?lb=60')[0].status == 401 and b.config()['lb'] == 50, 'a link needs the API key')
    check(b.post('/login', {'password': ''})[0] in (400, 403), 'no login before there is a password')
    check(b.post('/password', {'password': 'short'}, phone=True)[0] == 400, 'short password')

    check(b.until(lambda: isinstance(b.get('/scan', phone=True), list)), 'scan')
    nets = None
    def scanned():
        nonlocal nets
        nets = b.get('/scan', phone=True)
        return isinstance(nets, list)
    check(b.until(scanned), 'scan again')
    check([n['ssid'] for n in nets] == ['Backyard', 'Backyard', 'Joe\'s "BBQ", <b>', 'Guest'] and nets[3]['sec'] == 'Open', 'networks', nets)

    check(b.post('/wifi', {'mode': 1, 'ssid': 'Backyard', 'pass': 'wrong-one', 'sec': 3}, phone=True)[0] == 200, 'wrong Wi-Fi password')
    check(b.until(lambda: b.status()['wifi']['join'] == 'failed'), 'it says so', b.status()['wifi'])
    for name in ("Bob & Jane's Home Network 2.4GHz", '\u0441\u043e\u0441\u0435\u0434\u0438 \u0441\u0432\u0435\u0440\u0445'):
        check(b.post('/wifi', {'mode': 1, 'ssid': name, 'pass': '&%' * 31, 'sec': 3}, phone=True)[0] == 200, 'odd network name', name)
    b.post('/wifi', {'mode': 1, 'ssid': 'Nowhere', 'pass': 'charcoal1', 'sec': 3}, phone=True)
    check(b.until(lambda: b.status()['wifi']['join'] == 'notfound'), 'not found', b.status()['wifi'])
    check('ap heatermeter ' in b.state(), 'the setup network stays')
    b.post('/wifi', {'mode': 1, 'ssid': 'Backyard', 'pass': 'charcoal1', 'sec': 3}, phone=True)
    check(b.until(lambda: b.status()['wifi']['join'] == 'ok'), 'joined')
    check(b.status()['wifi']['ip'] == '192.168.1.23', 'address', b.status()['wifi'])
    # The owner can set a password, and only the owner can take it away again
    check(b.post('/password', {'password': 'brisket4me'})[0] == 200 and b.status()['pw'] and b.status()['admin'], 'a password')
    check(b.post('/set', {'lb': 60}, login=False)[0] == 401 and b.post('/password', {'password': ''}, login=False)[0] == 401, 'now it takes a login')
    check(b.post('/password', {'password': ''}, phone=True, login=False)[0] == 401, 'also from a setup network that nobody asked for')
    check(b.post('/password', {'password': ''})[0] == 200 and b.post('/set', {'lb': 60}, login=False)[0] == 200 and not b.status()['pw'], 'removed')
    check(b.post('/password', {'password': 'brisket4me'})[0] == 200, 'and set again')
    b.do('skip 65')
    check('ap heatermeter' not in b.state(), 'the setup network closes', b.state())
    check(b.post('/password', {'password': 'later-on'}, phone=True, login=False)[0] == 401, 'and gives no more rights')
    b.set(sp='off')
    b.do('skip 3')
    b.stop()
    # A byte that earlier versions didn't use holds anything
    with open(folder + '/flash.web.settings', 'r+b') as f:
        f.seek(37)
        f.write(b'\x5a')

    b = Board(folder)  # power cut
    check(b.until(lambda: b.status()['wifi']['ip']), 'joins again by itself')
    check('ap heatermeter' not in b.state(), 'no setup network', b.state())
    check(b.get('/config') == 401, 'log in again after a power cut')
    check(b.post('/login', {'password': 'brisket4me'})[0] == 200 and isinstance(b.config(), dict), 'the password was kept')
    check(b.config()['rampwatch'] == [1] and b.config()['lm_lid_method'] == 1, 'settings of an earlier version', b.config()['lm_lid_method'])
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
    check('ap heatermeter ' in b.state(), 'setup from the menu', b.state())
    check(b.post('/password', {'password': ''}, login=False)[0] == 401, 'not from elsewhere')
    check(b.post('/password', {'password': ''}, phone=True, login=False, headers={'Host': 'heatermeter.local'})[0] == 401, 'nor under a name')
    check(b.post('/set', {'sp': '300F'}, phone=True, login=False)[0] == 401, 'it still needs a login for the rest')
    check(b.post('/password', {'password': ''}, phone=True, login=False)[0] == 200 and not b.status()['pw'], 'a forgotten password is removed')
    check(b.post('/password', {'password': 'forgot-the-old'})[0] == 200, 'and replaced')
    b.do('skip 950')
    check('ap heatermeter ' not in b.state(), 'closes after 15 minutes', b.state())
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
    b.do('skip 5')  # an alarm only sounds after a reading below its limit
    b.do('temp 1 150')
    b.do('skip 15')
    check(b.status()['temps'][1]['a']['r'] == 'H' and 'ALARM' in b.state(), 'alarm', b.status()['temps'][1])
    b.set(silence=1)
    check(b.status()['temps'][1]['a']['r'] is None, 'silenced')
    check(b.config()['palh1'] == 140, 'and still set', b.config()['palh1'])
    b.do('temp 1 100')
    b.do('skip 15')
    check(b.set(palh1=140, spH1='180', raH1=2) == 200, 'alarm actions')
    b.do('skip 5')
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
    b.post('/history/reset')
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


def lid(folder):
    """LidTrack: open while the temperature falls fast, closed once it has recovered"""
    b = Board(folder)
    b.set_up()
    check(b.set(sp='225F', lm_lid_method=2, ld=900) == 200 and b.config()['lm_lid_method'] == 2, 'LidTrack on', b.config()['lm_lid_method'])
    def pit(*temps, every=10):
        for t in temps:
            b.do('temp 0 %.1f' % t)
            b.do('skip %d' % every)
    def is_open():
        return b.status()['lid'] > 0
    pit(215, 220, 224, 226, 227, 226)
    pit(*range(225, 195, -1), every=3)  # a fire that runs low, 0.3F a second
    check(not is_open(), 'a slow fall is no lid')
    pit(200, 210, 220, 226, 227, 226)
    pit(219, 205, 190)
    check(is_open() and b.status()['fan']['f'] == 0, 'a fast fall is', b.status()['lid'])
    pit(178, 170, 168, 172, 180, 190)
    check(is_open(), 'not closed while it still rises fast', b.status()['lid'])
    pit(200, 208, 213, 215, 215.6, 215.9, 216.2)
    check(not is_open(), 'closed once it levels off', b.status()['lid'])
    b.set(sp='-30')
    pit(226, 226, 226, 205, 190)
    check(not is_open(), 'never in manual mode')
    b.set(sp='225F', lm_lid_method=1, lo=6)
    pit(226, 228, 200)
    check(is_open() and b.config()['lm_lid_method'] == 1, 'the other way still works')
    b.set(lm_lid_method=0)
    pit(226, 227, 226, 205, 180)
    check(not is_open() and b.config()['lm_lid_method'] == 0, 'off')
    check(b.ask('GET', '/set?apikey=' + b.config()['apikey'] + '&ld=0,600&lm_lidtrack_enabled=1')[0].status == 200 and b.config()['lm_lid_method'] == 2, 'by link')
    b.do('skip 3')
    b.stop()
    b = Board(folder)
    b.post('/login', {'password': 'brisket4me'})
    check(b.config()['lm_lid_method'] == 2 and b.config()['ld'] == 600, 'kept')
    b.stop()


def powercut(folder):
    """The graph comes back, with the gap in the right place"""
    b = Board(folder)
    b.set_up()
    b.set(sp='225F')
    b.do('skip 3700')
    before = b.get('/history')
    time.sleep(.5)
    b.stop()
    size = os.path.getsize(folder + '/archive/log')
    check(size > 100 * 20 and b.p.returncode == 0, 'copied', size)
    b = Board(folder)  # the clock says that no time passed, though the simulated hour needed seconds
    check(b.until(lambda: len(b.get('/history')['rows']) > 100), 'back', len(b.get('/history')['rows']))
    h = b.get('/history')
    rows = h['rows']
    check(rows[0][0] < -3000 and [r[1:] for r in rows[5:60]] == [r[1:] for r in before['rows'][5:60]], 'the same readings', rows[0])
    check(b.status()['log'] == 1, 'says so')
    b.do('skip 400')
    rows = b.get('/history')['rows']
    check(all(p[0] < q[0] for p, q in zip(rows, rows[1:])) and rows[-1][0] > 300, 'in order, and it goes on')
    time.sleep(.3)
    b.stop()
    # The internet never tells the time: the gap is at least as long as the board has been running
    b = Board(folder, NO_CLOCK='1')
    b.do('skip 40')
    check(len(b.get('/history')['rows']) < 5, 'waits for the time')
    b.do('skip 30')
    check(b.until(lambda: len(b.get('/history')['rows']) > 110), 'not for ever', len(b.get('/history')['rows']))
    rows = b.get('/history')['rows']
    check(all(p[0] < q[0] for p, q in zip(rows, rows[1:])) and [r[0] for r in rows if r[0] > 0], 'keeps the new rows too', [r[0] for r in rows[-5:]])
    # Starting a new log also forgets the copy
    b.post('/login', {'password': 'brisket4me'})
    b.post('/history/reset')
    check(not os.path.exists(folder + '/archive/log'), 'copy deleted')
    b.stop()
    # A damaged or half-written copy does no harm
    for junk in (b'', b'x' * 5000, os.urandom(3)):
        with open(folder + '/archive/log', 'wb') as f:
            f.write(junk)
        b = Board(folder)
        check(b.until(lambda: b.status()['log'] == 1) and len(b.get('/history')['rows']) < 5, 'damaged copy')
        b.stop()


class Service:
    """Stands in for the mail server and the push services. Keeps what it was sent."""
    def __init__(self):
        self.calls, self.mode = [], ''
        self.s = socket.create_server(('127.0.0.1', 0))
        self.port = str(self.s.getsockname()[1])
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while True:
            c, _ = self.s.accept()
            try:
                self.talk(c)
            except (OSError, ValueError, IndexError) as e:
                self.calls.append({'broken': repr(e)})
            c.close()

    def talk(self, c):
        f = c.makefile('rwb')
        say = lambda text: (f.write(text.encode() + b'\r\n'), f.flush())
        _, host, port, how = f.readline().decode().split()
        call = {'host': host, 'port': int(port), 'how': how, 'log': []}
        if port == '443':
            call['request'] = f.readline().decode().strip()
            call['headers'] = dict(iter(lambda: tuple(f.readline().decode().strip().split(': ', 1)), ('',)))
            call['body'] = f.read(int(call['headers']['Content-Length'])).decode()
            self.calls.append(call)
            if self.mode != 'silent':
                say('HTTP/1.1 %s\r\nContent-Length: 0\r\n' % (self.mode or '200 OK'))
            return
        say('220 mail.example ready')
        abilities = ['mail.example', 'SIZE 1000', 'AUTH PLAIN LOGIN' if self.mode != 'login' else 'AUTH LOGIN']
        if how == 'plain' and self.mode != 'nostarttls':
            abilities.append('STARTTLS')
        while True:
            line = f.readline()
            if not line:
                break
            line = line.decode()
            if not line.endswith('\r\n') and not line.startswith('TLS '):
                raise ValueError('line end ' + line)
            line = line.strip()
            call['log'].append(line)
            word = line.split()[0].upper()
            if word == 'EHLO':
                for i, a in enumerate(abilities):
                    say('250' + (' ' if i + 1 == len(abilities) else '-') + a)
            elif word == 'STARTTLS':
                say('220 go on')
                call['tls'] = f.readline().decode().strip()
                abilities.pop()
            elif line == 'AUTH LOGIN':
                say('334 VXNlcm5hbWU6')
                call['user'] = base64.b64decode(f.readline()).decode()
                say('334 UGFzc3dvcmQ6')
                call['pass'] = base64.b64decode(f.readline()).decode()
                say('235 welcome')
            elif word == 'AUTH':
                _, call['user'], call['pass'] = base64.b64decode(line.split()[2]).decode().split('\0')
                say('535 wrong' if call['pass'] == 'wrong' else '235 welcome')
            elif word == 'DATA':
                say('354 go on')
                data = b''
                while not data.endswith(b'\r\n.\r\n'):
                    data += f.readline()
                call['raw'] = data
                if self.mode == 'silent':
                    break
                say('451 later' if self.mode == 'busy' else '250 taken')
            elif word == 'QUIT':
                break
            else:
                say('250 fine')
        self.calls.append(call)


def alerts(folder):
    """Push messages, and when they go out"""
    web = Service()
    b = Board(folder, speed=5, ALERT_PORT=web.port)
    b.set_up()
    def state(kind='push'):
        return b.get('/alerts')[kind]
    def sent(n, secs=8):
        ok = b.until(lambda: len(web.calls) >= n, secs)
        time.sleep(.2)
        return ok and len(web.calls) == n
    def ring(temp=150):
        b.do('temp 1 100')
        b.do('skip 6')
        b.do('temp 1 %s' % temp)
        b.do('skip 6')
    c = b.config()
    check(c['pmsg'] == '$pn $al_type alarm $al_prep $al_thresh, currently $pcurr' and c['ptitle'] == '$pn HM Alert' and c['pprovider'] == 'pushbullet' and c['esubject'] == '$pn $al_prep $al_thresh', "the original's texts", c['pmsg'])
    b.set(pn1='Ribs', sp='225F', palh1=140)
    ring()
    check(b.status()['temps'][1]['a']['r'] == 'H' and web.calls == [], 'nothing unless switched on')
    check(b.post('/alarm/test', {'id': 3}) == (400, 'No message is switched on for this alarm'), 'test without a switch')
    for bad in ('', '8', '-1', 'x', '300'):
        check(b.post('/alarm/test', {'id': bad})[0] == 400, 'no such alarm', bad)
    check(b.set(pushH1=1) == 200 and b.config()['pushH1'] == 1 and b.config()['pushL1'] == 0, 'switched on')
    b.post('/alarm/test', {'id': 3})
    check(b.until(lambda: state()['state'] == 'failed') and 'access token first' in state()['text'], 'needs its key', state())

    b.set(pkey='o.abc123', silence=1)
    ring()
    check(sent(1), 'one message', web.calls)
    got = web.calls[0]
    check((got['host'], got['port'], got['how'], got['request']) == ('api.pushbullet.com', 443, 'tls', 'POST /v2/pushes HTTP/1.1') and got['headers']['Access-Token'] == 'o.abc123', 'Pushbullet', got)
    o = json.loads(got['body'])
    check(o['type'] == 'note' and o['title'] == 'Ribs HM Alert' and re.fullmatch(r'Ribs H alarm above 140, currently 1[45]\d\.\d', o['body']), 'text', got['body'])
    check(state()['state'] == 'sent', 'and it says so', state())
    b.do('skip 60')
    check(sent(1, 1), 'only once for an alarm that goes on')

    # Pushover, with every name and some awkward characters. The setpoint is the one from before the alarm.
    b.set(silence=1, pprovider='pushover', puser='u&1', ptoken='t=2', psound='siren', spH1='180', raH1=2, palh1=140,
          pmsg='$pn0|${pn1}s|$pcurr2|$al_probe $sp $ip \\$pn $5 100% é "&+ $nope.')
    ring(151)
    check(sent(2), 'Pushover', web.calls[1:])
    got = web.calls[1]
    check(got['host'] == 'api.pushover.net' and got['request'] == 'POST /1/messages.json HTTP/1.1' and len(got['body']) == int(got['headers']['Content-Length']), 'where', got)
    o = dict(urllib.parse.parse_qsl(got['body'], strict_parsing=True, keep_blank_values=True))
    check(o == {'token': 't=2', 'user': 'u&1', 'sound': 'siren', 'message': 'Probe 0|Ribss||1 225 192.168.1.23 $pn $5 100% é "&+ .'}, 'message', o)
    check(b.status()['set'] == 180 and b.config()['palh1'] == -140, 'and the alarm still does its own work')

    # Problems: what's worth another try gets one
    b.set(spH1='', raH1=0)
    web.mode = '400 Bad Request'
    b.post('/alarm/test', {'id': 3})
    check(sent(3) and state()['state'] == 'failed' and '(400)' in state()['text'], 'refused', state())
    b.do('skip 120')
    check(sent(3, 1), 'and not repeated')
    web.mode = '500 Oops'
    b.post('/alarm/test', {'id': 3})
    check(sent(4) and state()['state'] == 'retrying', 'a problem there', state())
    web.mode = ''
    b.do('skip 32')
    check(sent(5) and state()['state'] == 'sent', 'works later', state())
    web.mode = 'silent'
    b.post('/alarm/test', {'id': 3})
    for n in (6, 7):
        check(sent(n), 'lost answer', len(web.calls))
        b.do('skip 32')
    check(sent(7, 2) and state()['state'] == 'failed', 'two tries at most when it may have arrived', (len(web.calls), state()))
    web.mode = '503 Down'
    b.post('/alarm/test', {'id': 3})
    sent(8)
    for i in range(25):
        b.do('skip 31')
        time.sleep(.1)
    n = len(web.calls)
    check(20 < n < 30 and state()['state'] == 'failed', 'gives up after 10 minutes', (n, state()))
    web.mode = ''

    # Without Wi-Fi it waits
    b.do('network 0')
    b.do('skip 1')
    b.post('/alarm/test', {'id': 3})
    check(b.until(lambda: state()['state'] == 'retrying') and 'Wi-Fi' in state()['text'] and len(web.calls) == n, 'no Wi-Fi', state())
    b.do('network 1')
    b.do('skip 45')
    check(sent(n + 1), 'sent once it is back')

    for bad in (dict(pushH1=2), dict(pprovider='other'), dict(pushH4=1), dict(pkey='x' * 65), dict(pkey='a\r\nHost: evil'), dict(pmsg='a\nb'), dict(mport=0), dict(mport=70000), dict(mtls=3), dict(mhost='a b'), dict(mfrom='a>\r\nRCPT TO:<b@c.d'), dict(etoaddress='a@b.c,d@e.f'), dict(etoaddress='ab'), dict(sphone='555;rm')):
        check(b.set(**bad) == 400, 'bad value', bad)
    before = b.config()
    b.do('skip 2')
    b.stop()
    b = Board(folder)
    check(b.get('/alerts', login=False) == 401, 'results need the login')
    b.post('/login', {'password': 'brisket4me'})
    check(b.config() == before, 'settings kept')
    b.stop()


def mail(folder):
    """Email, and SMS through the phone company's email address"""
    box = Service()
    b = Board(folder, speed=5, ALERT_PORT=box.port)
    b.set_up(password='')
    b.do('temp 2 101.5')
    b.do('skip 20')
    def test(kind='email', alarm=5):
        n = len(box.calls)
        b.post('/alarm/test', {'id': alarm})
        b.until(lambda: b.get('/alerts')[kind]['state'] not in ('sending', ''))
        b.until(lambda: len(box.calls) > n, .5)
        return (b.get('/alerts')[kind], box.calls[-1] if len(box.calls) > n else None)
    b.set(emailH2=1, pn2='Pork Butt')
    check('mail server' in test()[0]['text'] or 'address' in test()[0]['text'], 'nothing filled in', test())
    check(b.set(mhost='smtp.example.com', muser='me@example.com', mpass='p&ss "1', etoaddress='you@example.org', etoname='Ann "A" Ünal') == 200, 'mail settings')
    c = b.config()
    check(c['mpass'] == '' and c['mpassset'] == 1 and c['mport'] == 587 and c['mtls'] == 1, 'the mail password never comes back', (c['mpass'], c['mpassset']))
    r, m = test()
    check(r['state'] == 'sent', 'sent', (r, m))
    check((m['host'], m['port'], m['how'], m['tls'], m['user'], m['pass']) == ('smtp.example.com', 587, 'plain', 'TLS smtp.example.com', 'me@example.com', 'p&ss "1'), 'login after the encryption', m)
    check(m['log'] == ['EHLO heatermeter', 'STARTTLS', 'EHLO heatermeter', m['log'][3], 'MAIL FROM:<me@example.com>', 'RCPT TO:<you@example.org>', 'DATA', 'QUIT'], 'conversation', m['log'])
    head, body = m['raw'].decode().split('\r\n\r\n', 1)
    check('From: HeaterMeter <me@example.com>\r\n' in head and 'Subject: Pork Butt above 101' in head and re.search(r'\r\nDate: \w{3}, \d\d \w{3} 20\d\d [\d:]{8} \+0000\r\n', head), 'headers', head)
    check('To: =?UTF-8?B?' + base64.b64encode('Ann A Ünal'.encode()).decode() + '?= <you@example.org>\r\n' in head, 'a name with an accent', head)
    check(body.startswith('Pork Butt Alarm (H) above threshold 101, currently 101.9.\r\n\r\nProbe 0: 7') and '\r\nPork Butt: 101.9\r\nProbe 3: \r\n' in body and body.endswith('\r\n--\r\nhttp://192.168.1.23/\r\n.\r\n'), "the original's text", body)
    # A line with one dot would end the message
    b.set(emsg='one\n.\nRCPT TO:<x@y.z>\r\n..two', esubject='Grillé ' * 10)
    r, m = test()
    head, body = m['raw'].decode().split('\r\n\r\n', 1)
    check(body == 'one\r\n..\r\nRCPT TO:<x@y.z>\r\n...two\r\n.\r\n' and len([x for x in m['log'] if x.startswith('RCPT')]) == 1, 'dots', m['raw'])
    words = re.findall(r'=\?UTF-8\?B\?([\w+/=]+)\?=', head.split('Subject: ')[1])
    check(''.join(base64.b64decode(w).decode() for w in words) == 'Grillé ' * 10 and max(map(len, head.split('\r\n'))) < 90, 'long subject', head)

    box.mode = 'login'
    b.set(mtls=2, mport=465, mfrom='pit@example.com')
    r, m = test()
    check(r['state'] == 'sent' and m['how'] == 'tls' and m['port'] == 465 and m['user'] == 'me@example.com' and m['pass'] == 'p&ss "1' and 'MAIL FROM:<pit@example.com>' in m['log'], 'encrypted from the start', (r, m))
    box.mode = 'nostarttls'
    b.set(mtls=1, mport=587)
    r, m = test()
    check(r['state'] == 'failed' and 'STARTTLS' in r['text'] and m['log'] == ['EHLO heatermeter'], 'no password without encryption', (r, m))
    box.mode = ''
    b.set(mpass='wrong')
    r, m = test()
    check(r['state'] == 'failed' and '(535)' in r['text'] and 'raw' not in m, 'wrong login', r)
    b.set(muser='', mpass='')
    r, m = test()
    check(r['state'] == 'sent' and 'user' not in m, 'a server without a login', r)
    box.mode = 'busy'
    check(test()[0]['state'] == 'retrying', 'busy')
    box.mode = ''

    b.set(emailH2=0, smsH2=1, sphone='(555) 123-4567', sprovider='other', sother='sms.example.net')
    r, m = test('sms')
    check(r['state'] == 'sent' and 'RCPT TO:<5551234567@sms.example.net>' in m['log'] and m['raw'].decode().endswith('\r\n\r\nALERT Pork Butt is above 101 (101.9)\r\n.\r\n'), 'SMS', (r, m))
    # All three kinds at once, at the largest sizes
    big = '$pn0$pn1$pn2$pn3' * 30
    check(b.set(emailH2=1, pushH2=1, pkey='k', emsg=big, pmsg=big[:200], smsg=big[:160]) == 200, 'long texts')
    n = len(box.calls)
    test()
    check(b.until(lambda: len(box.calls) == n + 3) and b.until(lambda: {b.get('/alerts')[k]['state'] for k in ('email', 'sms', 'push')} == {'sent'}), 'all three', b.get('/alerts'))
    b.stop()


TESTS = {f.__name__: f for f in (setup, logins, settings, cook, logs, update, lid, powercut, alerts, mail)}
if sys.argv[2:] == ['list']:
    print('\n'.join(TESTS))
    sys.exit()
for name in sys.argv[2:] or TESTS:
    with tempfile.TemporaryDirectory() as folder:
        start = checks, failures
        TESTS[name](folder)
        print(f'{name}: {checks - start[0]} checked, {failures - start[1]} failed')
sys.exit(failures != 0)
