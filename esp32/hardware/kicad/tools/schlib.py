import os
"""Small helper that writes KiCad 9 schematics. The circuit itself is in make_schematic.py."""
import json, uuid
NS = uuid.UUID("6d1f0c1e-5b0a-4a63-9c55-1b2f6a3e7d10")
uid = lambda *a: str(uuid.uuid5(NS, "/".join(map(str, a))))
P = 2.54
f = lambda v: ("%.2f" % v).rstrip("0").rstrip(".") if "." in "%.2f" % v else "%.2f" % v
q = lambda s: '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
def font(size=1.27, just="", hide=False, bold=False):
    return f'(effects (font (size {size} {size}){" (bold yes)" if bold else ""}){f" (justify {just})" if just else ""}{" (hide yes)" if hide else ""})'

class Lib:
    """Symbols: boxes for chips, plus graphics borrowed from KiCad's own library."""
    def __init__(self): self.syms, self.pins, self.box = {}, {}, {}
    def chip(self, name, left, right, width=12, gap=2, desc=""):
        # left/right: (number, name, type) or None for a gap; number "1,11" stacks pins
        n = max(len(left), len(right)); h = (n - 1) * gap * P; w = width * P / 2; top = round(h / 2 / P) * P
        body, pins = [], {}
        for side, items in ((-1, left), (1, right)):
            for i, it in enumerate(items):
                if not it: continue
                y = top - i * gap * P
                for k, num in enumerate(it[0].split(",")):
                    typ = it[2] if k == 0 or it[2] not in ("power_in", "power_out", "output", "open_collector") else "passive"
                    x = side * (w + P)
                    body.append(f'(pin {typ} line (at {f(x)} {f(y)} {0 if side < 0 else 180}) (length {P}){" (hide yes)" if k else ""} (name {q(it[1])} {font(1.1)}) (number {q(num)} {font(1.0)}))')
                    pins[num] = (x, y, side)
        bot = top - h
        rect = f'(rectangle (start {f(-w)} {f(top + P)}) (end {f(w)} {f(bot - P)}) (stroke (width 0.254) (type default)) (fill (type background)))'
        self._add(name, "U", rect, "\n".join(body), desc, 0.6); self.pins[name] = pins; self.box[name] = (w, top + P, bot - P)
    def _add(self, name, ref, gfx, pins, desc="", off=0.5, power=False, hidepins=False):
        pw = "(power)" if power else ""
        hp = "(pin_numbers (hide yes))" if hidepins else ""
        self.syms[name] = f'''(symbol "@{name}" {pw} {hp} (pin_names (offset {off}){" (hide yes)" if hidepins else ""}) (exclude_from_sim no) (in_bom yes) (on_board yes)
(property "Reference" {q(ref)} (at 0 0 0) {font()}) (property "Value" {q(name)} (at 0 0 0) {font()}) (property "Footprint" "" (at 0 0 0) {font(hide=True)}) (property "Datasheet" "" (at 0 0 0) {font(hide=True)}) (property "Description" {q(desc)} (at 0 0 0) {font(hide=True)})
(symbol "{name}_0_1" {gfx}) (symbol "{name}_1_1" {pins}) (embedded_fonts no))'''
    def two(self, name, ref, gfx, top="1"):
        bot = "2" if top == "1" else "1"
        pins = "".join(f'(pin passive line (at 0 {y} {a}) (length {l}) (name "" {font()}) (number "{n}" {font()}))' for n, y, a, l in ((top, 3.81, 270, 1.27), (bot, -3.81, 90, 1.27)))
        self._add(name, ref, gfx, pins, hidepins=True); self.pins[name] = {top: (0, 3.81, 0), bot: (0, -3.81, 0)}
    def power(self, name, up):
        s = 1 if up else -1
        gfx = (f'(polyline (pts (xy 0 0) (xy 0 1.27)) {ST}) (polyline (pts (xy -0.9 1.27) (xy 0.9 1.27)) {ST})' if up else
               f'(polyline (pts (xy 0 0) (xy 0 -1.27) (xy 1.27 -1.27) (xy 0 -2.54) (xy -1.27 -1.27) (xy 0 -1.27)) {ST})')
        self._add(name, "#PWR", gfx, f'(pin power_in line (at 0 0 {90 * s % 360}) (length 0) (name "" {font()}) (number "1" {font()}))', power=True, hidepins=True)
        self.pins[name] = {"1": (0, 0, 0)}
    def text(self, name, prefix): return self.syms[name].replace(f'"@{name}"', q(prefix + name))
ST = '(stroke (width 0.2) (type default)) (fill (type none))'
FI = '(stroke (width 0.2) (type default)) (fill (type outline))'
def line(*pts, fill=False): return "(polyline (pts " + " ".join(f"(xy {x} {y})" for x, y in pts) + ") " + (FI if fill else ST) + ")"
LEAD = line((0, 2.54), (0, 1.27)) + line((0, -2.54), (0, -1.27))

class Sheet:
    def __init__(s, design, name, title, page):
        s.d, s.name, s.title, s.page, s.out, s.n = design, name, title, page, [], 0
        s.uuid = uid("sheet", name); design.sheets.append(s)
    def id(s): s.n += 1; return uid(s.name, s.n)
    def wire(s, *pts):
        for a, b in zip(pts, pts[1:]):
            if a != b: s.out.append(f'(wire (pts (xy {f(a[0])} {f(a[1])}) (xy {f(b[0])} {f(b[1])})) (stroke (width 0) (type default)) (uuid "{s.id()}"))')
    def dot(s, p): s.out.append(f'(junction (at {f(p[0])} {f(p[1])}) (diameter 0) (color 0 0 0 0) (uuid "{s.id()}"))')
    def note(s, x, y, text, size=1.5, bold=False): s.out.append(f'(text {q(text)} (exclude_from_sim no) (at {f(x)} {f(y)} 0) {font(size, "left top", bold=bold)} (uuid "{s.id()}"))')
    def frame(s, x, y, w, h, title, text=""):
        x, y, w, h = x + 4, y + 3, w - 8, h - 3
        s.out.append(f'(rectangle (start {f(x)} {f(y)}) (end {f(x + w)} {f(y + h)}) (stroke (width 0.15) (type dash)) (fill (type none)) (uuid "{s.id()}"))')
        s.note(x + 2, y + 2, title, 2.2, True)
        if text: s.note(x + 2, y + 7, text, 1.5)
    def label(s, net, p, d):
        """d: direction the label grows, 0 right, 180 left, 90 up, 270 down"""
        if net in s.d.power:
            up = s.d.power[net]
            rot = {90: 0, 270: 180, 0: 270, 180: 90}[d] if up else {270: 0, 90: 180, 0: 90, 180: 270}[d]
            tx, ty = {0: (3.2, 0), 180: (-3.2, 0), 90: (0, -3), 270: (0, 3.8)}[d]
            just = {0: "left", 180: "right"}.get(d, "")
            if rot == 90: just = {"left": "right", "right": "left"}[just]  # KiCad mirrors text on a turned symbol
            s.symbol(net, f"#PWR{s.d.count('pwr'):03}", net, p, rot, valpos=(tx, ty, just), hideref=True, quiet=True); return
        s.d.netsheets.setdefault(net, set()).add(s.name)
        s.out.append(("LABEL", net, p, d, s.id()))
    def nc(s, p): s.out.append(f'(no_connect (at {f(p[0])} {f(p[1])}) (uuid "{s.id()}"))')
    def symbol(s, sym, ref, val, p, rot=0, refpos=(0, 0, ""), valpos=(0, 0, ""), hideref=False, quiet=False, fp="", fields=None, size=1.1):
        inv = -rot % 360 if rot in (90, 270) else 0
        tr = 90 if rot in (90, 270) else 0
        prop = lambda k, v, pos, hide=False: f'(property {q(k)} {q(v)} (at {f(p[0] + pos[0])} {f(p[1] + pos[1])} {tr}) {font(size, pos[2], hide)})'
        props = [prop("Reference", ref, refpos, hideref), prop("Value", val, valpos), prop("Footprint", fp, (0, 0, ""), True), prop("Datasheet", "", (0, 0, ""), True), prop("Description", "", (0, 0, ""), True)]
        props += [prop(k, v, (0, 0, ""), True) for k, v in (fields or {}).items()]
        pins = "".join(f'(pin "{n}" (uuid "{s.id()}"))' for n in s.d.lib.pins[sym])
        s.out.append(f'(symbol (lib_id "hm:{sym}") (at {f(p[0])} {f(p[1])} {rot}) (unit 1) (exclude_from_sim no) (in_bom {"no" if quiet else "yes"}) (on_board {"no" if quiet else "yes"}) (dnp {"yes" if "DNP" in val else "no"}) (uuid "{uid(ref)}") ' + " ".join(props) + pins +
                     f' (instances (project "{s.d.project}" (path "/{s.d.uuid}/{s.uuid}" (reference {q(ref)}) (unit 1)))))')
        if not quiet:
            assert ref not in s.d.parts, ref
            s.d.parts[ref] = (sym, val, fp, fields or {}, s.name)
    def part(s, kind, ref, val, p, horiz, fp="", **fields):
        """two-pin part; pin 1 is top or left"""
        ty = {"horiz": ((-1.2, -2.3, "left"), (-0.6, -2.3, "right")), "vert": ((1.9, -1.1, "left"), (1.9, 1.1, "left"))}["horiz" if horiz else "vert"]
        s.symbol(kind, ref, val, p, 90 if horiz else 0, *ty, fp=fp or s.d.fp(kind, val), fields=fields, size=1.0)
        return ((p[0] - 3.81, p[1]), (p[0] + 3.81, p[1])) if horiz else ((p[0], p[1] - 3.81), (p[0], p[1] + 3.81))
    def intend(s, net, ref, pin):
        s.d.want.setdefault(net, set()).add((ref, pin))
    def chip(s, sym, ref, val, x, y, nets, fp="", stub=1, **fields):
        """nets: pin number -> net name, "NC", or [net at pin or None, (kind, ref, value, far net, flip)]"""
        x, y = round(x / P) * P, round(y / P) * P
        w, top, bot = s.d.lib.box[sym]
        s.symbol(sym, ref, val, (x, y), 0, (0, -top - 1.6, ""), (0, -bot + 1.8, ""), fp=fp, fields=fields, size=1.4)
        done = {}
        pins = s.d.lib.pins[sym]
        missing = {k for k in pins if k not in nets} - {k for k in pins if any(pins[k] == pins[m] for m in nets if m in pins)}
        assert not missing, (ref, missing); assert set(nets) <= set(pins), (ref, set(nets) - set(pins))
        for n, (px, py, side) in pins.items():
            at = (x + px, y - py); spec = nets.get(n) or next(nets[m] for m in nets if pins[m] == pins[n])
            first = at not in done; done[at] = 1
            d = 180 if side < 0 else 0
            if spec == "NC":
                if first: s.nc(at)
                continue
            if isinstance(spec, str): spec = [spec]
            net = spec[0] or f"{ref}_{n}"; s.intend(net, ref, n)
            if not first: continue
            if len(spec) == 1:
                e = (at[0] + side * stub * P, at[1]); s.wire(at, e); s.label(net, e, d); continue
            kind, r, v, far, *rest = spec[1]
            c = (at[0] + side * (P * (5 if spec[0] else 1) + 3.81), at[1])
            a, b = s.part(kind, r, v, c, True, **(rest[0] if rest else {}))
            near, away = (b, a) if side < 0 else (a, b)
            s.wire(at, near); s.intend(net, r, "2" if side < 0 else "1"); s.intend(far, r, "1" if side < 0 else "2")
            if spec[0]: s.label(net, (at[0] + side * P, at[1]), d) if False else s.tag(net, (at[0] + side * P, at[1]), side)
            e = (away[0] + side * 3 * P, away[1]); s.wire(away, e); s.label(far, e, d)
    def tag(s, net, p, side):
        """name on a wire"""
        s.d.netsheets.setdefault(net, set()).add(s.name); s.out.append(("TAG", net, p, side, s.id()))
    def column(s, x, y, items):
        """vertical string: top net, parts, node nets, ..., bottom net. A part is (kind, ref, value[, fields])"""
        x, y = round(x / P) * P, round(y / P) * P
        s.label(items[0], (x, y), 90); s.wire((x, y), (x, y + P)); y += P; net = items[0]
        i = 1
        while i < len(items):
            kind, r, v, *rest = items[i]; nxt = items[i + 1]; last = i + 2 >= len(items)
            s.part(kind, r, v, (x, y + 3.81), False, **(rest[0] if rest else {}))
            a, b = sorted(s.d.lib.pins[kind], key=lambda n: -s.d.lib.pins[kind][n][1]); s.intend(net, r, a); s.intend(nxt, r, b); y += 7.62
            if last: s.wire((x, y), (x, y + P)); s.label(nxt, (x, y + P), 270)
            else:
                s.wire((x, y), (x, y + P)); s.wire((x, y + P), (x, y + 2 * P)); s.wire((x, y + P), (x + P, y + P)); s.dot((x, y + P)); s.label(nxt, (x + P, y + P), 0); y += 2 * P
            net = nxt; i += 2
    def text(s):
        o = []
        for it in s.out:
            if isinstance(it, str): o.append(it); continue
            t, net, p, d, i = it
            glob = len(s.d.netsheets[net]) > 1
            if t == "TAG": d = 180 if d < 0 else 0
            rot, just = {0: (0, "left"), 180: (180, "right"), 90: (90, "left"), 270: (270, "right")}[d]
            if glob and t != "TAG": o.append(f'(global_label {q(net)} (shape passive) (at {f(p[0])} {f(p[1])} {rot}) {font(1.1, just)} (uuid "{i}"))')
            elif glob: o.append(f'(global_label {q(net)} (shape passive) (at {f(p[0])} {f(p[1])} 90) {font(0.9, "left")} (uuid "{i}"))')
            else: o.append(f'(label {q(net)} (at {f(p[0])} {f(p[1])} {rot}) {font(1.1, just + " bottom")} (uuid "{i}"))')
        return "\n".join(o)

class Design:
    def __init__(d, project, title, lib, power):
        d.project, d.title, d.lib, d.power = project, title, lib, power
        d.uuid = uid("root", project); d.sheets, d.parts, d.want, d.netsheets, d.counts = [], {}, {}, {}, {}
    def count(d, k): d.counts[k] = d.counts.get(k, 0) + 1; return d.counts[k]
    def head(d, u, title, page, date, rev, paper="A3"):
        return f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0") (uuid "{u}") (paper "{paper}") (title_block (title {q(title)}) (date "{date}") (rev "{rev}") (company "HeaterMeter ESP32, after Bryan Mayland\'s HeaterMeter v4.3") (comment 1 "Draft schematic. Not built or tested."))\n(lib_symbols {" ".join(d.lib.text(n, "hm:") for n in d.lib.syms)})\n'
    def write(d, folder, date, rev, rootnotes):
        for s in d.sheets:
            open(f"{folder}/{s.name}.kicad_sch", "w").write(d.head(s.uuid, s.title, s.page, date, rev) + s.text() + '\n(embedded_fonts no))\n')
        o = [d.head(d.uuid, d.title, 1, date, rev)]
        for i, s in enumerate(d.sheets):
            x, y = 25.4 + (i % 3) * 101.6, 50.8 + (i // 3) * 63.5
            o.append(f'(sheet (at {f(x)} {f(y)}) (size 81.28 30.48) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (stroke (width 0.2) (type solid)) (fill (color 0 0 0 0)) (uuid "{s.uuid}") (property "Sheetname" {q(s.title)} (at {f(x)} {f(y - 1)} 0) {font(2, "left bottom")}) (property "Sheetfile" "{s.name}.kicad_sch" (at {f(x)} {f(y + 31)} 0) {font(1.27, "left top")}) (instances (project "{d.project}" (path "/{d.uuid}" (page "{s.page}")))))')
        for k, (x, y, t, z, b) in enumerate(rootnotes): o.append(f'(text {q(t)} (exclude_from_sim no) (at {x} {y} 0) {font(z, "left top", bold=b)} (uuid "{uid("rn", k)}"))')
        o.append('(sheet_instances (path "/" (page "1")))\n(embedded_fonts no))\n')
        open(f"{folder}/{d.project}.kicad_sch", "w").write("\n".join(o))
        open(f"{folder}/hm.kicad_sym", "w").write('(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor") (generator_version "9.0")\n' + "\n".join(d.lib.text(n, "") for n in d.lib.syms) + ")\n")
        if not os.path.exists(f"{folder}/{d.project}.kicad_pro"): open(f"{folder}/{d.project}.kicad_pro", "w")   # it also holds the board's design rules.write(json.dumps({"meta": {"filename": f"{d.project}.kicad_pro", "version": 3}, "schematic": {"meta": {"version": 1}}}, indent=2) + "\n")
        open(f"{folder}/sym-lib-table", "w").write('(sym_lib_table\n  (version 7)\n  (lib (name "hm")(type "KiCad")(uri "${KIPRJMOD}/hm.kicad_sym")(options "")(descr "HeaterMeter ESP32"))\n)\n')
